"""End-to-end WebCodecs, WASM, LUT, effects and container tests on local fixtures."""
from preflight import *
import subprocess,hashlib
ORIGINAL=os.environ.get('AIRNOTES_ORIGINAL','http://127.0.0.1:38420/AirNotes.html')
def fixture(folder):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'check.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=30',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','4','-c:v','libx264','-preset','fast',
        '-crf','19','-g','30','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-y',path],check=True)
    return path
def track_info(file):
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,r_frame_rate,sample_rate,duration,nb_frames:format=duration','-of','json',file]))
    info['sha256']=hashlib.sha256(file.read_bytes()).hexdigest()
    info['bytes']=file.stat().st_size
    for typ in ('a','v'):
        if not any(('width' if typ=='v' else 'sample_rate') in s for s in info['streams']):continue
        info[typ]=subprocess.check_output(['ffmpeg','-v','error','-i',file,'-map','0:'+typ,'-f','hash','-hash','sha256','-'],text=True).strip()
    return info
def import_work(p,file):
    p.locator('#converterInput').evaluate("e=>{const f=document.createElement('input');f.type='file';f.id='qaLocal';f.hidden=true;document.body.append(f)}")
    p.set_input_files('#qaLocal',file)
    return p.evaluate("""async()=>{
      const file=document.querySelector('#qaLocal').files[0],ctl=new AbortController(),s=ctl.signal,noop=()=>{};
      const info=await toolInspect(file,s),src={...info,blob:file,id:'fixture',name:file.name,audioCount:info.audio.length};
      const recipe={ev:.4,temp:14,tint:7,contrast:18,sat:115,midWheel:'#92aa80',shadows:23,highlights:-10,blue:[0,.1,0],hue:162,selective:37};
      window.testAN={file,ctl,s,noop,info,src,recipe};return [info.width,info.height,info.duration,info.codec,info.audio.length];
    }""")
def bench(p,body):
    return p.evaluate("""async()=>{
       const {file,ctl,s,noop,info,src,recipe}=window.testAN;
       const start=performance.now();
       const result=await (async()=>{"""+body+"""})();
       return {ms:Math.round((performance.now()-start)*100)/100,result};
    }""")
def export(p,body,path):
    with p.expect_download(timeout=120000) as download:
        info=bench(p,body+"""
        downloadBlob(result,'proof.'+type);return {size:result.size,method};""")
    download.value.save_as(path)
    info.update(track_info(path))
    print(path.name,info['ms'],info['bytes'],info['result']['method'],flush=True)
    return info
