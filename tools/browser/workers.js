// Overlap startup with the independent work already in progress (reading
// sources, colour/motion analysis or audio). Keep at most one empty Worker.
// Never recycle a Worker that has touched user data, decoder state or a GPU.
let airStandby=null;
function airSpawn(factory){
  const sourceCode=factory(),url=URL.createObjectURL(sourceCode);
  try{return {sourceCode,worker:new Worker(url,{name:factory===airConversion?'AirNotes · Media':'AirNotes · Timeline'})};}
  finally{URL.revokeObjectURL(url);}
}
function airTake(factory){
  if(airStandby?.factory!==factory)return airSpawn(factory);
  const item=airStandby;
  item.detach();
  return item.value;
}
function airDropStandby(){airStandby?.discard();}
function airPrepare(factory,signal){
  if(signal.aborted||document.hidden||!window.Worker||(navigator.deviceMemory||4)<4||
      (navigator.hardwareConcurrency||2)<3||airStandby?.factory===factory)return;
  airDropStandby();
  try{
    const value=airSpawn(factory);
    const detach=()=>{
      clearTimeout(timer);
      signal.removeEventListener('abort',discard);
      value.worker.onerror=null;
      if(airStandby?.value===value)airStandby=null;
    };
    const discard=()=>{detach();value.worker.terminate();};
    const timer=setTimeout(discard,12000);
    value.worker.onerror=e=>{e.preventDefault();discard();};
    airStandby={value,detach,discard,factory};
    signal.addEventListener('abort',discard,{once:true});
  }catch{
    // Optional warm-up. The normal request still performs all error handling.
  }
}
window.addEventListener('pagehide',airDropStandby);
document.addEventListener('visibilitychange',()=>{if(document.hidden)airDropStandby();});
