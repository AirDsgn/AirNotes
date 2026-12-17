// Compile once for all active encoding workers. The module is shareable;
// every worker gets its own independent WASM memory and filesystem. Aborting
// one job must not invalidate the others. Drop an idle module in the background.
let airCompilation=null,airRelease=0;
const airCodecURL='@WASM@';
const airWorkerURL='@WORKER@';
async function airCompile(url){
  const response=await fetch(url,{credentials:'omit',mode:'same-origin'});
  if(!response.ok) throw Error('Не удалось загрузить локальный кодировщик. Проверьте, запущен ли AirNotes.');
  if(WebAssembly.compileStreaming)return WebAssembly.compileStreaming(response);
  return WebAssembly.compile(await response.arrayBuffer());
}
function airModule(){
  clearTimeout(airRelease);
  if(!airCompilation){
    const compiling=airCompile(airCodecURL);
    airCompilation=compiling;
    compiling.then(()=>{
      if(airCompilation===compiling)airRelease=setTimeout(()=>{airCompilation=null;},60000);
    },()=>{if(airCompilation===compiling)airCompilation=null;});
  }else airRelease=setTimeout(()=>{airCompilation=null;},60000);
  return airCompilation;
}
function airReleaseCodec(){
  clearTimeout(airRelease);
  airCompilation=null;
  coolCodec();
}
window.addEventListener('pagehide',airReleaseCodec);
document.addEventListener('visibilitychange',()=>{if(document.hidden)airReleaseCodec();});

function createEditWorker(signal){
  signal.throwIfAborted();
  let worker=new Worker(airWorkerURL,{name:'AirNotes · FFmpeg'}),initial=true,pending=null,commands=0;
  function close(reason){
    signal.removeEventListener('abort',cancel);worker?.terminate();worker=null;
    if(pending){pending.reject(reason||new Error('Обработка остановлена.'));pending=null;}
  }
  const cancel=()=>close(signal.reason);
  signal.addEventListener('abort',cancel,{once:true});
  worker.onerror=e=>{e.preventDefault();close(new Error('Локальный кодировщик недоступен.'));};
  worker.onmessageerror=()=>close(Error('Ошибка передачи результата кодирования.'));
  worker.onmessage=({data})=>{
    if(!pending)return;
    if(data.error){pending.reject(new Error(data.error));pending=null;}
    else if(data.data){
      const out=data.data;
      pending.resolve(out instanceof Blob?out.slice(0,out.size,pending.mime):new Blob([out],{type:pending.mime}));
      pending=null;
    }else if(Number.isFinite(data.time))pending.progress(data.time);
  };
  return {close,get commands(){return commands;},exec(file,args,filename,mime,progress,subtitles,extraFiles=[]){
    signal.throwIfAborted();if(!worker||pending)throw Error('Кодировщик занят или закрыт.');
    return new Promise((resolve,reject)=>{
      const task=pending={resolve,reject,mime,progress};
      const payload={file,extraFiles,args,filename,subtitles};
      if(args)commands++;
      function start(module){
        if(pending!==task||!worker)return;
        try{
          if(module){
            try{worker.postMessage({...payload,module});}
            catch(err){
              // Some browsers decline Module structured cloning. Use the same
              // codec and the same compilation method inside that worker.
              if(err.name!=='DataCloneError')throw err;
              worker.postMessage(payload);
            }
          }else worker.postMessage(payload);
          initial=false;
        }catch(err){close(err);}
      }
      if(initial)airModule().then(start,e=>close(e));else start();
    });
  }};
}

