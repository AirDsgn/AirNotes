"""Interleaved cold runs; inputs, effects, timing and process scopes are explicit."""
from media import *
from statistics import median
import re
def renderer(browser):
    cdp=browser.new_browser_cdp_session()
    processes=cdp.send('SystemInfo.getProcessInfo')['processInfo']
    cdp.detach()
    renderers=[e for e in processes if e['type']=='renderer']
    if not renderers:return {}
    # Each launch owns one active tab. Do not include the idle spare renderer.
    pid=max(renderers,key=lambda e:e['cpuTime'])['id']
    try:
        status=pathlib.Path(f'/proc/{pid}/status').read_text()
        return {field:round(int(n)/1024,2) for field,n in re.findall(r'(RssAnon|VmRSS|VmHWM):\s+(\d+)',status)}
    except OSError:return {}
cases={
    'probe':"""const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
      return JSON.parse(await b.text()).streams.map(t=>t.codec_name)""",
    'grade':"""let lut='',bytes=0;for(let i=0;i<17**3*3;i++)lut+=String.fromCharCode((i*53)%256);
      for(let i=0;i<9;i++){const f={...recipe,ev:.05*i};if(i>4)Object.assign(f,{lut:btoa(lut),lutMix:70});
        const grid=await gradeWorker(f,s);bytes+=grid.byteLength;}return bytes""",
    'archive':"""const batch=new Blob(Array(66).fill(file));
       const draft={version:2,sources:[{id:'media',name:'Клип',fileSize:batch.size}],clips:[]};
       const data=await packVideoProject('Пример',draft,new Map([['media',batch]]));return data.size;""",
    'remux':"""const {result,method}=await toolRun(file,info,toolConvertPlan(info,'mov',true),s,noop);return [result.size,method]""",
    'compress':"""const {result,method}=await toolRun(file,info,toolCompressionPlan(info,36),s,noop);return [result.size,method]""",
    'effect':"""const {blob,engine}=await renderEffectSource(src,{...recipe,sharp:.4,denoise:1},null,s,noop);return [blob.size,engine]""",
    'motion':"""const {blob,engine}=await renderEffectSource(src,{...recipe,shake:1,zoom:3,flicker:1},null,s,noop);return [blob.size,engine]""",
}
def measure(browser,url,sample,keys):
    report={}
    p=page_for(browser,url,report)
    cdp=p.context.new_cdp_session(p)
    cdp.send('HeapProfiler.collectGarbage')
    metrics={'home':report['time']}
    metrics.update(renderer(browser))
    metrics.update({k:round(v/1048576,3) for k,v in cdp.send('Runtime.getHeapUsage').items()if k in ('usedSize','backingStorageSize')})
    metrics.update(p.evaluate("""()=>{const nav=performance.getEntriesByType('navigation')[0],assets=performance.getEntriesByType('resource');
        return {loaded:[nav,...assets].reduce((s,r)=>s+r.encodedBodySize,0),dcl:nav.domContentLoadedEventEnd}}"""))
    assert not any('.wasm' in url for url in report['network'])
    assert import_work(p,sample)==[640,360,4,'avc',1]
    results={}
    for key in keys:
        data=bench(p,cases[key])
        results[key]=data['result']
        metrics[key]=data['ms']
    assert not report['errors'] and not any(m.startswith('error ') for m in report['messages']),report
    return metrics,results
def analyze(out,runs):
    allkeys=runs[0]['metrics'].keys()
    pairs={}
    for k in allkeys:
        summary={group:round(median(r['metrics'][k] for r in runs if r['group']==group),3) for group in ('original','desktop')}
        summary['delta%']=round(100*summary['desktop']/summary['original']-100,2) if summary['original'] else 0
        print(k,summary)
        pairs[k]=summary
    (out/'summary.json').write_text(json.dumps(pairs,indent=2))
    return pairs
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
    n=int(sys.argv[2]) if len(sys.argv)>2 else 8
    keys=sys.argv[3:] or list(cases)
    sample=fixture(out/'in')
    runs=[]
    with sync_playwright() as pw:
        for i in range(n):
            for group,url in [('original',ORIGINAL),('desktop',WEB)][::(1 if i%2==0 else -1)]:
                with launch(pw) as browser:
                    metrics,results=measure(browser,url,sample,keys)
                    runs.append(dict(group=group,i=i,metrics=metrics,results=results))
                print(i,group,metrics,flush=True)
                (out/'runs.json').write_text(json.dumps(runs,ensure_ascii=False,indent=2))
                if len(runs)>1:assert runs[0]['results']==results, (runs[0]['results'],results)
    analyze(out,runs)
