#!/usr/bin/env python3
"""Measure what the plugins with a program really download and take up.

A package weighs some KB, but its program comes from its own site when it is installed, so the store
has to say the weight of both. Nothing here is an estimate: the tools of Alpine are installed in a
container the same way OpenManager does it, counting the bytes of its network and of its disk, and
the ones built for Android are downloaded and unpacked.

    python3 scripts/measure_sizes.py arm64-v8a > arm64.json     # needs docker, on a machine of that ABI
    python3 scripts/measure_sizes.py --merge arm64.json x86_64.json   # writes sizes.json
"""

import hashlib
import json
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
# The same as in OmLinux.kt.
ALPINE = "3.25.1"
BASE_PACKAGES = "ca-certificates curl git tzdata"
ARCHS = {"arm64-v8a": "aarch64", "x86_64": "x86_64"}
MINIROOTFS = "https://dl-cdn.alpinelinux.org/alpine/v{branch}/releases/{arch}/alpine-minirootfs-{version}-{arch}.tar.gz"


def log(text):
    print(text, file=sys.stderr, flush=True)


def manifests():
    for path in sorted((ROOT / "plugins").glob("*/manifest.json")):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("tool"):
            yield path, manifest


def fetch(url, target):
    with urllib.request.urlopen(url, timeout=60) as response, open(target, "wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
    return target.stat().st_size


def unpacked_size(archive):
    with tarfile.open(archive) as tar:
        return sum(member.size for member in tar if member.isfile())


def docker(*args):
    return subprocess.run(["docker", *args], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


class Container:
    """A container with Alpine as OpenManager leaves it, and its counters."""

    def __init__(self, image):
        self.id = docker("run", "-d", "--rm", image, "sleep", "7200")

    def run(self, script, env=()):
        options = [part for name, value in dict(env).items() for part in ("-e", f"{name}={value}")]
        subprocess.run(
            ["docker", "exec", "-e", "HOME=/root", "-e", "PATH=/root/.local/bin:/root/.venv/bin:/root/.opencode/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "-e", "CI=1", "-e", "NO_COLOR=1", "-e", "TERM=dumb", *options, self.id,
             "sh", "-c", "set -eo pipefail\n" + script],
            check=True, stdout=sys.stderr, stderr=sys.stderr, timeout=1800)

    def received(self):
        return int(docker("exec", self.id, "cat", "/sys/class/net/eth0/statistics/rx_bytes"))

    def files(self):
        # The sum of the files, as the app counts it, and not their blocks.
        out = docker("exec", self.id, "sh", "-c",
                     "find / -xdev -type f -exec stat -c '%i %s' {} + | sort -u -k1,1n | awk '{s+=$2} END {printf \"%d\", s}'")
        return int(out)

    def close(self):
        subprocess.run(["docker", "rm", "-f", self.id], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def measure(abi):
    arch, result = ARCHS[abi], {}
    with tempfile.TemporaryDirectory() as folder:
        archive = pathlib.Path(folder, "alpine.tar.gz")
        url = MINIROOTFS.format(branch=ALPINE.rpartition(".")[0], arch=arch, version=ALPINE)
        base = {"downloadBytes": fetch(url, archive), "installedBytes": unpacked_size(archive)}
        image = "om-alpine"
        docker("import", str(archive), image)
        container = Container(image)
        try:
            before = container.received()
            container.run(f"apk add -q --no-progress {BASE_PACKAGES}")
            base["downloadBytes"] += container.received() - before
            base["installedBytes"] = container.files()
            docker("commit", container.id, "om-base")
        finally:
            container.close()
        result["alpine"] = base
        log(f"alpine: {base}")

        for _, manifest in manifests():
            tool, plugin = manifest["tool"], manifest["id"]
            if abi not in tool["abis"]:
                continue
            if tool["runtime"] == "android":
                with urllib.request.urlopen(tool["release"].replace("{abi}", abi), timeout=60) as response:
                    release = json.load(response)
                archive = pathlib.Path(folder, "program.tar.gz")
                size = {"downloadBytes": fetch(release["url"], archive), "installedBytes": unpacked_size(archive)}
                digest = hashlib.sha512(archive.read_bytes()).hexdigest()
                if digest != release["sha512"].lower():
                    raise SystemExit(f"{plugin}: wrong checksum")
            elif tool["runtime"] == "system":
                # Its script only writes settings: everything it brings is in the image.
                archive = pathlib.Path(folder, "system.tar.gz")
                image = tool["images"][abi]
                size = {"downloadBytes": fetch(image["url"], archive), "installedBytes": unpacked_size(archive)}
                if hashlib.sha256(archive.read_bytes()).hexdigest() != image["sha256"]:
                    raise SystemExit(f"{plugin}: wrong checksum")
            else:
                container = Container("om-base")
                try:
                    network, disk = container.received(), container.files()
                    if tool.get("packages"):
                        container.run("apk add -q --no-progress -U -t .plugin " + " ".join(tool["packages"]))
                    settings = {"SETTING_" + s["key"].upper(): s.get("defaultValue", "") for s in manifest.get("settings", [])}
                    container.run(tool["install"], {**tool.get("env", {}), **settings, "EXTRA_GROUP": ".plugin-extra", "LANGUAGE": "es_ES"})
                    size = {"downloadBytes": container.received() - network, "installedBytes": container.files() - disk}
                finally:
                    container.close()
            result[plugin] = size
            log(f"{plugin}: {size}")
    return result


def merge(files):
    """Every file is named after its ABI."""
    measured = {pathlib.Path(name).stem: json.loads(pathlib.Path(name).read_text()) for name in files}
    # Apart from the manifests: a program grows without its plugin having a new version.
    sizes = {m["id"]: {abi: measured[abi][m["id"]] for abi in m["tool"]["abis"]} for _, m in manifests()}
    (ROOT / "sizes.json").write_text(json.dumps(sizes, indent=2) + "\n", encoding="utf-8")
    for abi, sizes in measured.items():
        log(f"OmLinux.kt, {abi}: {sizes['alpine']}")


if __name__ == "__main__":
    if sys.argv[1] == "--merge":
        merge(sys.argv[2:])
    else:
        json.dump(measure(sys.argv[1]), sys.stdout, indent=2)
