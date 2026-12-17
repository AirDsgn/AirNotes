"""Exercise the unchanged editor in temporary, independent desktop profiles."""
from media import *
from PIL import Image, ImageChops
import xml.etree.ElementTree as ET

NOTE='Тестовая заметка AirNotes — проверка переноса №42'
def state(p):
    return p.evaluate("""()=>[document.body.innerText.trim().slice(-780),[...document.querySelectorAll('button,input,select')].filter(x=>x.offsetWidth&&(x.id||x.dataset?.tool)).map(x=>(x.id||x.dataset.tool)+(x.disabled?'!':'')),document.activeElement?.id]""")
def save(p,out,fn,timeout=30000):
    with p.expect_download(timeout=timeout) as gate:fn()
    d=gate.value
    assert not d.failure(),d.failure()
    d.save_as(out)
    assert out.stat().st_size
    print('download',out.name,out.stat().st_size,flush=True)
    return out
def ready(p):
    p.wait_for_function('typeof libraryReady!=="undefined" && libraryReady && !booting && !backupBusy')
    p.evaluate('async()=>{await document.fonts.ready;await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))}')
def close_modal(p):
    if p.locator('#modalX').is_visible():p.click('#modalX')
    else:p.keyboard.press('Escape')
    p.wait_for_selector('#modal[open]',state='hidden')
def new_board(p,title,kind):
    p.click('#newBoard')
    p.fill('#boardName',title)
    p.locator(f'[name=template][value={kind}]').check(force=True)
    p.click('#modalForm button[type=submit]')
    p.wait_for_function('title=>board&&notebook?.name===title',arg=title)
    p.wait_for_selector('#surface:visible')
    assert p.evaluate('()=>waitForWrites()')
    print('board',kind,p.evaluate('()=>board.items.map(item=>item.type)'),flush=True)
def capture(p,folder,name,delay=200):
    p.mouse.move(1,1)
    p.wait_for_timeout(delay)
    p.evaluate('document.fonts.ready')
    shot(p,folder/(name+'.png'))
def visit_ui(p,report,folder):
    capture(p,folder,'home')
    p.click('#settingsTop')
    p.wait_for_selector('#appearanceTheme')
    capture(p,folder,'settings')
    p.select_option('#appearanceTheme','light')
    p.wait_for_function('preferences.theme==="light"')
    close_modal(p)
    capture(p,folder,'light')
    p.click('#settingsTop')
    p.select_option('#appearanceTheme','dark')
    close_modal(p)
    p.click('#help')
    p.wait_for_selector('#launcher')
    capture(p,folder,'help')
    if p.url==WEB:
        path=save(p,folder/'AirNotes.html',lambda:p.click('#launcher'))
        report['original']=hashlib.sha256(path.read_bytes()).hexdigest()
        assert path.read_bytes()==(ROOT/'original/AirNotes.html').read_bytes()
    close_modal(p)
    p.click('#plugins')
    p.wait_for_selector('#modal[open]')
    capture(p,folder,'plugins')
    close_modal(p)
    for section in ('converter','compressor'):
        p.click('.top [data-tool='+section+']')
        p.wait_for_selector('#'+section+':visible')
        capture(p,folder,section)
    p.click('.top [data-video]')
    p.wait_for_selector('#projects:visible')
    capture(p,folder,'projects')
    p.click('.top [data-boards]')
    p.wait_for_selector('#newBoard')
    for w,h in [(1140,720),(820,840),(390,844)]:
        p.set_viewport_size({'width':w,'height':h})
        capture(p,folder,'home'+str(w))
    p.set_viewport_size({'width':1440,'height':900})
    p.click('#newBoard')
    capture(p,folder,'templates')
    close_modal(p)
    report['theme']=p.evaluate('preferences.theme')
