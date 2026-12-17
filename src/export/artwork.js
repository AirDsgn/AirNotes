// An imported extension belongs to the source file. Keep the rest of the
// title, including embedded dots, when choosing the output extension.
function exportStem(text){
  return fileStem(String(text||'').trim().replace(/\.(?:png|svg|jpe?g|bmp|tiff?|heic|gif|webp|avif|apng|mp4|mov|avi|m4v|webm|mkv|mp3|wav|aac|ogg|ogv|oga|m4a|flac|3gp|flv|wmv|mts|m2ts|mpg|mpeg|mxf|zip)$/i,''));
}
function originalDownloadName(n,blob){
  const suffix=(n.fileName||blob.name||'').match(/\.([a-z0-9]{1,10})$/i);
  return exportStem(n.layerName||n.title||n.fileName)+(suffix?.[0]||'');
}
function artName(node){
  return exportStem(node?layerTitle(node):board.name);
}
function availableArtName(base,ext,taken){
  let index=1,name=base+'.'+ext;
  const key=()=>name.normalize('NFC').toLowerCase();
  while(taken.has(key()))name=base+' ('+(++index)+').'+ext;
  taken.add(key());return name;
}
function exportActionText(n){
  return n.type==='frame'?'Экспорт фрейма':n.asset?'Экспорт файла':'Экспорт объекта';
}
function exportViewMenu(frame=null){
  const selected=[...selection].map(current).filter(n=>n&&!invisible(n));
  const multiple=selected.length>1&&(!frame||selected.includes(frame));
  const modes=[['one',frame?layerTitle(frame):'Видимая область']];
  if(selected.length===1&&!frame)modes.push(['selected',layerTitle(selected[0])]);
  if(multiple){
    modes.push(['batch','Отдельные файлы в ZIP · '+selected.length],['animation','Анимация из выделенных · GIF']);
  }
  const header=frame?exportActionText(frame):'Экспорт видимой области';
  formDialog(header,
    '<div class="art-export"><label '+(modes.length>1?'':'hidden')+'>Что сохранить<select id="artScope">'+
    modes.map(([key,text])=>'<option value="'+key+'">'+esc(text)+'</option>').join('')+
    '</select></label><p class="hint" id="artHint"></p>'+
    '<div class="art-time" hidden><label>Кадров в секунду<select id="artRate">'+
    [1,2,4,6,8,10,12,15,20,24,25,30].map(f=>'<option '+(f===12?'selected':'')+'>'+f+'</option>').join('')+
    '</select></label><label><input id="artRepeat" type="checkbox" checked>По кругу</label></div>'+
    '<div id="exportChoices" class="art-actions"></div><div class="art-status" role="status" hidden></div></div>',null);
  const scope=$('#artScope'),choices=$('#exportChoices'),state=$('.art-status',modal);
  const job=new AbortController(),{signal}=job;
  const update=()=>{
    const motion=scope.value==='animation';
    $('.art-time',modal).hidden=!motion;
    choices.replaceChildren();
    const node=scope.value==='selected'?selected[0]:frame;
    $('#artHint').textContent=motion?'В порядке выделения. Кадры вписываются целиком, без растяжения. Имя первого кадра станет именем анимации.':
      scope.value==='batch'?'Каждый объект сохранится под своим именем. У совпадающих имён появятся номера.':
      node?.type==='video'?'GIF сохранит движение без звука, до 15 кадр/с по кругу. PNG и SVG сохранят карточку с превью.':
      node?.type==='image'?'GIF сохранит изображение и прозрачность. PNG и SVG сохранят карточку целиком.':
      'PNG и статичный GIF — до 4096 пикселей. В GIF движение сохраняется с частотой до 15 кадр/с.';
    for(const format of motion?['gif']:['svg','png','gif']){
      const button=actionButton(format.toUpperCase(),'download',()=>start(format),'secondary');
      button.type='button';button.dataset.format=format;choices.append(button);
    }
    state.hidden=true;
  };
  async function start(format){
    const multi=['batch','animation'].includes(scope.value);
    const list=multi?selected:scope.value==='selected'?[selected[0]]:[frame];
    const controls=$$('.art-export button,.art-export select,.art-export input',modal);
    controls.forEach(b=>b.disabled=true);
    const report=text=>{if(!signal.aborted){state.hidden=false;state.textContent=text;}};
    report('Подготовка…');
    try{
      const answer=await filmGate(signal,()=>createArtwork(list,format,{
        animation:scope.value==='animation',fps:Number($('#artRate').value),
        loop:$('#artRepeat').checked,signal,report
      }),()=>report('В очереди на экспорт…'));
      signal.throwIfAborted();
      downloadBlob(answer.blob,answer.name);
      report('Готово · '+answer.name);
    }catch(e){if(!signal.aborted)report('Ошибка экспорта. '+e.message);}
    finally{controls.forEach(b=>b.disabled=false);}
  }
  scope.onchange=update;
  onFormClosed(()=>job.abort());
  update();
}

