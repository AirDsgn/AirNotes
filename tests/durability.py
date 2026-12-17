"""Check byte boundaries, abort propagation, independent workers and memory release."""
from media import *
def main(out):
    file=fixture(out/'in');r={}
    with sync_playwright() as pw,launch(pw) as b:
        p=page_for(b,WEB,r)
        cdp=p.context.new_cdp_session(p)
        def usage():
            cdp.send('HeapProfiler.collectGarbage')
            return {**cdp.send('Runtime.getHeapUsage'),'workers':len(p.workers)}
        r['home']=usage()
        assert not any('.wasm' in k for k in r['network'])
        code=(ROOT/'tools/browser/read.js').read_text()+'\n'+(ROOT/'tests/read_cache.js').read_text()
        r['cache']=p.evaluate("""async body=>{
          const url=URL.createObjectURL(new Blob([body],{type:'text/javascript'}));
          const worker=new Worker(url);
          try{return await new Promise((resolve,reject)=>{
            worker.onmessage=e=>resolve(e.data);worker.onerror=e=>reject(new Error(e.message));worker.postMessage(1);
          });}finally{worker.terminate();URL.revokeObjectURL(url);}
        }""",code)
        print(r['cache'],flush=True)
        assert r['cache']['checked']>40e6
        import_work(p,file)
        r['codec']=bench(p,"""const a=new AbortController(),b=new AbortController();
          const x=createEditWorker(a.signal),y=createEditWorker(b.signal);
          const p=x.exec(file,['airnotes-probe'],'p.json','application/json',noop).catch(e=>e.name);
          const q=y.exec(file,['airnotes-probe'],'r.json','application/json',noop);
          a.abort();
          try{return [await p,JSON.parse(await (await q).text()).streams.length];}finally{x.close();y.close();}""")
        assert r['codec']['result']==['AbortError',2]
        r['lut']=bench(p,"""const a=new AbortController();
          const p=gradeWorker(recipe,a.signal).then(()=>false,e=>e.name);
          a.abort();
          const tables=await Promise.all([.3,.4,.5,.6].map(ev=>savedGrade({...recipe,ev},s)));
          const match=await Promise.all(tables.map(async(grid,i)=>hex(await hashBlock(grid))===hex(await hashBlock(gradeGrid({...recipe,ev:[.3,.4,.5,.6][i]},33)))));
          for(let i=0;i<10;i++)await savedGrade({...recipe,temp:i*5},s);
          return [await p,match.every(Boolean),readyGrids.size];""")
        assert r['lut']['result']==['AbortError',True,8],r
        r['archive']=bench(p,"""const a=new Blob(Array(19).fill(file)),hashes=await airMediaHashes(a,noop);
          let ok=true;for(let i=0;i<hashes.length;i++)if(hashes[i]!==hex(await hashBlock(await a.slice(i*backupChunk,(i+1)*backupChunk).arrayBuffer())))ok=false;
          const packed=await packVideoProject('Проверка',{version:2,sources:[{id:'clip',name:'Видео',fileSize:a.size}],clips:[]},new Map([['clip',a]])),pos=5*1024*1024;
          const corrupted=new Blob([packed.slice(0,pos),new Uint8Array([new Uint8Array(await packed.slice(pos,pos+1).arrayBuffer())[0]^1]),packed.slice(pos+1)]);
          let blocked=false;try{await unpackVideoProject(corrupted,noop);}catch{blocked=true;}
          const good=await unpackVideoProject(packed,noop);
          return [ok,blocked,hashes.length,good.files.get('clip').size===a.size];""")
        assert r['archive']['result']==[True,True,3,True],r['archive']
        r['repeat']=[]
        for i in range(3):
            job=bench(p,"""const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
                const {result}=await toolRun(file,info,toolConvertPlan(info,'mov',true),s,noop);
                return [JSON.parse(await b.text()).streams.length,result.size];""")
            assert job['result'][0]==2
            r['repeat'].append(usage())
        r['whileOpen']=p.evaluate('()=>[!!airCompilation,!!warmCodec,!!airIdleGrade,!!airStandby]')
        # CDP freeze/active does not trigger visibilitychange in headless mode.
        # Measure real idle expiry of each independent timer. The headed test
        # in background.py separately exercises actual tab switches.
        p.wait_for_function('()=>!airCompilation&&!warmCodec&&!airIdleGrade&&!airStandby&&readyGrids.size===0',timeout=67000)
        p.wait_for_timeout(320)
        r['idle']=usage()
        r['cachedAfterIdle']=p.evaluate('readyGrids.size')
        assert r['cachedAfterIdle']==0
        assert r['repeat'][-1]['backingStorageSize']-r['idle']['backingStorageSize']>3*1024*1024
        print(r['whileOpen'],r['home'],r['idle'],flush=True)
        assert len(p.workers)==0,len(p.workers)
        assert not r['errors']
        assert not any(a.startswith('error ') for a in r['messages'])
        # A new encoder should be possible after inactive workers have closed.
        r['resume']=bench(p,"""const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
            return JSON.parse(await b.text()).streams.length;""")
        assert r['resume']['result']==2
        r['complete']=True
    (out/'checks.json').write_text(json.dumps(r,indent=2,ensure_ascii=False))
if __name__=='__main__':main(pathlib.Path(sys.argv[1]))
