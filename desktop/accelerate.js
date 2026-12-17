// Use the original color tables, timeline geometry and validation code.
// Multi-track mixing, motion, keys, captions, nontrivial transforms and
// animated effects remain with the editor's WebGL2/WebCodecs compositor.
function nativeClipCandidate(data) {
  if(!window.airDesktop||data.container!=='mp4'||data.layers.length!==1||
    data.titles?.length||data.view.cropped||data.recovery||data.tailFrom)return false;
  const {layout,opt,length,passthrough}=data;
  const l=data.layers[0],{clip,fx,space,size,part}=l;
  if(l.still||l.negative||!l.fixed||l.key||clip.kind!=='video'||
    clip.scale!==1||clip.x!==.5||clip.y!==.5||hasCrop(clip.crop)||frameFilter(layout)!=='none'||
    part.at||part.a||Math.abs(part.b-length)>.0001||space.rotation||space.mirror!=='no'||
    l.sw!==opt.width||l.sh!==opt.height||size.w!==opt.width||size.h!==opt.height||
    data.view.w!==opt.width||data.view.h!==opt.height||opt.width%2||opt.height%2||
    !Number.isFinite(opt.video)||!Number.isFinite(opt.fps)||opt.reels)return false;
  if(passthrough&&(passthrough.input!==l.input||passthrough.mixed||passthrough.stream!==0||passthrough.codec!=='aac'))return false;
  if(fx&&(fx.sharp||fx.denoise||fx.zoom||fx.flicker||fx.poses||fx.light||fx.cuts))return false;
  if(fx?.grid&&(!(fx.grid instanceof Float32Array)||fx.grid.length!==33**3*3))return false;
  return !!(l.aligned||fx?.grid);
}

function nativeMP4(info){
  const flip=info.flip;
  return ['mov','mp4'].includes(info.type)&&!info.rotation&&
    !(typeof flip==='object'&&flip?Object.values(flip).some(Boolean):flip)&&
    info.width%2===0&&info.height%2===0&&info.width<=8192&&info.height<=8192&&
    info.fps>=1&&info.fps<=240&&Math.abs(info.videoStart||0)<.002;
}

async function nativeClip(data,signal,progress,onEngine){
  if(!nativeClipCandidate(data))return null;
  try{
    const {opt,length,files,passthrough}=data,layer=data.layers[0],file=files[layer.input];
    const grid=layer.fx?.grid;
    // Without a hardware encoder the editor's SIMD LUT is faster than
    // another CPU conversion through FFmpeg's RGB lut3d filter.
    if(grid&&window.VideoEncoder&&window.VideoDecoder&&!await window.airDesktop.hasHardware())return null;
    signal.throwIfAborted();
    const info=await toolReadMedia(file,signal);
    if(!nativeMP4(info)||Math.abs((info.videoDuration||info.duration)-length)>.002||
      info.width!==opt.width||info.height!==opt.height||
      (!grid&&Math.abs(info.fps-opt.fps)>.001)||
      (passthrough&&(info.audio.length!==1||info.audio[0].codec!=='aac'||
                     Math.abs(info.audio[0].start)>.04||Math.abs(info.duration-length)>.04)))return null;
    onEngine('FFmpeg · H.264');
    const job={kind:grid?'grade':'transcode',width:opt.width,height:opt.height,
      fps:opt.fps,duration:length,rate:Math.round(opt.video),audio:passthrough?'copy':'none'};
    const {blob,encoder}=await window.airDesktop.encode(job,file,grid,signal,t=>progress(t*length));
    const out=await toolReadMedia(blob,signal);
    if(out.codec!=='avc'||out.width!==opt.width||out.height!==opt.height||
       out.audio.length!==Number(!!passthrough)||Math.abs(out.duration-length)>1/opt.fps+.005||
       Math.abs(out.fps-opt.fps)>.05)throw Error('Не совпадают параметры готового видео');
    onEngine('FFmpeg · '+encoder);
    AirFast.log('Экспорт Desktop',{encoder,frames:Math.round(length*opt.fps),lut:!!grid});
    return blob;
  }catch(err){
    signal.throwIfAborted();AirFast.log('Резервный видеорендер',{reason:err.message});
    return null;
  }
}

async function nativeConversion(file,info,plan,signal,report,validate){
  if(!window.airDesktop||!nativeMP4(info)||plan.copyVideo||plan.type!=='mp4'||
    plan.video!=='avc'||info.audio.length>1||plan.audio.length>1||
    plan.audio.some(a=>a.codec!=='aac')||info.audio.some(t=>t.channels>2))return null;
  try{
    const audio=plan.audio[0],job={
      kind:'transcode',width:info.width,height:info.height,rate:Math.round(plan.videoRate),
      duration:info.duration,fps:info.fps,audio:audio?(audio.copy?'copy':'aac'):'none',
      audioRate:audio?Math.round(audio.rate):0
    };
    report('Кодируем H.264',0);
    const {blob,encoder}=await window.airDesktop.encode(job,file,null,signal,
      p=>report('Кодируем H.264',p*.96));
    if(plan.mode==='compress'&&(blob.size>=file.size||blob.size>plan.bytes*1.15+2048))return null;
    const result=await validate(blob);
    signal.throwIfAborted();
    AirFast.log('Конвертер Desktop',{encoder,bytes:result.size,seconds:info.duration});
    return {result,method:'FFmpeg · '+encoder};
  }catch(err){
    signal.throwIfAborted();AirFast.log('Резервная конвертация',{reason:err.message});
    return null;
  }
}
