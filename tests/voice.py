"""Real MediaRecorder and playback on a Chromium test audio source.
No physical microphone, user media or network services are used.
"""
from ui import *

def recording(p,r,d):
    p.context.grant_permissions(['microphone'],origin=p.url.rstrip('/').split('/AirNotes.html')[0])
    new_board(p,'Аудио в AirNotes','blank')
    p.keyboard.press('m')
    p.wait_for_selector('.recbox[data-mode=active]')
    p.wait_for_timeout(1150)
    p.locator('.recbox [data-act=pause]').click()
    p.wait_for_selector('.recbox[data-mode=paused]')
    capture(p,d,'pause')
    p.locator('.recbox [data-act=pause]').click()
    p.wait_for_selector('.recbox[data-mode=active]')
    p.wait_for_timeout(1050)
    p.locator('.recbox [data-act=stop]').click()
    p.wait_for_function('!recordings.size&&board.items.some(n=>n.type==="audio"&&n.asset)',timeout=20000)
    assert p.evaluate('()=>waitForWrites()')
    capture(p,d,'recording',400)
    r['audio']=p.evaluate("""async()=>{
        const n=board.items.find(n=>n.type==='audio');
        const v=await blobFor(n.asset,false);
        const bytes=await v.arrayBuffer();
        const hash=hex(await hashBlock(bytes)),c=new AudioContext();
        try{
           const audio=await c.decodeAudioData(bytes);
           const samples=audio.getChannelData(0);
           const level=Math.sqrt(samples.reduce((a,b)=>a+b*b,0)/samples.length);
           return {duration:audio.duration,seconds:n.duration,hash,type:v.type,size:v.size,level};
        }finally{await c.close();}
    }""")
    print(r['audio'],flush=True)
    assert r['audio']['size']>2000 and r['audio']['level']>1e-4
    assert r['audio']['seconds']>1.7 and abs(r['audio']['duration']-r['audio']['seconds'])<.6
    p.click('#homeCrumb')
    p.reload(wait_until='domcontentloaded')
    ready(p)
    r['persisted']=p.evaluate("""async()=>{
      const n=boards.flatMap(b=>b.items).find(n=>n.type==='audio');
      return hex(await hashBlock(await (await blobFor(n.asset,false)).arrayBuffer()));
    }""")
    assert r['persisted']==r['audio']['hash']
    assert not [url for url in r['network'] if not url.startswith(('http://localhost:38421/','http://127.0.0.1:38420/'))]

if __name__=='__main__':
    out=pathlib.Path(sys.argv[1])
    test_audio=['--use-fake-device-for-media-stream']
    with sync_playwright() as pw,pw.chromium.launch(executable_path=CHROME,args=ARGS+test_audio,headless=True) as b:
        for label,url in [('desktop',WEB),('original',ORIGINAL)]:
            wrap(b,url,out/label,recording)
