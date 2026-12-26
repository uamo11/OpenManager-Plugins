#!/usr/bin/env python3
"""Builds the engine of the Offline Voices plugin and its list of voices.

The engine is sherpa-onnx, as its authors release it for Android, checked against the SHA-256
below: this only takes the files of one kind of phone out of it. The voices are the ones of Piper
that the same project publishes. They are not copied here: the app downloads each from its own
release, checked against the SHA-256 written in voices.json. Only the voices that spoke in this
build are in that list.

    python3 -I scripts/build_voices.py VERSION OUT
"""
import array
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import urllib.request
import wave

SHERPA = "1.13.8"
BASE = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/v{SHERPA}"
VOICES = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models"
ANDROID = (f"{BASE}/sherpa-onnx-v{SHERPA}-android.tar.bz2",
           "2ff63469a71cb6009aa2e3ed5f4a670f8abdcbe4bb9ffd23776afc792a6b4f44")
LINUX = (f"{BASE}/sherpa-onnx-v{SHERPA}-linux-x64-shared.tar.bz2",
         "c0bdb7907d3a74bba1d55d22bf4d9fa75586cf1530614ebe88a27b9118e015c4")
LIBRARIES = ("libonnxruntime.so", "libsherpa-onnx-jni.so")
ABIS = ("arm64-v8a", "x86_64")
# Voices of a character of a game are not ours to offer.
EXCLUDED = re.compile(r"glados|fp16")
NAME = re.compile(r"vits-piper-([a-z]{2,3}_[A-Z]{2}-[A-Za-z0-9_]+-(?:x_low|low|medium|high))(-int8)?\.tar\.bz2")
KNOWN = re.compile(r"(tokens\.txt|MODEL_CARD|README(\.md)?|LICENSE.*|.*\.onnx|.*\.json|.*\.py|.*\.sh|\.gitattributes)$")
TEXT = {"zh": "你好，今天天气很好，我们去公园散步。"}
NUMBERS = "2026, 15, 387, 42."


def fetch(url, path):
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=120) as response, open(path, "wb") as out:
        while block := response.read(1 << 20):
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


def fetch_checked(source, path):
    url, expected = source
    actual = fetch(url, path)
    if actual != expected:
        sys.exit(f"{url}: {actual}, expected {expected}")


def assets():
    api = "https://api.github.com/repos/k2-fsa/sherpa-onnx/releases/tags/tts-models"
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"]} if os.environ.get("GH_TOKEN") else {}
    def get(url):
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
            return json.load(response)
    release = get(api)["id"]
    page = 1
    while items := get(f"https://api.github.com/repos/k2-fsa/sherpa-onnx/releases/{release}/assets?per_page=100&page={page}"):
        yield from items
        page += 1


def speak(engine, folder, voice, wav):
    model = next(f for f in os.listdir(folder) if f.endswith(".onnx"))
    subprocess.run(
        [f"{engine}/bin/sherpa-onnx-offline-tts", f"--vits-model={folder}/{model}", f"--vits-tokens={folder}/tokens.txt",
         f"--vits-data-dir={folder}/espeak-ng-data", f"--output-filename={wav}", TEXT.get(voice[:2], NUMBERS)],
        env={"LD_LIBRARY_PATH": f"{engine}/lib"}, check=True, capture_output=True, timeout=120)
    with wave.open(wav) as audio:
        samples = array.array("h", audio.readframes(audio.getnframes()))
        seconds = audio.getnframes() / audio.getframerate()
        level = math.sqrt(sum(s * s for s in samples) / max(1, len(samples))) / 32768
        return audio.getframerate(), seconds, level


def main():
    version, out = sys.argv[1:]
    os.makedirs(out)
    work = os.path.join(out, "work")
    os.makedirs(work)
    fetch_checked(LINUX, f"{work}/linux.tar.bz2")
    fetch_checked(ANDROID, f"{work}/android.tar.bz2")
    for name in ("linux", "android"):
        with tarfile.open(f"{work}/{name}.tar.bz2") as archive:
            archive.extractall(f"{work}/{name}", filter="data")
    engine = f"{work}/linux/{os.listdir(f'{work}/linux')[0]}"

    chosen = {}
    for asset in assets():
        match = NAME.fullmatch(asset["name"])
        if match and not EXCLUDED.search(asset["name"]) and (match[2] or match[1] not in chosen):
            chosen[match[1]] = asset
    voices, data = [], None
    for voice, asset in sorted(chosen.items()):
        archive_path, folder = f"{work}/voice.tar.bz2", f"{work}/voice"
        subprocess.run(["rm", "-rf", folder], check=True)
        try:
            digest = fetch(f"{VOICES}/{asset['name']}", archive_path)
            if asset.get("digest") and asset["digest"] != "sha256:" + digest:
                raise ValueError("wrong checksum")
            with tarfile.open(archive_path) as archive:
                archive.extractall(folder, filter="data")
            inner = f"{folder}/{os.listdir(folder)[0]}"
            others = [f for f in os.listdir(inner) if f != "espeak-ng-data" and not KNOWN.fullmatch(f)]
            if others or len([f for f in os.listdir(inner) if f.endswith(".onnx")]) != 1:
                raise ValueError(f"it needs something else: {others}")
            rate, seconds, level = speak(engine, inner, voice, f"{work}/voice.wav")
            if seconds < 1 or level < 0.005:
                raise ValueError(f"it says nothing: {seconds:.1f} s, level {level:.4f}")
        except Exception as error:
            print(f"SKIPPED {voice}: {str(error)[:200]}", flush=True)
            continue
        print(f"OK {voice}: {rate} Hz, {seconds:.1f} s, level {level:.3f}, {asset['size'] >> 20} MB", flush=True)
        voices.append({"id": voice, "file": asset["name"], "size": asset["size"], "sha256": digest})
        # Every voice brings the same dictionaries: one copy, with the engine, is enough for all.
        if data is None:
            data = f"{work}/espeak-ng-data"
            os.rename(f"{inner}/espeak-ng-data", data)
    if len(voices) < 100:
        sys.exit(f"Only {len(voices)} voices")

    with open(f"{work}/voices.json", "w", encoding="utf-8") as f:
        json.dump({"base": VOICES, "voices": voices}, f, separators=(",", ":"))
    for abi in ABIS:
        package = f"om-voices-{abi}.tar.gz"
        libraries = next(root for root, _, files in os.walk(f"{work}/android") if root.endswith(abi) and LIBRARIES[1] in files)
        tar = ["tar", "--sort=name", "--mtime=@0", "--owner=0", "--group=0", "--numeric-owner", "-c",
               "-C", libraries, *LIBRARIES, "-C", os.path.abspath(work), "espeak-ng-data", "voices.json"]
        with open(f"{out}/{package}", "wb") as f:
            packed = subprocess.run(tar, check=True, stdout=subprocess.PIPE).stdout
            f.write(subprocess.run(["gzip", "-n9"], input=packed, check=True, stdout=subprocess.PIPE).stdout)
        with open(f"{out}/{package}", "rb") as f:
            sha512 = hashlib.sha512(f.read()).hexdigest()
        with open(f"{out}/{abi}.json", "w") as f:
            json.dump({"version": SHERPA, "sha512": sha512,
                       "url": f"https://github.com/uamo11/OpenManager-Plugins/releases/download/{version}/{package}"}, f)
        print(package, os.path.getsize(f"{out}/{package}"), "bytes,", len(packed), "unpacked", {l: os.path.getsize(f"{libraries}/{l}") for l in LIBRARIES})
    subprocess.run(["rm", "-rf", work], check=True)


main()
