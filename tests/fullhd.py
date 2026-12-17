"""Time and compare longer exports with a 1920×1080 or 3840×2160 source."""
from benchmark import *
def generate(to,width,height,sec):
    to.mkdir(exist_ok=True,parents=True)
    path=to/'full.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'testsrc2=size={width}x{height}:rate=30',
        '-f','lavfi','-i','sine=frequency=1770:sample_rate=48000','-t',str(sec),'-c:v','libx264','-threads','4','-preset','veryfast',
        '-crf','18','-g','60','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-y',path],check=True)
    return path
def go(out,width,height,sec,rounds):
    results=[]
    sample=generate(out,width,height,sec)
    print('source',sample.stat().st_size,flush=True)
    ops={
        'remux.mov':"const type='mov',{result,method}=await toolRun(file,info,toolConvertPlan(info,type,true),s,noop);",
        'compress.mp4':"const type='mp4',{result,method}=await toolRun(file,info,toolCompressionPlan(info,36),s,noop);",
        'effect.mp4':"const type='mp4',{blob:result,engine:method}=await renderEffectSource(src,{...recipe,sharp:.4,denoise:1},null,s,noop);",
        'motion.mp4':"const type='mp4',{blob:result,engine:method}=await renderEffectSource(src,{...recipe,shake:1,zoom:3,flicker:1},null,s,noop);"
    }
    with sync_playwright() as pw:
        for i in range(rounds):
            for group,url in [('desktop',WEB),('original',ORIGINAL)][::(1 if i%2==0 else -1)]:
                entry={'group':group,'i':i,'metrics':{},'outputs':{}}
                print(i,group,flush=True)
                with launch(pw) as browser:
                    p=page_for(browser,url,entry)
                    entry['input']=import_work(p,sample)
                    assert entry['input'][:3]==[width,height,sec],entry['input']
                    p.set_default_timeout(240000)
                    for key,code in ops.items():
                        if i==0:
                            f=export(p,code,out/(group+'-'+key))
                            assert abs(float(f['format']['duration'])-sec)<.08
                            v=next(s for s in f['streams']if 'width'in s)
                            assert [v['width'],v['height'],int(v['nb_frames'])]==[width,height,30*sec],v
                        else:
                            f=bench(p,code+'return {size:result.size,method};')
                            print(key,f,flush=True)
                        entry['metrics'][key]=f['ms']
                        entry['outputs'][key]=f
                    entry['process']=renderer(browser)
                    assert not entry['errors'] and not any(s.startswith('error ') for s in entry['messages'])
                    entry['motionKey']=p.evaluate("async()=>motionCacheKey(testAN.src,0,testAN.src.duration,testAN.s)")
                    assert p.evaluate("()=>testAN.file.size")==sample.stat().st_size
                results.append(entry)
                (out/'runs.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
                if len(results)>1:
                    assert results[0]['motionKey']==entry['motionKey']
                    for key in ops:
                        a=results[0]['outputs'][key]
                        b=entry['outputs'][key]
                        if i==0:
                            for k in ['v','a']:
                                assert a.get(k)==b.get(k),(key,k,a.get(k),b.get(k))
                        assert a['result']['method']==b['result']['method']
    analyze(out,results)
if __name__=='__main__':
    go(pathlib.Path(sys.argv[1]),*map(int,sys.argv[2:]))
