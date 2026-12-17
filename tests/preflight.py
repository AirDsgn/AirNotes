"""Inspect an instance of AirNotes using local Chromium. Never accesses a user's profile."""
import os, pathlib, sys, json, time
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
FILE=(ROOT/'original/AirNotes.html').as_uri()
WEB=os.environ.get('AIRNOTES_URL','http://localhost:38421/')
CHROME=os.environ.get('CHROMIUM') or __import__('shutil').which('chromium')
ARGS=['--disable-background-networking','--no-first-run','--disable-component-update','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--no-sandbox','--disable-extensions','--disable-features=Translate']
def launch(pw):
    return pw.chromium.launch(executable_path=CHROME,headless=True,args=ARGS)
def page_for(browser,url,report,w=1440,h=900):
    ctx=browser.new_context(accept_downloads=True,locale='ru-RU',viewport={'width':w,'height':h},timezone_id='Europe/Moscow')
    page=ctx.new_page()
    page.set_default_timeout(20000)
    report.update(errors=[],network=[],messages=[],workers=[])
    page.on('pageerror',lambda e:report['errors'].append(str(e)[:540]))
    page.on('request',lambda r:report['network'].append(r.url[:118]) if r.url.startswith(('http:','https:')) else None)
    page.on('console',lambda m:report['messages'].append(m.type+' '+m.text[:200]) if m.type in ('error','warning') or '[AirNotes' in m.text else None)
    page.on('worker',lambda worker:report['workers'].append(worker.url[:120]))
    t=time.perf_counter()
    page.goto(url,wait_until='domcontentloaded')
    page.wait_for_function('typeof booting!=="undefined" && !booting && libraryReady')
    page.evaluate('async()=>{await document.fonts.ready;await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))}')
    report['time']=round(1000*(time.perf_counter()-t),1)
    return page
def shot(page,out):
    page.screenshot(path=out,animations='disabled',caret='hide',timeout=12000)
def probe(p):
    cdp=p.context.new_cdp_session(p)
    cdp.send('HeapProfiler.collectGarbage')
    return {**p.evaluate('''()=>({nav:performance.getEntriesByType('navigation').map(n=>[n.responseEnd,n.domContentLoadedEventEnd,n.loadEventEnd,n.transferSize,n.decodedBodySize])[0],
    scripts:Array.from(document.scripts,s=>[s.id,s.textContent.length]),
    capabilities:{secure:isSecureContext,db:db?.name,temp:!!db?.temporary,workers:!!window.Worker,webcodecs:!!window.VideoEncoder,fs:!!window.showOpenFilePicker},
    title:document.title,boardCount:boards.length,notes:notebooks.length,
    screen:document.body.innerText.slice(0,360)})'''),'heap':cdp.send('Runtime.getHeapUsage')}
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw, launch(pw) as browser:
        info={}
        page=page_for(browser,sys.argv[2] if len(sys.argv)>2 else FILE,info)
        shot(page,out/'home.png')
        info.update(probe(page))
        print(json.dumps(info,ensure_ascii=False,indent=2)[:2900])
        (out/'preflight.json').write_text(json.dumps(info,indent=2,ensure_ascii=False))

