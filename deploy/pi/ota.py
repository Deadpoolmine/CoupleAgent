"""Local application image builder and SSH push client, Windows/WSL or Linux."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
PI=ROOT/"deploy/pi"

def run(*cmd,**kw):
    subprocess.run(cmd,cwd=ROOT,check=True,**kw)

def pack():
    if subprocess.check_output(["git","status","--porcelain","--","couple","plugins","web","requirements-web.txt","deploy/pi"],cwd=ROOT):
        raise SystemExit("Commit application and deployment changes before packaging")
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    output=ROOT/"data"/"ota"
    output.mkdir(parents=True,exist_ok=True)
    image=output/("couple-"+revision[:12]+".sqfs")
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        root=Path(tmp)
        src=root/"src"
        run("git","archive","--format=zip","-o",str(root/"src.zip"),revision,"couple","plugins","web","deploy/pi","requirements-web.txt")
        shutil.unpack_archive(root/"src.zip",src)
        npm="npm.cmd" if os.name=="nt" else "npm"
        for args in (["ci","--no-fund","--no-audit"],["test"],["run","build"]):
            run(npm,"--prefix",str(src/"web"),*args)
        app=root/"app"
        app.mkdir()
        for name in ("couple","plugins","web/dist","web/node_modules/silk-wasm"):
            shutil.copytree(src/name,app/name)
        for name in ("requirements-web.txt","deploy/pi/serve.py","deploy/pi/check.py"):
            shutil.copy2(src/name,app)
        shutil.copy2(src/"web/decode.cjs",app/"web")
        (app/"VERSION").write_text(revision)
        args=["mksquashfs","app","build.sqfs","-all-root","-noappend","-no-progress","-processors","2","-comp","gzip"]
        if os.name=="nt":
            args=["wsl.exe","-d","Ubuntu","--",*args]
        subprocess.run(args,cwd=root,check=True)
        (root/"build.sqfs").replace(image)
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    image.with_suffix(".sha256").write_text(digest)
    print(image,digest)

def deploy(host,folder,image):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9.-]*",host):
        raise SystemExit("Use user@host")
    if not all(re.fullmatch(r"[a-zA-Z0-9_-]+",s) for s in folder.split("/")):
        raise SystemExit("Use a relative device directory")
    data=image.read_bytes() if image else b""
    digest=image.with_suffix(".sha256").read_text().strip() if image else "rollback"
    if image and hashlib.sha256(data).hexdigest()!=digest:
        raise SystemExit("Invalid local checksum")
    script=base64.b64encode((PI/"ota-device.py").read_bytes()).decode()
    command=f"""cd ~/{folder} && python3 -c 'import base64;exec(base64.b64decode("{script}"))' {digest}"""
    run("ssh","-T","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes",host,command,input=data)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    subs=parser.add_subparsers(dest="action",required=True)
    subs.add_parser("pack")
    for name in ("push","rollback"):
        sub=subs.add_parser(name)
        sub.add_argument("host")
        sub.add_argument("--dir",default="shiguang")
        if name=="push":
            sub.add_argument("image",type=Path)
    args=parser.parse_args()
    if args.action=="pack":
        pack()
    else:
        deploy(args.host,args.dir,getattr(args,"image",None))
