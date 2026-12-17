// Reuse one immutable source Blob across remux, thumbnail, motion and
// timeline workers. No blocking importScripts call or duplicate string
// conversion on each export. No media or user data in this Blob.
let airMediaSource;
function airMediaCode(){
  return airMediaSource??=new Blob(['var AirMedia=(',airCreateMedia.toString(),')();'],{type:'text/javascript'});
}
async function airAsset(url){
  const response=await fetch(url,{mode:'same-origin',credentials:'omit'});
  if(!response.ok)throw Error('Ресурс AirNotes недоступен. Проверьте, запущено ли приложение.');
  return response.blob();
}
let airFont;
function airCaptionFont(){
  return airFont??=airAsset('@FONT@').catch(e=>{airFont=null;throw e;});
}
async function airDemo(){
  const [movie,poster]=await Promise.all([airAsset('@MOVIE@'),airAsset('@POSTER@')]);
  return {movie,poster};
}
async function downloadLauncher(){
  try{
    // Stream the immutable upload. No board content, form data or account
    // state is ever serialized into the portable HTML copy.
    downloadBlob(await airAsset('/AirNotes.html'),'AirNotes.html');
  }catch(e){notify('Скопируйте исходный AirNotes.html в нужную папку с помощью Проводника.');}
}