async function createArtwork(items,format,{animation=false,fps=12,loop=true,signal=new AbortController().signal,report=()=>{}}={}){
  signal.throwIfAborted();
  const names=items.map(artName);
  if(animation){
    const blob=await animateItems(items,fps,loop,signal,report);
    return {blob,name:names[0]+'.gif'};
  }
  const zip=items.length>1?new airArchive.StoredArchive():null,taken=new Set();
  for(const [index,n] of items.entries()){
    signal.throwIfAborted();
    const name=availableArtName(names[index],format,taken);
    const step=items.length===1?'':(index+1)+' / '+items.length+' · ';
    report(step+name);
    const progress=p=>report(step+'GIF · '+Math.round(p*100)+' %');
    const blob=format==='gif'?await nodeGIF(n,signal,progress):await renderArtwork(n,format);
    signal.throwIfAborted();
    if(!zip)return {blob,name};
    zip.add(name,blob,await airArchive.crc32(blob));
  }
  return {blob:zip.finalize(),name:exportStem(board.name)+'.zip'};
}
async function artSource(n){
  const file=await blobFor(n.asset,false);
  if(!file?.size)throw Error('Источник «'+layerTitle(n)+'» недоступен. Укажите файл заново.');
  return file;
}
async function nodeGIF(n,signal,progress){
  if(n?.type==='video'){
    const file=await artSource(n),info=await toolInspect(file,signal);
    return (await movieGIF(file,info,signal,progress)).blob;
  }
  if(n?.type==='image')return (await imageGIF(await artSource(n),signal,progress)).blob;
  const moving=await animatedArtwork(n,signal,progress);
  if(moving)return moving;
  return (await imageGIF(await renderArtwork(n,'png'),signal,progress)).blob;
}
async function animateItems(items,fps,loop,signal,report){
  const frames=[],canvas=el('canvas'),ctx=canvas.getContext('2d');
  for(const n of items){
    signal.throwIfAborted();
    report('Кадр '+(frames.length+1)+' из '+items.length);
    const source=n.type==='image'?await artSource(n):await renderArtwork(n,'png',null,960);
    const bitmap=await createImageBitmap(source);
    try{
      if(!frames.length){const size=gifSize(bitmap.width,bitmap.height);canvas.width=size.width;canvas.height=size.height;}
      const k=Math.min(canvas.width/bitmap.width,canvas.height/bitmap.height);
      const w=bitmap.width*k,h=bitmap.height*k;
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(bitmap,(canvas.width-w)/2,(canvas.height-h)/2,w,h);
      frames.push(await canvasPNG(canvas));
    }finally{bitmap.close();}
  }
  return (await airGIF(new Blob(frames),{input:'sequence',width:canvas.width,height:canvas.height,
    duration:frames.length/fps,fps,loop,signal,progress:p=>report('GIF · '+Math.round(p*100)+' %')})).blob;
}

