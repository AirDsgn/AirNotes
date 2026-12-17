"""Short silent GIFs from a converter and a timeline with a soundtrack."""
from bridgeqa import ROOT,editor
from PIL import Image,ImageSequence
import argparse,subprocess
from io import BytesIO

def check(native=False):
    out=ROOT/'build'/'gif'/('desktop' if native else 'web')
    out.mkdir(exist_ok=True,parents=True)
    file=out/'Вечер.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=480x270:rate=30',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','1','-c:v','libx264','-preset','veryfast',
        '-crf','20','-g','30','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-y',file],check=True)
    with editor(native) as p:
        p.set_default_timeout(12000)
        p.on('console',lambda msg:print(msg.text[:240]) if msg.type in ('warning','error') else None)
        answers=[]
        p.on('response',lambda r:answers.append([r.status,r.headers.get('x-air-encoder')]) if '/__desktop/encode' in r.url else None)
        def save(key,trigger,filename):
            with p.expect_download(timeout=25000) as item:p.click(trigger)
            d=item.value
            print(d.suggested_filename,flush=True)
            assert d.suggested_filename==filename
            data=d.path().read_bytes();d.save_as(out/(key+'.gif'))
            im=Image.open(BytesIO(data))
            print(im.size,im.n_frames,im.info.get('loop'),answers)
            assert im.format=='GIF' and im.n_frames==15 and im.info.get('loop')==0
            assert len({frame.convert('RGB').tobytes() for frame in ImageSequence.Iterator(im)})>=14
            assert abs(sum(f.info['duration'] for f in ImageSequence.Iterator(im))-1000)<=20
        try:
            p.click('.top [data-tool=converter]')
            p.set_input_files('#converterInput',file)
            p.locator('#converter .tool-format').filter(has_text='GIF').click()
            p.fill('#converter [data-file-stem]','Монтаж. № 7')
            p.locator('#converter video').evaluate('v=>v.readyState>=2||new Promise(resolve=>v.onloadeddata=resolve)')
            p.locator('#converter h1').click()
            p.screenshot(path=out/'converter.png')
            save('converter','#converterExport','Монтаж. № 7.gif')
            p.click('.top [data-video]')
            p.click('#newProject');p.fill('#projectName','Весна')
            p.click('#projectForm button[type=submit]')
            p.set_input_files('#seqFile',file)
            p.wait_for_selector('#openExport:enabled',timeout=30000)
            p.click('#openExport')
            p.select_option('#cutMode','high')
            p.select_option('#cutFormat','gif')
            p.screenshot(path=out/'timeline.png')
            p.click('#cutRender')
            p.wait_for_selector('#cutDownload:visible:enabled',timeout=30000)
            p.screenshot(path=out/'result.png')
            save('timeline','#cutDownload','Весна.gif')
            assert len([r for r in answers if r==[200,'FFmpeg paletteuse']])==(2 if native else 0)
        except Exception:
            p.screenshot(path=out/'problem.png')
            print(p.locator('body').inner_text()[-870:])
            raise

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--desktop',action='store_true')
    check(args.parse_args().desktop)

