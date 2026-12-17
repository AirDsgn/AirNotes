"""Linux-only. Read proportional memory for an isolated Chromium and the launcher.
Pass the PID of the exact Linux host for a full estimate (optional).
PSS accounts for shared pages. No browser profile outside the test is opened.
"""
from benchmark import *

def pss(pid):
    try:
        status=pathlib.Path(f'/proc/{pid}/smaps_rollup').read_text()
    except FileNotFoundError:
        return {}
    return {k:round(int(b)/1024,3) for k,b in re.findall(r'^(Pss|Pss_Anon|Pss_File|Pss_Shmem|Private_Dirty|Private_Clean):\s+(\d+)',status,re.M)}

def collect(session,host):
    entries=session.send('SystemInfo.getProcessInfo')['processInfo']
    procs={e['id']:e['type'] for e in entries}
    info=[{'kind':kind,**pss(pid)} for pid,kind in procs.items()]
    if host:info.append({'kind':'AirNotes',**pss(host)})
    def metric(key,omit=''):
        return round(sum(p.get(key,0) for p in info if p['kind']!=omit),3)
    return {'entries':info,'browser':metric('Pss','AirNotes'),'host':pss(host) if host else {},
      'total':metric('Pss'),'anon':metric('Pss_Anon'),'file':metric('Pss_File'),'shmem':metric('Pss_Shmem')}

def main(out,repeats,launcher):
    out.mkdir(exist_ok=True,parents=True)
    if launcher:
        exe=pathlib.Path(f'/proc/{launcher}/exe').resolve()
        assert exe.name in ('AirNotes','airnotes'),exe.name
    runs=[]
    with sync_playwright() as pw:
        for i in range(repeats):
            for group,url in [('original',ORIGINAL),('desktop',WEB)][::(1 if i%2==0 else -1)]:
                with launch(pw) as b:
                    report={}
                    page=page_for(b,url,report)
                    assert not report['errors']
                    cdp=b.new_browser_cdp_session()
                    page.wait_for_timeout(1200)
                    page.context.new_cdp_session(page).send('HeapProfiler.collectGarbage')
                    sample=collect(cdp,launcher if group=='desktop' else None)
                    sample.update(i=i,group=group)
                    runs.append(sample)
                    print(i,group,'PSS incl. host',sample['total'],'anonymous',sample['anon'],flush=True)
        (out/'memory.json').write_text(json.dumps(runs,indent=2))
        for k in ['total','anon','browser','file','shmem']:
            print(k,{g:round(median(x[k] for x in runs if x['group']==g),2) for g in ['original','desktop']})
if __name__=='__main__':
    main(pathlib.Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else None)
