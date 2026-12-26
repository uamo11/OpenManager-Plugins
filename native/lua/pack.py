#!/usr/bin/env python3
"""Packs what build.sh left, for OpenManager to download: pack.py TAG OUT."""
import hashlib
import json
import pathlib
import subprocess
import sys

tag, out = sys.argv[1], pathlib.Path(sys.argv[2])
for abi in ("arm64-v8a", "x86_64"):
    package = f"om-lua-{abi}.tar.gz"
    tar = subprocess.run(["tar", "--sort=name", "--mtime=@0", "--owner=0", "--group=0", "--numeric-owner", "-c", "-C", out / abi, "lua", "luac"],
                         check=True, stdout=subprocess.PIPE).stdout
    data = subprocess.run(["gzip", "-n9"], input=tar, check=True, stdout=subprocess.PIPE).stdout
    (out / "release").mkdir(exist_ok=True)
    (out / "release" / package).write_bytes(data)
    (out / "release" / f"{abi}.json").write_text(json.dumps({
        "version": "5.4.9", "sha512": hashlib.sha512(data).hexdigest(),
        "url": f"https://github.com/uamo11/OpenManager-Plugins/releases/download/{tag}/{package}"}))
    print(package, len(data))
