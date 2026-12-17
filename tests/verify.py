"""Run headless editor checks against the built desktop binary and the reference HTML."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse
import functools
import os
import platform
import re
import subprocess
import sys
import threading

ROOT=Path(__file__).resolve().parents[1]
def native_program():
    arch=platform.machine().lower()
    arch={"x86_64":"amd64","aarch64":"arm64"}.get(arch,arch)
    if sys.platform=="darwin":
        return ROOT/"dist/macos/AirNotes.app/Contents/MacOS/AirNotes"
    return ROOT/"dist"/(platform.system().lower()+"-"+arch)/("AirNotes.exe" if os.name=="nt" else "AirNotes")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--full",action="store_true",help="Include video export, WASM and cross-import")
    opts=parser.parse_args()
    out=opts.results.resolve()
    out.mkdir(exist_ok=True,parents=True)
    if any(out.iterdir()):
        parser.error("Choose an empty directory")
    subprocess.run(["node",ROOT/"tests/grade.cjs"],check=True,cwd=ROOT)
    original=functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT/"original"))
    with ThreadingHTTPServer(("127.0.0.1",0),original) as reference:
        server=threading.Thread(target=reference.serve_forever,daemon=True)
        server.start()
        proc=subprocess.Popen([native_program(),"--serve","0"],stdout=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip()
            if not re.fullmatch(r"http://localhost:\d+/",url):
                raise RuntimeError("Run tools/build.py first")
            env=dict(os.environ,AIRNOTES_URL=url,
                     AIRNOTES_ORIGINAL=f"http://127.0.0.1:{reference.server_port}/AirNotes.html",
                     PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
            checks=["ui","video_ui"]+(["media"] if opts.full else [])
            for test in checks:
                args=[sys.executable,"-u",ROOT/"tests"/(test+".py"),out/test]
                if not opts.full:
                    args.append("desktop")
                with (out/(test+".log")).open("wb") as stream:
                    subprocess.run(args,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                                   timeout=900,check=True)
                print("PASS",test,flush=True)
        finally:
            proc.terminate()
            proc.wait(timeout=15)
            proc.stdout.close()
            reference.shutdown()
            server.join(timeout=10)

if __name__=="__main__":
    main()