// For a frame containing moving media, sample each source at the same clock
// time. Reuse the board's SVG painter for geometry, text, cropping and order.
async function animatedArtwork(frame,signal,progress){
  if(frame&&(frame.type!=='frame'||frame.folded))return null;
  const sources=[];
  const area=frame?rect(frame):{x:-view.x/view.z,y:-view.y/view.z,w:surface.clientWidth/view.z,h:surface.clientHeight/view.z};
  try{
    for(const node of board.items){
      if(node.folded||invisible(node)||!node.asset||!['video','image'].includes(node.type))continue;
      if(frame&&node.parent!==frame.id)continue;
      const r=rect(node);
      if(r.x>=area.x+area.w||r.x+r.w<=area.x||r.y>=area.y+area.h||r.y+r.h<=area.y)continue;
      signal.throwIfAborted();
      const file=await blobFor(node.asset,false);
      if(!file?.size)continue;
      const reader=node.type==='video'?await artMovieReader(file,signal):await artImageReader(file,signal);
      if(reader)sources.push({...reader,id:node.id});
    }
    if(!sources.length)return null;
    const duration=Math.max(...sources.map(s=>s.duration)),fps=15,frames=[],count=Math.max(1,Math.round(duration*fps));
    let width,height;
    for(let i=0;i<count;i++){
      signal.throwIfAborted();
      const substitutes=new Map();
      for(const src of sources)substitutes.set(src.id,await src.at(i/fps));
      const png=await renderArtwork(frame,'png',substitutes,960);
      if(!i){
        const header=new DataView(await png.slice(0,24).arrayBuffer());
        width=header.getUint32(16);height=header.getUint32(20);
      }
      frames.push(png);
      progress(.6*(i+1)/count);
    }
    const gif=await airGIF(new Blob(frames),{input:'sequence',width,height,duration,fps,signal,progress:p=>progress(.6+p*.4)});
    return gif.blob;
  }finally{for(const src of sources)src.close();}
}
function artPoster(){
  const cv=el('canvas'),ctx=cv.getContext('2d');
  return async source=>{
    const d=gifSize(source.videoWidth||source.displayWidth,source.videoHeight||source.displayHeight);
    if(d.width!==cv.width||d.height!==cv.height){cv.width=d.width;cv.height=d.height;}
    ctx.clearRect(0,0,d.width,d.height);
    ctx.drawImage(source,0,0,d.width,d.height);
    return canvasPNG(cv);
  };
}
async function artMovieReader(file,signal){
  const media=el('video'),url=URL.createObjectURL(file),poster=artPoster();
  const close=()=>{media.removeAttribute('src');media.load();URL.revokeObjectURL(url);};
  media.muted=true;media.preload='auto';
  const event=type=>new Promise((resolve,reject)=>{
    signal.throwIfAborted();
    const events=new AbortController(),opts={signal:events.signal,once:true};
    const fail=()=>{done();reject(signal.reason||Error('Не удалось декодировать видео внутри фрейма.'));};
    const timer=setTimeout(fail,15000);
    function done(){clearTimeout(timer);events.abort();}
    signal.addEventListener('abort',fail,opts);
    media.addEventListener('error',fail,opts);
    media.addEventListener(type,()=>{done();resolve();},opts);
  });
  try{
    const loaded=event('loadeddata');media.src=url;await loaded;
    if(!(media.duration>0&&Number.isFinite(media.duration)))throw Error('Не удалось определить длину видео.');
    return {duration:media.duration,close,async at(seconds){
      const t=Math.min(seconds,Math.max(0,media.duration-.001));
      if(Math.abs(media.currentTime-t)>.0001){
        const seek=event('seeked');media.currentTime=t;await seek;
      }
      return poster(media);
    }};
  }catch(e){close();throw e;}
}
async function artImageReader(file,signal){
  const header=new Uint8Array(await file.slice(0,64).arrayBuffer());
  const magic=String.fromCharCode(...header);
  let type;
  if(magic.startsWith('GIF8'))type='image/gif';
  else if(magic.includes('WEBP')&&magic.includes('VP8X')&&(header[20]&2))type='image/webp';
  else if(magic.includes('PNG')&&new TextDecoder('latin1').decode(await file.slice(0,65536).arrayBuffer()).split('IDAT')[0].includes('acTL'))type='image/png';
  if(!type)return null;
  if(!window.ImageDecoder||!await ImageDecoder.isTypeSupported(type))throw Error('Для анимации внутри фрейма нужен браузер с ImageDecoder.');
  const decoder=new ImageDecoder({data:await file.arrayBuffer(),type,preferAnimation:true});
  const close=()=>decoder.close();
  try{
    await decoder.tracks.ready;
    const count=decoder.tracks.selectedTrack.frameCount;
    if(count<=1){close();return null;}
    const end=[],poster=artPoster();
    let duration=0;
    for(let i=0;i<count;i++){
      signal.throwIfAborted();
      const {image}=await decoder.decode({frameIndex:i});
      duration+=Math.max(.01,(image.duration||66667)/1e6);end.push(duration);image.close();
    }
    let prev=-1,part;
    return {duration,close,async at(seconds){
      const index=Math.max(0,end.findIndex(t=>t>seconds%duration));
      if(index!==prev){
        const {image}=await decoder.decode({frameIndex:index});
        try{part=await poster(image);prev=index;}finally{image.close();}
      }
      return part;
    }};
  }catch(e){close();throw e;}
}
