"""Build the read-only resource set. Build the portable HTML first and stage
platform optimizations. Fail loudly on incompatible source changes."""
from pathlib import Path
import base64, gzip, hashlib, json, re, shutil, subprocess, tempfile

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'original/AirNotes.html'
CODEC_SHA256='63d2751f11cfb283b8bb2a17c1e470adfe7b53373a0ef4fbcb18bc7e63b7f4e2'
DEFAULT=ROOT/'build/runtime'
def sha(data):
    return hashlib.sha256(data).hexdigest()
def packed(data):
    # Fix the timestamp and OS byte for deterministic headers across Python builds.
    z=gzip.compress(data,compresslevel=9,mtime=0)
    return z[:9]+b'\xff'+z[10:]
def between(src,start,end):
    i=src.index(start)
    return src[i:src.index(end,i+len(start))]
def one(src,needle,replacement,n=1):
    if src.count(needle)!=n:
        raise ValueError(f'Unexpected anchor count for {needle[:68]!r} ({src.count(needle)} instead of {n})')
    return src.replace(needle,replacement)
def patch(src,start,end,replacement):
    return one(src,between(src,start,end),replacement)
def fragment(name,urls):
    data=(ROOT/'tools/browser'/(name+'.js')).read_text(encoding='utf-8')
    for token,url in urls.items():
        data=data.replace('@'+token+'@',url)
    if re.search(r'@[A-Z]+@',data):raise ValueError('Unbound asset in '+name)
    return data
def offline_source():
    template=(ROOT/'original/editor.html').read_bytes()
    marker=b'{{AIRNOTES_INLINE_FFMPEG_GZIP_BASE64}}'
    if template.count(marker)!=1: raise ValueError('Missing FFmpeg payload marker')
    codec=(ROOT/'original/ffmpeg.wasm.gz').read_bytes()
    if sha(codec)!=CODEC_SHA256: raise ValueError('Unexpected FFmpeg SHA-256')
    # One UI for Web, Desktop and HTML. The airGIF worker uses the same WASM module.
    def read(paths):
        return b'\n'.join((ROOT/path).read_bytes().replace(b'\r\n',b'\n') for path in paths)
    styles=read(['styles/about.css','styles/rename.css','styles/export.css'])
    modules=read(['src/ui/about.js','src/ui/inline.js','src/ui/rename.js',
                  'src/export/archive.js','src/export/gif.js','src/export/artwork.js'])
    main=read(['src/app.js'])
    code=b'{{AIRNOTES_EDITOR_SCRIPT}}'
    if template.count(code)!=1 or main.count(b'\ninit();\n')!=1:
        raise ValueError('AirNotes UI anchors changed')
    main=main.replace(b'\ninit();\n',b'\n'+modules+b'\ninit();\n')
    if re.search(rb'</script\b',main,re.I):raise ValueError('Unexpected closing tag')
    raw=template.replace(code,main).replace(marker,base64.b64encode(codec))
    raw=raw.replace(b'</style>',b'\n'+styles+b'\n</style>',1)
    if not SOURCE.exists() or SOURCE.read_bytes()!=raw:
        tmp=SOURCE.with_suffix('.tmp')
        tmp.write_bytes(raw)
        tmp.replace(SOURCE)
    return raw

