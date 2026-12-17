"""Check core functionality in more than one browser engine. Linux/headless only."""
from ui import *

def run(p,r,d):
    p.set_default_timeout(22000)
    r['browser']=p.evaluate("""()=>({ua:navigator.userAgent,secure:isSecureContext,VideoEncoder:typeof VideoEncoder,VideoDecoder:typeof VideoDecoder,
       database:db?.name,temporary:!!db?.temporary,wasm:!!WebAssembly.compileStreaming,media:typeof AirMedia})""")
    print(d.name,r['browser'],flush=True)
    capture(p,d,'home',500)
    assert r['browser']['secure'] and not r['browser']['temporary']
    p.click('#newBoard')
    p.fill('#boardName','Первая доска')
    p.locator('[name=template][value=ideas]').check(force=True)
    p.click('#modalForm button[type=submit]')
    p.wait_for_function("()=>board&&board.items.length===4")
    assert p.evaluate('()=>waitForWrites()')
    capture(p,d,'ideas')
    p.reload(wait_until='domcontentloaded')
    ready(p)
    assert p.evaluate('notebooks.length===1')
    r['file']=import_work(p,d.parent/'in/check.mp4')
    assert r['file']==[640,360,4,'avc',1]
    r['probe']=bench(p,"""const b=await exportLocalEdit(file,['airnotes-probe'],'probe.json','application/json',s,noop);
          return JSON.parse(await b.text()).streams.map(t=>t.codec_name)""")
    assert r['probe']['result']==['h264','aac']
    r['lut']=bench(p,"""const a=await gradeWorker(recipe,s);
      return [hex(await hashBlock(a)),hex(await hashBlock(gradeGrid(recipe,33)))]""")
    assert len(set(r['lut']['result']))==1
    r['mov']=bench(p,"""const {result,method}=await toolRun(file,info,toolConvertPlan(info,'mov',true),s,noop);
      return [result.size,method]""")
    r['sound']=bench(p,"""const a=await cleanTrackAudio(src,0,0,4,{clean:12,speech:true},s,noop);
      return [a.blob.size,hex(await hashBlock(await a.blob.arrayBuffer()))]""")
    print(r['probe'],r['mov'],r['sound'],flush=True)
    if p.url==WEB:
        p.click('#help')
        imported=save(p,d/'AirNotes.html',lambda:p.click('#launcher'))
        assert imported.read_bytes()==(ROOT/'original/AirNotes.html').read_bytes()
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1]);fixture(out/'in')
    with sync_playwright() as pw:
        with getattr(pw,sys.argv[2]).launch(headless=True) as browser:
            a=wrap(browser,WEB,out/'desktop',run)
            b=wrap(browser,ORIGINAL,out/'original',run)
            for k in ('probe','lut','mov','sound'):
                assert a[k]['result']==b[k]['result'],k
            print(compare(out/'desktop',out/'original'))
