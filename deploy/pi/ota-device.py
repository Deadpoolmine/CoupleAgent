"""Run via authenticated SSH on the Pi. The working directory is a Compose installation."""
import ctypes
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

def run(*cmd, **kwargs):
    return subprocess.run(cmd, check=True, **kwargs)

def exchange(other):
    # Both directories live on the same filesystem.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, b"app", -100, os.fsencode(other), 2):
        raise OSError(ctypes.get_errno(), "Cannot swap application directories")

def activate():
    run("docker","compose","up","-d","--no-build","--force-recreate","journal",timeout=120)
    for _ in range(24):
        time.sleep(3)
        try:
            run("docker","compose","exec","-T","journal","python","check.py",
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
            break
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            continue
    else:
        raise RuntimeError("Health check failed")
    run("docker","compose","exec","-T","journal","python","check.py","--pdf",timeout=90)

def update(digest):
    lock=Path(".ota.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not all(Path(p).exists() for p in ("compose.yaml","app/serve.py","state","keys")):
        raise RuntimeError("Not a CoupleAgent installation")
    previous=Path("previous")
    if previous.exists() and (previous.is_symlink() or not (previous/"serve.py").is_file()):
        raise RuntimeError("Unrecognized previous directory")
    if digest=="rollback":
        if not (previous/"serve.py").is_file():
            raise RuntimeError("No previous application")
        incoming=previous
    else:
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            image=Path(tmp)/"app.sqfs"
            data=sys.stdin.buffer.read(128*1024*1024+1)
            if len(data)>128*1024*1024 or hashlib.sha256(data).hexdigest()!=digest:
                raise RuntimeError("Image size or SHA256 mismatch")
            image.write_bytes(data)
            del data
            incoming=Path(tmp)/"incoming"
            run("unsquashfs","-no-progress","-d",str(incoming),str(image))
            for p in ("serve.py","check.py","web/dist/index.html","couple/server.py","VERSION"):
                if not (incoming/p).is_file():
                    raise RuntimeError("Missing "+p)
            if (incoming/"requirements-web.txt").read_text()!=Path("requirements-web.txt").read_text():
                raise RuntimeError("Runtime dependencies differ. Upgrade the base runtime first.")
            if (Path("app")/"VERSION").exists() and (Path("app")/"VERSION").read_bytes()==(incoming/"VERSION").read_bytes():
                print("Already running this build")
                return
            if previous.exists():
                exchange_previous=Path(tmp)/"older"
                previous.rename(exchange_previous)
            incoming.rename(previous)
            incoming=previous
    exchange(incoming)
    try:
        activate()
    except BaseException:
        print("Restoring previous application",flush=True)
        exchange(incoming)
        activate()
        raise
    print("Running",Path("app/VERSION").read_text().strip() if Path("app/VERSION").exists() else "original installation")

if __name__=="__main__":
    update(sys.argv[1])
