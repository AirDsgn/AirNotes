"""Switch real tabs in a disposable headed Chromium on a private test display.
Playwright keeps tabs focused for automation. This test uses DevTools directly
on the browser it starts, without a focus override or lifecycle simulation.
"""
from media import fixture,ARGS,WEB,CHROME
from pathlib import Path
from websockets.sync.client import connect
import json,subprocess,tempfile,sys,time,contextlib,base64,hashlib

@contextlib.contextmanager
def browser():
    with tempfile.TemporaryDirectory() as root:
        flags=[CHROME,*ARGS,'--no-default-browser-check','--remote-debugging-port=0',
               '--remote-debugging-address=127.0.0.1','--user-data-dir='+root,'about:blank']
        proc=subprocess.Popen(flags,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            active=Path(root)/'DevToolsActivePort'
            start=time.monotonic()
            while not active.exists():
                if proc.poll() is not None or time.monotonic()-start>12:raise RuntimeError('Test browser unavailable')
                time.sleep(.025)
            port,path=active.read_text().splitlines()[:2]
            with connect('ws://127.0.0.1:'+port+path,proxy=None,max_size=10*1024**2) as ch:
                n=0
                def send(method,params=None,sid=None):
                    nonlocal n
                    n+=1
                    msg={'id':n,'method':method,'params':params or {}}
                    if sid:msg['sessionId']=sid
                    ch.send(json.dumps(msg))
                    while True:
                        reply=json.loads(ch.recv(timeout=16))
                        if reply.get('id')!=n:continue
                        if 'error' in reply:raise RuntimeError(reply)
                        return reply['result']
                try:yield send
                finally:send('Browser.close')
            proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)

def main(out):
    source=fixture(out/'in').resolve()
    r={}
    with browser() as send:
        def targets():
            return send('Target.getTargets')['targetInfos']
        page=next(t for t in targets() if t['type']=='page' and t['url']=='about:blank')
        target=page['targetId']
        session=send('Target.attachToTarget',{'targetId':target,'flatten':True})['sessionId']
        def page_call(method,**params):
            return send(method,params,session)
        def js(expr):
            data=page_call('Runtime.evaluate',expression=expr,returnByValue=True,awaitPromise=True)
            if 'exceptionDetails' in data:raise RuntimeError(data)
            return data['result'].get('value')
        def wait_for(expr):
            at=time.monotonic()
            while not js(expr):
                if time.monotonic()-at>8:raise TimeoutError(expr)
                time.sleep(.035)
        def status():
            page_call('HeapProfiler.collectGarbage')
            return {**js("""({tab:document.visibilityState,grids:readyGrids.size,compiled:!!airCompilation,
               encoder:!!warmCodec,color:!!airIdleGrade,spare:!!airStandby,events:window.transitions})"""),
              'heap':page_call('Runtime.getHeapUsage'),'workers':sum(t['type']=='worker' for t in targets())}
        page_call('Page.navigate',url=WEB)
        wait_for('typeof libraryReady!=="undefined"&&libraryReady&&!booting')
        js("""window.transitions=[];document.addEventListener('visibilitychange',()=>window.transitions.push(document.visibilityState));
          {const input=document.createElement('input');input.type='file';input.hidden=true;input.id='withMedia';document.body.append(input);}true""")
        node=page_call('DOM.querySelector',nodeId=page_call('DOM.getDocument')['root']['nodeId'],selector='#withMedia')['nodeId']
        page_call('DOM.setFileInputFiles',nodeId=node,files=[str(source)])
        def run(name):
            response=js("""(async()=>{
                const file=document.getElementById('withMedia').files[0],s=new AbortController().signal;
                const info=await toolInspect(file,s);
                const src={...info,blob:file,id:'fixture',name:file.name,audioCount:info.audio.length};
                const {blob}=await renderEffectSource(src,{ev:7*.05,shadows:12},{from:0,to:.5},s,()=>{});
                const bytes=await new Promise((resolve,reject)=>{
                    const reader=new FileReader();
                    reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(reader.error);reader.readAsDataURL(blob);
                });
                await toolInspect(file,s);
                const probe=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,()=>{});
                let data;
                for(let i=0;i<8;i++)data=await savedGrade({shadows:12,ev:i*.05},s);
                return [JSON.parse(await probe.text()).streams.length,hex(await hashBlock(data)),bytes];
                })()""")
            # Decode the actual file. A headed video surface may still be blank
            # at loadeddata, particularly with software compositing in Xvfb.
            movie=base64.b64decode(response.pop().split(',',1)[1],validate=True)
            path=out/(name+'.mp4')
            path.write_bytes(movie)
            pixels=subprocess.check_output(['ffmpeg','-v','error','-i',path,'-an',
                '-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
            frame=640*360*3
            assert len(pixels)==15*frame,len(pixels)
            for i in range(15):
                data=pixels[i*frame:(i+1)*frame]
                assert max(data)>180 and min(data)<40
            return response+[hashlib.sha256(pixels).hexdigest()]
        first=run('before')
        r['active']=status()
        print(r['active'],flush=True)
        assert r['active']['tab']=='visible' and r['active']['grids']==8 and r['active']['compiled']
        alt=send('Target.createTarget',{'url':'about:blank','newWindow':False})['targetId']
        send('Target.activateTarget',{'targetId':alt})
        wait_for('document.hidden')
        wait_for('!airCompilation&&!warmCodec&&!airIdleGrade&&!airStandby&&!readyGrids.size')
        r['hidden']=status()
        print(r['hidden'],flush=True)
        for key in ['grids','spare','compiled','encoder','color']:assert not r['hidden'][key],key
        assert r['active']['heap']['backingStorageSize']-r['hidden']['heap']['backingStorageSize']>3*1024*1024
        send('Target.activateTarget',{'targetId':target})
        wait_for('!document.hidden')
        second=run('after')
        assert first==second
        r.update(before=first,after=second)
        r['resumed']=status()
        assert r['resumed']['events'][-2:]==['hidden','visible'] and r['resumed']['grids']==8
        print('Rendered again',second,flush=True)
        (out/'checks.json').write_text(json.dumps(r,indent=2,ensure_ascii=False))
if __name__=='__main__':main(Path(sys.argv[1]))
