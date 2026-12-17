"""Through the visible UI: add a clip, grade it, render, download and migrate."""
from ui import *

def project_data(p):
    return p.evaluate("""async()=>{
      const tx=db.transaction('meta'),store=tx.objectStore('meta');
      const [p]=await req(store.getAll(IDBKeyRange.bound(projectPrefix,projectPrefix+'\\uffff')));
      const {info,saved}=await getProjectRecord(store,p.id);
      const draft=saved.draft,source=draft.sources[0];
      const media=await req(store.get(projectMediaKey(p.id,source.id)));
      const h=hex(await hashBlock(await media.arrayBuffer()));
      return {name:info.name,revision:saved.revision,version:draft.version,count:draft.sources.length,media:[media.size,h],
        edits:draft.clips?.map(c=>[c.kind,c.fx]), keys:Object.keys(draft),graded:JSON.stringify(draft).includes('"ev":0.4')};
    }""")
def project(p,r,d):
    p.click('.top [data-video]')
    p.click('#newProject')
    p.fill('#projectName','Монтаж · тест')
    p.click('#projectForm button[type=submit]')
    p.wait_for_selector('#modal[open]')
    capture(p,d,'studio')
    file=d.parent/'in/check.mp4'
    p.set_input_files('#seqFile',file)
    p.wait_for_selector('#openExport:enabled',timeout=30000)
    p.wait_for_selector('#modal .seq-clip',state='visible')
    p.wait_for_function("()=>document.querySelector('#seqSaved').textContent.includes('сохран')")
    capture(p,d,'timeline',750)
    p.click('[data-fx-pane="grade"] > summary')
    slider=p.locator('[data-fx="ev"]')
    slider.scroll_into_view_if_needed()
    slider.focus()
    for _ in range(8):slider.press('ArrowRight')
    assert float(slider.input_value())==.4,slider.input_value()
    capture(p,d,'grade',400)
    p.click('[data-effect-apply="grade"]')
    p.wait_for_selector('#openExport:enabled',timeout=45000)
    p.click('#openExport')
    p.select_option('#cutMode','balanced')
    p.wait_for_selector('#cutRender:enabled')
    capture(p,d,'export')
    t=time.perf_counter()
    p.click('#cutRender')
    p.wait_for_selector('#cutDownload:visible',timeout=75000)
    r['took']=round(time.perf_counter()-t,3)
    capture(p,d,'result',400)
    out=save(p,d/'edit.mp4',lambda:p.click('#cutDownload'))
    r['edit']=track_info(out)
    print('edit',r['took'],r['edit'],flush=True)
    assert len(r['edit']['streams'])==2
    assert abs(float(r['edit']['format']['duration'])-4)<.08
    p.click('#backToEdit')
    close_modal(p)
    p.wait_for_selector('.project-more')
    r['project']=project_data(p)
    print('project',r['project'],flush=True)
    assert r['project']['graded']
    assert r['project']['media'][1]==hashlib.sha256(file.read_bytes()).hexdigest()
    p.click('.project-more')
    save(p,d/'test.airvideo',lambda:p.locator('#popover').get_by_text('Скачать проект с медиа').click(),timeout=120000)
def restore_project(source):
    def restore(p,r,d):
        p.click('.top [data-video]')
        p.set_input_files('#videoArchive',source/'test.airvideo')
        p.wait_for_selector('.project-more',timeout=45000)
        p.reload(wait_until='domcontentloaded');ready(p)
        p.click('.top [data-video]')
        p.wait_for_selector('.project-more')
        r['project']=project_data(p)
        print('after import',r['project'],flush=True)
        initial=json.loads((source/'state.json').read_text())['project']
        for attr in ['version','media','graded','count']:
            assert r['project'][attr]==initial[attr],(r['project'],initial)
        p.locator('.project-row button:not(.project-more)').first.click()
        p.wait_for_selector('#openExport:enabled',timeout=30000)
        capture(p,d,'restored',550)
    return restore
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1])
    fixture(out/'in')
    with sync_playwright() as pw, launch(pw) as browser:
        for label,url in [('desktop',WEB),('original',ORIGINAL)]:
            if len(sys.argv)==2 or label==sys.argv[2]:wrap(browser,url,out/label,project)
        if len(sys.argv)==2:
            diff=compare(out/'original',out/'desktop')
            (out/'difference.json').write_text(json.dumps(diff,indent=2))
            a,b=[json.loads((out/k/'state.json').read_text())['edit'] for k in ('desktop','original')]
            assert (a['v'],a['a'])==(b['v'],b['a'])
            wrap(browser,WEB,out/'from-html',restore_project(out/'original'))
            wrap(browser,ORIGINAL,out/'from-desktop',restore_project(out/'desktop'))