def boards(p,report,folder):
    new_board(p,'Видео','video')
    p.wait_for_function('board.items.some(v=>v.type==="video")')
    capture(p,folder,'video',650)
    report['demo']=p.evaluate("""async()=>{const v=board.items.find(n=>n.type==='video');const file=await blobFor(v.asset,false);
      return [file.size,hex(await hashBlock(await file.arrayBuffer()))]}""")
    assert report['demo'][0]==637135
    p.click('#homeCrumb')
    new_board(p,'Мои идеи','ideas')
    capture(p,folder,'ideas')
    ed=p.locator('#world .body-text').first
    ed.dblclick()
    ed.fill(NOTE)
    ed.blur()
    p.wait_for_function('s=>board.items.some(n=>n.html?.includes(s))',arg=NOTE)
    assert p.evaluate('()=>waitForWrites()')
    p.click('#undo')
    p.wait_for_function('s=>!board.items.some(n=>n.html?.includes(s))',arg=NOTE)
    p.click('#redo')
    p.wait_for_function('s=>board.items.some(n=>n.html?.includes(s))',arg=NOTE)
    actual=p.evaluate('()=>view.z')
    p.click('#plus')
    p.wait_for_function('z=>view.z>z',arg=actual)
    p.click('#fit')
    p.wait_for_timeout(450)
    for fmt in ['svg','png']:
        file=save(p,folder/('ideas.'+fmt) if fmt=='svg' else folder/'export.png',lambda:p.evaluate('fmt=>exportArtwork(null,fmt)',fmt))
        if fmt=='svg':
            ET.parse(file)
            assert NOTE.split(' ')[0] in file.read_text()
        else:
            with Image.open(file) as im:
                report['export']=im.size
                assert im.width>512 and im.height>=360 and im.getextrema()[0][1]-im.getextrema()[0][0]>50
    p.click('#homeCrumb')
    new_board(p,'Список дел','tasks')
    capture(p,folder,'tasks',270)
    p.locator('#world .check-row input[type=checkbox]').first.click()
    p.wait_for_function('board.items.some(n=>n.checks?.some(t=>t.done))')
    p.click('#homeCrumb')
    new_board(p,'Пустая','blank')
    capture(p,folder,'blank')
    p.click('#homeCrumb')
    assert p.evaluate('()=>waitForWrites()')
    p.reload(wait_until='domcontentloaded')
    ready(p)
    p.wait_for_function('notebooks.length===4')
    assert p.evaluate('s=>boards.some(b=>b.items.some(n=>n.html?.includes(s)))',NOTE)
    assert p.evaluate('boards.some(b=>b.items.some(n=>n.checks?.some(t=>t.done)))')
    report['persisted']=p.evaluate('notebooks.map(n=>n.name)')
    p.click('#settingsTop')
    # Use the product's built-in browser download path on a machine without a native picker.
    p.evaluate('delete window.showSaveFilePicker')
    archive=save(p,folder/'boards.airnotes',lambda:p.click('#exportAll'))
    ready(p)
    close_modal(p)
    report['archiveBytes']=archive.stat().st_size
def wrap(browser,url,folder,run):
    folder.mkdir(parents=True,exist_ok=True)
    report={}
    p=page_for(browser,url,report)
    p.set_default_timeout(8500)
    try:
        run(p,report,folder)
        assert not report['errors'],report['errors']
        assert not [m for m in report['messages'] if m.startswith('error ')],report['messages']
        report['complete']=True
        return report
    except Exception as e:
        print(state(p),report['errors'],report['messages'][-5:],flush=True)
        shot(p,folder/'failure.png')
        raise
    finally:
        (folder/'state.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
        p.context.close()
def compare(a,b):
    diffs={}
    for name in sorted(f.name for f in a.glob('*.png')):
        with Image.open(a/name) as left,Image.open(b/name) as right:
            assert left.size==right.size
            diff=ImageChops.difference(left.convert('RGB'),right.convert('RGB'))
            box=diff.getbbox()
            diffs[name]=box
    print('screen bounds of differences',diffs,flush=True)
    return diffs
def inspect_import(source):
    def restore(p,report,folder):
        p.set_input_files('#restoreFile',source/'boards.airnotes')
        p.wait_for_function('notebooks.length===4&&!backupBusy')
        p.reload(wait_until='domcontentloaded')
        ready(p)
        p.wait_for_function('notebooks.length===4')
        assert p.evaluate('s=>boards.some(b=>b.items.some(n=>n.html?.includes(s)))',NOTE)
        assert p.evaluate('boards.some(b=>b.items.some(n=>n.checks?.some(t=>t.done)))')
        report['demo']=p.evaluate("""async()=>{const v=boards.flatMap(b=>b.items).find(n=>n.type==='video');const file=await blobFor(v.asset,false);
          return [file.size,hex(await hashBlock(await file.arrayBuffer()))]}""")
        assert report['demo']==json.loads((source/'state.json').read_text())['demo']
        print('restore',source.name,report['demo'],flush=True)
        capture(p,folder,'imported')
    return restore
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1])
    def run(p,r,d):
        visit_ui(p,r,d)
        boards(p,r,d)
    with sync_playwright() as pw,launch(pw) as b:
        for label,url in [('desktop',WEB),('original',ORIGINAL)]:
            if len(sys.argv)==2 or label==sys.argv[2]:wrap(b,url,out/label,run)
        if len(sys.argv)==2:
            diffs=compare(out/'original',out/'desktop')
            (out/'differences.json').write_text(json.dumps(diffs,indent=2))
            wrap(b,WEB,out/'from-html',inspect_import(out/'original'))
            wrap(b,ORIGINAL,out/'from-desktop',inspect_import(out/'desktop'))

