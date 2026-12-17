"""Use the visible editor to rename, export and reopen a real IndexedDB board."""
from bridgeqa import ROOT,editor
from io import BytesIO
from PIL import Image,ImageSequence
from zipfile import ZipFile
from xml.etree import ElementTree
import argparse

def check(native=False):
    out=ROOT/'build'/'rename'/('desktop' if native else 'web')
    out.mkdir(exist_ok=True,parents=True)
    with editor(native) as p:
        p.set_default_timeout(10000)
        p.on('console',lambda msg:print('console',msg.text[:150]) if msg.type in ('warning','error') else None)
        answers=[]
        p.on('response',lambda r:answers.append(r.status) if '/__desktop/encode' in r.url else None)
        p.click('#newBoard');p.fill('#boardName','План')
        p.locator('[name=template][value=tasks]').check(force=True)
        p.click('#modalForm button[type=submit]')
        p.wait_for_function('board&&board.items.length===5')
        p.locator('#surface').wait_for()
        p.evaluate('()=>document.fonts.ready')
        ids=p.evaluate("board.items.filter(n=>n.type==='frame').map(n=>n.id)")
        first=p.locator('.node[data-id="'+ids[0]+'"]')
        title=first.locator('.card-title')
        layer=p.locator('[data-layer-id="'+ids[0]+'"] .name')
        edit=p.locator('input.air-name-edit')
        old=title.inner_text()
        title.dblclick();edit.wait_for()
        assert edit.evaluate('e=>e.selectionStart===0&&e.selectionEnd===e.value.length')
        for k in ['Backspace','Space','Delete']:p.keyboard.press(k)
        assert p.evaluate("board.items.length===5&&document.activeElement.matches('.air-name-edit')")
        edit.fill('Отмена')
        assert layer.inner_text()=='Отмена'
        p.keyboard.press('Escape')
        assert layer.inner_text()==title.inner_text()==old
        title.dblclick()
        edit.fill('В печать')
        p.keyboard.press('Enter')
        assert layer.inner_text()==title.inner_text()=='В печать'
        p.keyboard.press('Control+z')
        assert layer.inner_text()==title.inner_text()==old
        p.keyboard.press('Control+y')
        assert layer.inner_text()==title.inner_text()=='В печать'
        layer.dblclick()
        edit.fill('Альбом')
        assert title.inner_text()=='Альбом'
        p.screenshot(path=out/'rename.png')
        edit.blur()
        assert layer.inner_text()==title.inner_text()=='Альбом'
        p.keyboard.press('F2')
        name='Лес. Вечер: 01'
        edit.fill(name);p.keyboard.press('Enter')
        assert layer.inner_text()==title.inner_text()==name
        p.locator('[data-layer-id="'+ids[1]+'"] .name').dblclick()
        edit.fill(name);edit.blur()
        first.locator('[data-act=menu]').click()
        p.get_by_role('menuitem',name='Экспорт фрейма').click()
        def download(fmt,scope,filename):
            if scope:p.select_option('#artScope',scope)
            try:
                with p.expect_download(timeout=16000) as item:
                    p.click('#exportChoices [data-format="'+fmt+'"]')
            except Exception:
                print(p.locator('.art-status').inner_text())
                raise
            d=item.value
            assert not d.failure()
            print(scope,fmt,d.suggested_filename,flush=True)
            data=d.path().read_bytes();d.save_as(out/filename)
            return d.suggested_filename,data
        for fmt in ['gif','svg','png']:
            file,b=download(fmt,None,'single.'+fmt)
            assert file=='Лес. Вечер_ 01.'+fmt
            if fmt=='svg':assert ElementTree.fromstring(b).tag.endswith('svg')
            else:
                im=Image.open(BytesIO(b))
                assert im.format==fmt.upper() and im.n_frames==1
                assert im.convert('RGBA').getpixel((0,0))[3]==0
                assert im.convert('RGBA').getbbox()
                if fmt=='gif':assert b[:6]==b'GIF89a' and b[-1:]==b';'
        p.keyboard.press('Escape')
        p.evaluate('ids=>markSelected(ids)',ids)
        first.locator('[data-act=menu]').click()
        p.get_by_role('menuitem',name='Экспорт фрейма').click()
        for fmt in ['gif','svg','png']:
            file,b=download(fmt,'batch',fmt+'.zip')
            with ZipFile(BytesIO(b)) as archive:
                assert archive.testzip() is None
                assert archive.namelist()==[n+'.'+fmt for n in ('Лес. Вечер_ 01','Лес. Вечер_ 01 (2)','Готово')],archive.namelist()
        p.select_option('#artScope','animation')
        p.screenshot(path=out/'animation.png')
        file,b=download('gif',None,'animation.gif')
        im=Image.open(BytesIO(b))
        assert im.n_frames==3 and im.info.get('loop')==0
        assert len({frame.convert('RGB').tobytes() for frame in ImageSequence.Iterator(im)})==3
        assert file=='Лес. Вечер_ 01.gif'
        assert (len(answers)==5 and all(v==200 for v in answers)) if native else not answers,answers
        p.keyboard.press('Escape')
        assert p.evaluate('()=>waitForWrites()')
        p.reload()
        p.wait_for_function('!booting&&libraryReady&&notebooks.length===1')
        p.evaluate('()=>openNotebook(notebooks[0])')
        assert title.inner_text()==layer.inner_text()==name
        assert p.evaluate("['_',...['CON','../:*?','', 'LPT².xyz'].map(s=>exportStem(s))]")==['_','_CON','____','AirNotes','_LPT².xyz']
        print('AirNotes',native,'UI, undo, reload and downloads OK')

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--desktop',action='store_true')
    check(args.parse_args().desktop)

