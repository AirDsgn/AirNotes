// GIF89a. Two passes over immutable input avoid retaining a complete raw
// animation. One palette for the whole clip avoids flicker between frames.
function gifSize(width,height,bound=960){
  const k=Math.min(1,bound/Math.max(width,height));
  return {width:Math.max(1,Math.round(width*k)),height:Math.max(1,Math.round(height*k))};
}

async function verifyAirGIF(blob){
  if(!blob?.size||blob.type!=='image/gif')throw Error('Пустой GIF');
  const head=new Uint8Array(await blob.slice(0,13).arrayBuffer());
  const end=new Uint8Array(await blob.slice(-1).arrayBuffer());
  const width=head[6]+head[7]*256,height=head[8]+head[9]*256;
  if(!/^GIF8[79]a$/.test(String.fromCharCode(...head.slice(0,6)))||end[0]!==59||!width||!height)
    throw Error('Файл GIF повреждён или записан не полностью.');
  return {width,height};
}

async function airGIF(file,{input='mov',width,height,duration=0,fps=15,loop=true,signal=new AbortController().signal,
  progress=()=>{}}={}){
  signal.throwIfAborted();
  const still=input==='png',images=still||input==='sequence';
  const dim=gifSize(width,height,images?4096:960);
  if(!Number.isInteger(dim.width)||!Number.isInteger(dim.height))throw Error('Не удалось определить размер GIF.');
  fps=Math.max(1,Math.min(30,Math.round(fps)||15));
  const spec={kind:'gif',input,...dim,duration:Math.max(0,duration||0),fps,audio:'none',loop:!still&&loop};
  if(window.airDesktop&&input!=='auto'){
    try{
      const data=await window.airDesktop.encode(spec,file,null,signal,progress);
      const size=await verifyAirGIF(data.blob);
      return {...data,...size};
    }catch(error){
      signal.throwIfAborted();
      AirFast.log('GIF · переход на локальный WebAssembly',{reason:error.message});
    }
  }
  const opts=['-hide_banner','-loglevel','error','-threads','1','-filter_threads','1',
    '-filter_complex_threads','1','-protocol_whitelist','file,pipe'];
  if(images)opts.push('-f','image2pipe','-framerate',String(fps),'-c:v','png');
  else if(input!=='auto')opts.push('-f',input);
  opts.push('-i','/media/source');
  const vf=images?'format=rgba':'fps='+fps+',scale='+dim.width+':'+dim.height+':flags=lanczos,format=rgba';
  const ratio=t=>duration?Math.min(.99,Math.max(0,t/duration)):0;
  const blob=await codecJob(signal,async worker=>{
    const palette=await worker.exec(file,[...opts,'-vf',vf+',palettegen=max_colors=256:reserve_transparent=1:stats_mode=full',
      '-an','-sn','-frames:v','1','-threads','1','-update','1','/palette.png'],'palette.png','image/png',t=>progress(.5*ratio(t)));
    signal.throwIfAborted();
    progress(.5);
    return worker.exec(file,[...opts,'-i','/media/input1','-filter_complex',
      '[0:v:0]'+vf+'[img];[img][1:v:0]paletteuse=dither=sierra2_4a:alpha_threshold=128:diff_mode=rectangle[v]',
      '-map','[v]','-an','-sn','-loop',spec.loop?'0':'-1','-f','gif','/result.gif'],
      'result.gif','image/gif',t=>progress(.5+.5*ratio(t)),null,[palette]);
  });
  signal.throwIfAborted();
  const size=await verifyAirGIF(blob);
  progress(1);
  return {blob,...size,encoder:'FFmpeg.wasm · paletteuse'};
}

async function movieGIF(file,info,signal,progress,options={}){
  const input={mov:'mov',mp4:'mov',mkv:'matroska',webm:'matroska'}[info.type]||'auto';
  return airGIF(file,{input,width:info.width,height:info.height,duration:info.duration,
    fps:Math.min(info.fps||15,options.fps||15),loop:options.loop??true,signal,progress});
}

// Preserve alpha before conversion. For animated web images, decode timed
// frames instead of taking the browser's current presentation frame.
async function imageGIF(file,signal,progress){
  const header=new Uint8Array(await file.slice(0,32).arrayBuffer());
  const magic=String.fromCharCode(...header);
  if(magic.startsWith('GIF8')){
    // A native GIF needs no re-quantization. Keep its delays, loop count
    // and local palettes, even for an animation with variable frame times.
    const blob=file.slice(0,file.size,'image/gif');
    const size=await verifyAirGIF(blob);signal.throwIfAborted();progress(1);
    return {blob,...size,encoder:'GIF'};
  }
  if(magic.includes('PNG')){
    const view=new DataView(header.buffer);
    const begin=new Uint8Array(await file.slice(0,65536).arrayBuffer());
    const animated=new TextDecoder('latin1').decode(begin).split('IDAT')[0].includes('acTL');
    if(animated)return airGIF(file,{input:'apng',width:view.getUint32(16),height:view.getUint32(20),signal,progress});
  }
  if(magic.includes('WEBP')&&magic.includes('VP8X')&&(header[20]&2)){
    if(!window.ImageDecoder)throw Error('Для анимированного WebP нужен браузер с ImageDecoder.');
    const decoder=new ImageDecoder({type:'image/webp',data:await file.arrayBuffer(),preferAnimation:true});
    try{
      await decoder.tracks.ready;
      const count=decoder.tracks.selectedTrack.frameCount;
      const cv=document.createElement('canvas'),ctx=cv.getContext('2d');
      let elapsed=0;
      const frames=[];
      for(let i=0;i<count;i++){
        signal.throwIfAborted();
        const {image}=await decoder.decode({frameIndex:i});
        try{
          if(!i){const d=gifSize(image.displayWidth,image.displayHeight);cv.width=d.width;cv.height=d.height;}
          ctx.clearRect(0,0,cv.width,cv.height);ctx.drawImage(image,0,0,cv.width,cv.height);
          elapsed+=(image.duration||66667)/1e6;
          if(frames.length<Math.round(elapsed*15)||!frames.length){
            const part=await canvasPNG(cv);
            do{frames.push(part);}while(frames.length<Math.round(elapsed*15));
          }
        }finally{image.close();}
      }
      return airGIF(new Blob(frames),{input:'sequence',width:cv.width,height:cv.height,
        fps:15,duration:frames.length/15,signal,progress});
    }finally{decoder.close();}
  }
  const bitmap=await createImageBitmap(file);
  const cv=document.createElement('canvas');
  try{
    const d=gifSize(bitmap.width,bitmap.height,4096);cv.width=d.width;cv.height=d.height;
    cv.getContext('2d').drawImage(bitmap,0,0,d.width,d.height);
    return airGIF(await canvasPNG(cv),{input:'png',...d,signal,progress});
  }finally{bitmap.close();}
}

function canvasPNG(canvas){
  return new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Не удалось подготовить изображение.')),'image/png'));
}
