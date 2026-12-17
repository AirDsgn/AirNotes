// Keep one arithmetic worker warm during a short sequence of slider changes.
// Each request owns its worker until resolution or cancellation.
let airIdleGrade=null,airGradeTimer;
// The live timeline owns its active tables. Evict only reusable lookup
// references when the tab is in the background or no longer grading.
let airTablesTimer;
function airDropTables(){
  clearTimeout(airTablesTimer);
  readyGrids.clear();
}
function airRememberGrade(key,grid){
  if(document.hidden)return;
  readyGrids.set(key,grid);
  clearTimeout(airTablesTimer);
  airTablesTimer=setTimeout(airDropTables,60000);
}
window.addEventListener('pagehide',airDropTables);
document.addEventListener('visibilitychange',()=>{if(document.hidden)airDropTables();});
function airDropGrade(){
  clearTimeout(airGradeTimer);
  airIdleGrade?.terminate();airIdleGrade=null;
}
window.addEventListener('pagehide',airDropGrade);
document.addEventListener('visibilitychange',()=>{if(document.hidden)airDropGrade();});
async function gradeWorker(f,signal){
  signal.throwIfAborted();
  let worker=airIdleGrade,abort,done=false;
  airIdleGrade=null;clearTimeout(airGradeTimer);
  if(!worker)worker=new Worker('@GRADE@',{name:'AirNotes · LUT'});
  try{
    const grid=await new Promise((resolve,reject)=>{
      abort=()=>reject(signal.reason);signal.addEventListener('abort',abort,{once:true});
      worker.onerror=e=>{e.preventDefault();reject(Error('Ошибка построения LUT.'));};
      worker.onmessageerror=()=>reject(Error('Ошибка передачи результата из фонового потока.'));
      worker.onmessage=({data})=>resolve(data);worker.postMessage(f);
    });
    signal.throwIfAborted();done=true;
    return grid;
  }finally{
    if(abort)signal.removeEventListener('abort',abort);
    worker.onerror=worker.onmessage=worker.onmessageerror=null;
    if(done&&!document.hidden&&!airIdleGrade){
      airIdleGrade=worker;airGradeTimer=setTimeout(airDropGrade,12000);
    }else worker.terminate();
  }
}