def run(browser,url,folder,file):
    folder.mkdir(parents=True,exist_ok=True)
    report={};p=page_for(browser,url,report)
    try:
        report['input']=import_work(p,file)
        assert report['input']==[640,360,4,'avc',1],report['input']
        report['probe']=bench(p,"""const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
          return JSON.parse(await b.text()).streams.map(t=>t.codec_name)""")
        print('Probe',report['probe'],flush=True)
        report['grade']=bench(p,"""const out=[];let lut='';
          for(let i=0;i<17**3*3;i++)lut+=String.fromCharCode((i*53)%256);
          for(let i=0;i<9;i++){
            const f={...recipe,ev:.05*i};if(i>4)Object.assign(f,{lut:btoa(lut),lutMix:70});
            const a=performance.now(),grid=await gradeWorker(f,s);
            const t=performance.now()-a;out.push({ms:t,hash:hex(await hashBlock(grid))});
            if(out.at(-1).hash!==hex(await hashBlock(gradeGrid(f,33))))throw Error('Worker output differs');
          }return out""")
        print('LUT',round(report['grade']['ms'],2),flush=True)
        report['titles']=bench(p,"await titleFontReady();return document.fonts.check('28px \"AirNotes Captions\"')")
        report['archive']=bench(p,"""const batch=new Blob(Array(66).fill(file));
          const draft={version:2,sources:[{id:'media',name:'Клип',fileSize:batch.size}],clips:[]};
          const data=await packVideoProject('Пример',draft,new Map([['media',batch]]));
          const restored=await unpackVideoProject(data);
          if(restored.files.get('media').size!==batch.size)throw Error('Faulty media restore');
          return [data.size,hex(await hashBlock(await data.slice(0,2500).arrayBuffer()))]""")
        for key,body in {
            'convert.mov':"const type='mov',{result,method}=await toolRun(file,info,toolConvertPlan(info,type,true),s,noop);",
            'compress.mp4':"const type='mp4',{result,method}=await toolRun(file,info,toolCompressionPlan(info,36),s,noop);",
            'clean.flac':"const type='flac',method='WASM audio',{blob:result}=await cleanTrackAudio(src,0,0,4,{clean:12,speech:true},s,noop);",
            'effect.mp4':"const type='mp4',{blob:result,engine:method}=await renderEffectSource(src,{...recipe,sharp:.4,denoise:1},null,s,noop);",
            'motion.mp4':"const type='mp4',{blob:result,engine:method}=await renderEffectSource(src,{...recipe,shake:1,zoom:3,flicker:1},null,s,noop);",
            'cube.mp4':"""const type='mp4',method='WASM grade',cube=gradeCubeBlob(recipe);
              const flags=['-hide_banner','-loglevel','error','-threads','1','-i','/media/source','-an','-filter_threads','1','-vf','format=gbrp,lut3d=file=/grade.cube:interp=trilinear,format=yuv420p','-t','1.5','-c:v','libx264','-preset','veryfast','-crf','15','-threads','1','/cube.mp4'];
              const result=await exportLocalEdit(file,flags,'cube.mp4','video/mp4',s,noop,null,[cube]);""",
            'caption.mp4':"""await titleFontReady();
              const font=typeof airCaptionFont==='function'?await airCaptionFont():document.getElementById('captionTypeface').textContent.trim();
              const type='mp4',method='WASM captions',ass='[Script Info]\\nScriptType: v4.00+\\nPlayResX: 640\\nPlayResY: 360\\n[V4+ Styles]\\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\\nStyle: Normal,DejaVu Sans,36,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,2,10,10,20,1\\n[Events]\\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\\nDialogue: 0,0:00:00.00,0:00:01.00,Normal,,0,0,0,,Пример AirNotes\\n';
              const flags=['-hide_banner','-loglevel','error','-threads','1','-i','/media/source','-an','-filter_threads','1','-vf','ass=/titles.ass:fontsdir=/caption-fonts','-t','1','-c:v','libx264','-preset','veryfast','-crf','15','-threads','1','/caption.mp4'];
              const result=await exportLocalEdit(file,flags,'caption.mp4','video/mp4',s,noop,{font,ass});"""
        }.items():
            try:report[key]=export(p,body,folder/key)
            except Exception as e:
                report[key]={'failure':str(e)[:1600]};print(key,str(e)[:490],flush=True)
        report['cancel']=bench(p,"""coolCodec();const a=new AbortController(),w=createEditWorker(a.signal);
              const probe=w.exec(file,['airnotes-probe'],'probe.json','application/json',noop);a.abort();
              const reason=await probe.then(()=>'completed',e=>e.name);
              const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
              return [reason,JSON.parse(await b.text()).streams.length]""")
        assert report['cancel']['result']==['AbortError',2]
        assert not report['errors']
        assert not any(isinstance(a,dict) and 'failure' in a for a in report.values())
    finally:
        (folder/'media.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        p.context.close()
    return report
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1]);file=fixture(out/'in');reports=[]
    with sync_playwright() as pw, launch(pw) as b:
        for label,url in [('desktop',WEB),('original',ORIGINAL)]:
            if len(sys.argv)<3 or label==sys.argv[2]:
                print(label,flush=True)
                reports.append(run(b,url,out/label,file))
    if len(reports)==2:
        a,b=reports
        assert [r['hash'] for r in a['grade']['result']]==[r['hash'] for r in b['grade']['result']]
        for k,v in a.items():
            if isinstance(v,dict) and 'sha256' in v:
                print(k,'decoded video',v.get('v')==b[k].get('v'),'audio',v.get('a')==b[k].get('a'))
                assert ('a' in v or 'v' in v) and all(v.get(t)==b[k].get(t) for t in ('a','v')),k
        assert a['archive']['result']==b['archive']['result']

