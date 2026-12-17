"""One 5 s synthetic 1080p file. Run after building Web and Desktop on Linux or Windows."""
from bridgeqa import editor,ROOT
from fullhd import generate
from media import import_work, export
import json

def main():
    out=ROOT/'build/benchmark'
    sample=generate(out,1920,1080,5)
    results={}
    operations={
      'effects':"const type='mp4',{blob:result,engine:method}=await renderEffectSource(src,recipe,null,s,noop);",
      'export':"const type='mp4',{result,method}=await toolRun(file,info,toolCompressionPlan(info,36),s,noop);"
    }
    for native in [False,True]:
        key='Desktop' if native else 'Web'
        with editor(native) as p:
            p.on('console',lambda msg:print(msg.text[:170]) if msg.type=='error' or 'Резервн' in msg.text else None)
            assert import_work(p,sample)==[1920,1080,5,'avc',1]
            results[key]={}
            for op,code in operations.items():
                entry=export(p,code,out/(key+'-'+op+'.mp4'))
                v=next(s for s in entry['streams'] if 'width' in s)
                assert [v['width'],v['height'],int(v['nb_frames'])]==[1920,1080,150] and abs(float(entry['format']['duration'])-5)<.08
                assert (op=='export')==('a' in entry)
                assert not native or op=='effects' or entry['result']['method'].startswith('FFmpeg · '),entry['result']
                results[key][op]={'ms':entry['ms'],'fps':round(150000/entry['ms'],2),'method':entry['result']['method']}
    (out/'short.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    print(results,flush=True)
if __name__=='__main__':main()