def generate(dest=DEFAULT,check_js=False,desktop=False):
    raw=offline_source()
    dest=Path(dest)
    web=dest/'web'
    web.mkdir(exist_ok=True,parents=True)
    entries={};urls={}
    def asset(key,ext,data,mime,*,encoded=None,compress=True,public=True,index=False):
        if isinstance(data,str):data=data.encode()
        digest=sha(data)
        if check_js and ext=='js':
            subprocess.run(['node','--check','-'],input=data,check=True)
        if encoded is not None:
            if gzip.decompress(encoded)!=data:raise ValueError('Corrupt embedded gzip')
            disk=encoded
        else:disk=packed(data) if compress else data
        ident=key.lower()
        route='/' if index else f'/assets/{ident}-{digest[:20]}.{ext}' if public else '#'+ident
        filename=ident+'.'+ext+('.gz' if compress else '')
        entries[route]={'file':filename,'mime':mime,'size':len(data),'raw':digest,
                        'stored':sha(disk),'bytes':len(disk),'gzip':compress}
        (web/filename).write_bytes(disk)
        urls[key]=route
        return route
    # Keep one copy of the 10 MiB deflate stream. It serves both the WASM
    # decoder and the original offline file reconstructed during a download.
    hdr,code=raw.split(b' data-local-codec>')
    hdr+=b' data-local-codec>'
    data,trail=code.split(b'</script>')
    trail=b'</script>'+trail
    codec=base64.b64decode(data,validate=True)
    wasm=gzip.decompress(codec)
    if wasm[:8]!=b'\x00asm\x01\x00\x00\x00' or len(wasm)!=32232419:raise ValueError('Unexpected FFmpeg module')
    if hdr+base64.b64encode(codec)+trail!=raw:raise ValueError('Original copy would not be exact')
    asset('HEAD','bin',hdr,'application/octet-stream',public=False)
    asset('TAIL','bin',trail,'application/octet-stream',public=False,compress=False)
    asset('WASM','wasm',wasm,'application/wasm',encoded=codec)
    # The source always uses the same shell. Remove only the last payload.
    html=hdr[:-len(b'<script type="application/octet-stream" data-local-codec>')].decode()+trail[len(b'</script>'):].decode()
    if not html.rstrip().endswith('</script></body></html>'):raise ValueError('Unexpected end of document')
    scripts=list(re.finditer(r'<script([^>]*)>(.*?)</script>',html,flags=re.S))
    if len(scripts)!=10:raise ValueError('Unexpected script list')
    part=[m[2] for m in scripts]
    _,start,core,font,_,_,_,media,lib,app=part
    mime='text/javascript; charset=utf-8'
    mediaPack=json.loads(media)
    asset('MEDIA','js','function airCreateMedia(){'+lib+'\nreturn AirMedia;\n}\nvar AirMedia=airCreateMedia();',mime)
    asset('FONT','ttf',base64.b64decode(font,validate=True),'font/ttf')
    asset('MOVIE','mp4',base64.b64decode(mediaPack['movie'],validate=True),'video/mp4',compress=False)
    asset('POSTER','jpg',base64.b64decode(mediaPack['poster'],validate=True),'image/jpeg',compress=False)
    # Dynamic workers used by the editor used to duplicate the complete
    # demuxer in each Worker Blob. Keep one copy, constructed on first use.
    app=one(app,"document.getElementById('airMediaRuntime').textContent",'airMediaCode()',6)
    app=one(app,"$('#airMediaRuntime').textContent",'airMediaCode()',2)
    app=patch(app,'// A link to file://','function help() {',fragment('assets',urls))
    app=one(app,"const bytes=unpackBytes(document.getElementById('captionTypeface').textContent.trim());",
            "const bytes=await (await airCaptionFont()).arrayBuffer();")
    app=one(app,"font:document.getElementById('captionTypeface').textContent.trim()","font:await airCaptionFont()")
    app=one(app,'const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(font):Uint8Array.from(atob(font),v=>v.charCodeAt(0));',
            'const bytes=await font.arrayBuffer();')
    app=one(app,'Uint8Array.from(atob(subtitles.font),c=>c.charCodeAt(0))','new Uint8Array(await subtitles.font.arrayBuffer())')
    app=patch(app,'function seedAsset(name, mime) {','function snapshotSelection(', '')
    app=one(app,'const page = makeTemplate(result.template),',"""let demo;
  if(result.template==='video'){
    try{demo=await airDemo();}catch(e){notify(e.message);return;}
  }
  const page = makeTemplate(result.template,demo),""")
    app=one(app,'function makeTemplate(kind) {','function makeTemplate(kind,demoAssets) {')
    app=one(app,"for (const [id, key, mime] of [['demo-movie', 'movie', 'video/mp4'], ['demo-poster', 'poster', 'image/jpeg']]) pendingAssets.set(id, seedAsset(key, mime));",
                "for(const key of ['movie','poster'])pendingAssets.set('demo-'+key,demoAssets[key]);")
    # Reuse the original WebAssembly binary, Emscripten glue, paged storage
    # and FFmpeg options. Only the worker transport/initialization changes.
    # Blob construction snapshots typed arrays. For a partial last page,
    # avoid the additional copy of up to 4 MiB. Blob.slice stays zero-copy.
    app=one(app,"out.push(length>=this.unit?page:page.slice(0,length));",
        "out.push(length>=this.unit?page:page instanceof Uint8Array?page.subarray(0,length):page.slice(0,length));")
    pages=between(app,'class MediaPages{','// Adapter for the bundled Mediabunny')
    edit=between(app,'async function editCodecWorker(event) {','// A single queue per tab')
    edit=one(edit,'file,extraFiles,bytes,args,filename,subtitles','file,extraFiles,args,filename,subtitles')
    edit=patch(edit,'      let compiled=event.data.module;','      self.codec=await createFFmpegCore',
               "      const compiled=event.data.module||await airCompile('"+urls['WASM']+"');\n")
    edit=one(edit,'    fs.mount(fs.filesystems.WORKERFS,','    const readRoot=fs.mount(fs.filesystems.WORKERFS,')
    edit=one(edit,'    mounted=true;', '    mounted=true;airBufferReads(readRoot);')
    compile_code=between((ROOT/'tools/browser/codec.js').read_text(encoding='utf-8'),'async function airCompile(','function airModule(')
    asset('WORKER','js','\n'.join((core,pages,compile_code,fragment('read',urls),edit,'self.onmessage=editCodecWorker;')),mime)
    app=patch(app,'let sharedCodecModule=null;','// A single queue per tab','')
    app=patch(app,'function createEditWorker(signal){','async function exportLocalEdit(',fragment('codec',urls))
    app=patch(app,'    if(!sharedCodecModule)await first.exec(','    const workers=[first];',
        '    await airModule();signal.throwIfAborted();\n')
    app=one(app,"window.WebAssembly&&window.Worker&&window.DecompressionStream&&\n    $('#cutCodecJS')?.firstChild&&$('#cutCodecWasm')?.firstChild&&typeof AirMedia!=='undefined'&&AirMedia.Input",
            "window.WebAssembly&&window.Worker&&window.fetch&&typeof AirMedia!=='undefined'&&AirMedia.Input&&airWorkerURL&&airCodecURL")
    app=patch(app,'    for(let i=0;i<groups;i++){\n      signal.throwIfAborted();\n      const offset=Math.floor(Math.max(0,size-step)',
        '    digest=hex(await hashBlock(encodeUtf8.encode(hashes.join(',fragment('motion',urls))
    # Preserve 4 MiB SHA-256 granularity and order for both archive formats.
    app=one(app,'function mediaKeys(pages) {',fragment('hash',urls)+'function mediaKeys(pages) {')
    app=patch(app,'    const hashes = [];\n    for (let i = 0; i < blob.size; i += backupChunk)', '    media.push({',
              '    const hashes=await airMediaHashes(blob,size=>{progress+=size;onProgress(progress,total);});\n')
    app=patch(app,'    const hashes=[];\n    for(let at=0;at<blob.size;at+=backupChunk)', '    records.push({id,size:blob.size',
              '    const hashes=await airMediaHashes(blob,size=>{doneBytes+=size;progress(doneBytes/total);});\n')
    # Use one identical 33^3 float table for the effect, high-resolution
    # preview and FFmpeg cube export. The 17^3 interactive path stays separate.
    grid=between(app,'function gradeGrid(f,size=17){','function gradeCubeBlob(f){')
    app=one(app,grid,patch(grid,'  let index=0;','  return grid;',fragment('color-loop',urls)))
    app=one(app,'const lut=f.lut?Uint8Array.from(atob(f.lut),c=>c.charCodeAt(0)):null;',
        'const lut=f.lut?(Uint8Array.fromBase64?Uint8Array.fromBase64(f.lut):Uint8Array.from(atob(f.lut),c=>c.charCodeAt(0))):null;')
    grade='\n'.join((between(app,'const fxControls = {','function validClipFx('),
        between(app,'function fxValue(f,key)','function importColorGrid('),
        between(app,'function channelBalance(f)','function gradeCubeBlob('),
        'self.onmessage=({data})=>{const grid=gradeGrid(data,33);self.postMessage(grid,[grid.buffer]);};'))
    asset('GRADE','js',grade,mime)
    app=one(app,'function gradeCubeBlob(f){\n  const grid=gradeGrid(f,33),lines=','function gradeCubeBlob(f,grid=gradeGrid(f,33)){\n  const lines=')
    app=one(app,'const grid=graded?gradeGrid(recipe,33):null;','const grid=graded?await savedGrade(recipe,signal):null;')
    app=one(app,'if(graded)extra.push(gradeCubeBlob(recipe));','if(graded)extra.push(gradeCubeBlob(recipe,await savedGrade(recipe,signal)));')
    app=one(app,'  readyGrids.set(key,grid);','  signal.throwIfAborted();\n  airRememberGrade(key,grid);')
    app=one(app,'  if(grid)readyGrids.delete(key);','  if(grid?.length===33**3*3)readyGrids.delete(key);')
    app=patch(app,'async function gradeWorker(f,signal){','function firstProgram(',fragment('grade',urls))
    # Share startup cost with the preceding metadata/analysis phase.
    # Factor existing worker factories out unchanged. No re-encoding policy
    # or scheduler limits are modified, and active jobs are never pooled.
    app=one(app,'async function toolRun(file,info,plan,signal,notify){',
        fragment('workers',urls)+'\nasync function toolRun(file,info,plan,signal,notify){')
    run=between(app,'async function toolWorkerExport(job,signal,progress){','// CPU fallback for large,')
    setup=between(run,'  const script=new Blob(','  const url=URL.createObjectURL(script);')
    updated=one(run,setup,'')
    updated=patch(updated,'  const url=URL.createObjectURL(script);','    return await new Promise(',
        '  const {worker}=airTake(airConversion);\n  let abort;\n  try{\n')
    updated=one(updated,'worker?.terminate();URL.revokeObjectURL(url);','worker.terminate();')
    updated=one(updated,'      worker.onmessage=({data})=>{',
        "      worker.onmessageerror=()=>reject(Error('Ошибка передачи медиаданных.'));\n      worker.onmessage=({data})=>{")
    app=one(app,run,'function airConversion(){\n'+setup+'  return script;\n}\n'+updated)
    stage=between(app,'async function renderInWorker(data,signal,progress,onEngine){','function supportedLayers(plan,layout,opt,crop){')
    setup=between(stage,'  const functions=[dualEligible','  const sourceCode=new Blob(code,')
    updated=patch(stage,'  const functions=[dualEligible','    return await new Promise(',
        "  const {sourceCode,worker}=airTake(airTimeline);\n  let abort,timer,stopping=false;\n  try{\n")
    updated=one(updated,'worker?.terminate();URL.revokeObjectURL(url);','worker.terminate();')
    updated=one(updated,'      worker.onmessage=({data:m})=>{',
        "      worker.onmessageerror=()=>reject(Error('Не удалось передать результат рендера.'));\n      worker.onmessage=({data:m})=>{")
    app=one(app,stage,"function airTimeline(){\n"+setup+"  return new Blob(code,{type:'text/javascript'});\n}\n"+updated)
    app=one(app,'try{return await toolReadMedia(file,signal);}',
        'try{const info=await toolReadMedia(file,signal);if(file instanceof File)airPrepare(airConversion,signal);return info;}')
    app=one(app,"        report('Подготавливаем звук',.01);",
        "        airPrepare(airConversion,signal);\n        report('Подготавливаем звук',.01);")
    app=one(app,'async function renderEffectSource(src,recipe,range,signal,progress){',
        'async function renderEffectSource(src,recipe,range,signal,progress){\n  airPrepare(airTimeline,signal);')
    app=one(app,'            const raw=copyPlan||timelinePlan();',
        '            if(!candidate&&window.VideoEncoder&&window.OffscreenCanvas)airPrepare(airTimeline,signal);\n            const raw=copyPlan||timelinePlan();')
    app=one(app,'    booting=false;', '    booting=false;\n    '+fragment('port',urls))
    if desktop:
        native=(ROOT/'desktop/accelerate.js').read_text(encoding='utf-8')
        picture='async function gpuPicture(data,signal,progress,onEngine){'
        app=one(app,picture,native+'\n'+picture+'''
  const nativeResult=await nativeClip(data,signal,progress,onEngine);
  if(nativeResult)return nativeResult;''')
        conversion='  const hasWebCodecs=!!(window.VideoEncoder&&window.VideoDecoder);'
        app=one(app,conversion,'''  const nativeResult=await nativeConversion(file,info,plan,signal,report,validate);
  if(nativeResult)return nativeResult;
'''+conversion)
    asset('APP','js',app,mime)
    start=start[:start.index("document.addEventListener('DOMContentLoaded',()=>{")]
    replaces={1:'<script>'+start+'</script>',2:'',3:'',4:'',
              7:'<script id="mediaPack" type="application/json">'+json.dumps({'wave':mediaPack['wave']},separators=(',',':'))+'</script>',
              8:'<script id="airMediaRuntime" src="'+urls['MEDIA']+'"></script>',
              9:'<script src="'+urls['APP']+'"></script>'}
    for i in sorted(replaces,reverse=True):
        m=scripts[i];html=html[:m.start()]+replaces[i]+html[m.end():]
    if raw.split(b'<style>',1)[1].split(b'</style>')[0]!=html.split('<style>',1)[1].split('</style>')[0].encode():
        raise ValueError('CSS changed')
    if raw.split(b'<body>',1)[1].split(b'<script>',1)[0]!=html.split('<body>',1)[1].split('<script>',1)[0].encode():
        raise ValueError('UI changed')
    asset('INDEX','html',html,'text/html; charset=utf-8',index=True)
    expected={e['file'] for e in entries.values()}
    if set(p.name for p in web.iterdir())!=expected:raise ValueError('Unexpected file in generated web directory')
    manifest={'version':'2.0.1','sourceSHA256':sha(raw),'sourceBytes':len(raw),'wasm':urls['WASM'],'entries':entries}
    (dest/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n',encoding='ascii')
    return manifest

if __name__=='__main__':
    m=generate(check_js=True)
    for name,value in m['entries'].items():
        print(name,value['size'],value['bytes'])

