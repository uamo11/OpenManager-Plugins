#!/usr/bin/env python3
"""Installs plugins in OpenManager, on an Android emulator, and uses them as a person would.

    python3 scripts/test_plugins.py OpenManager-debug.apk SAMPLES ocr documents ...

SAMPLES is the folder with the files to use. The screenshots, and what each program printed, are left in out/.
"""
import pathlib
import random
import re
import subprocess
import sys
import time
import xml.etree.ElementTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_registry

PKG = "com.y.om"
MAIN = f"{PKG}/me.zhanghai.android.files.filelist.FileListActivity"
SD = "/storage/emulated/0/om_plugins"
OUT = pathlib.Path("out")
ENGINE = "OpenManager voices"
failed = False


def adb(*args, timeout=120, check=False):
    try:
        return subprocess.run(["adb", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=check).stdout.decode(errors="replace").replace("\r", "")
    except subprocess.TimeoutExpired:
        return ""


def shell(command, timeout=120):
    return adb("shell", command, timeout=timeout)


def result(ok, name, detail=""):
    global failed
    failed |= not ok
    print(("PASS  " if ok else "FAIL  ") + name + (f" ({detail})" if detail else ""), flush=True)
    return ok


def shot(name):
    with open(OUT / f"{name}.png", "wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f, timeout=60)


def nodes():
    shell("rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml", 60)
    try:
        return [n.attrib for n in xml.etree.ElementTree.fromstring(shell("cat /data/local/tmp/ui.xml")).iter("node")]
    except xml.etree.ElementTree.ParseError:
        return []


def find(text, seconds=10, exact=True):
    end = time.time() + seconds
    while True:
        for node in nodes():
            for value in (node.get("text", ""), node.get("content-desc", "")):
                if value == text if exact else text in value:
                    x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node["bounds"]))
                    return (x1 + x2) // 2, (y1 + y2) // 2
        if time.time() > end:
            return None
        time.sleep(1)


def tap(text, seconds=10, exact=True, long=False):
    at = find(text, seconds, exact)
    if at:
        x, y = map(str, at)
        shell(f"input swipe {x} {y} {x} {y} 900" if long else f"input tap {x} {y}")
        time.sleep(1.5)
    return at


def lines():
    return re.findall(r"OMToolE2E\s*: (.*)", adb("logcat", "-d", "-s", "OMToolE2E:I"))


def demo(action):
    shell(f"am broadcast -a me.zhanghai.android.files.action.DEMO -p {PKG} --es action {action}", 40)


def wait_line(start, seconds):
    end = time.time() + seconds
    while time.time() < end:
        for line in lines():
            if line.startswith(start):
                return line
        time.sleep(3)
    return ""


def run(command, seconds=120):
    (OUT / "command.txt").write_text(command)
    adb("push", str(OUT / "command.txt"), "/sdcard/om_tool/command.txt")
    number = str(random.randrange(10 ** 9))
    shell(f"echo {number} > /sdcard/om_tool/id.txt")
    demo("tool_run")
    wait_line(f"run end {number}", seconds)
    text = "\n".join(lines())
    return text.partition(f"run begin {number}\n")[2].partition(f"\nrun end {number}")[0]


def home():
    shell(f"am start -W -n {MAIN}")
    time.sleep(3)


def open_folder():
    shell(f"am force-stop {PKG}")
    time.sleep(1)
    shell(f"am start -W -n {MAIN} -a android.intent.action.VIEW --es {PKG}.extra.PATH_URI file://{SD}")
    time.sleep(6)


def exists(name):
    return shell(f"ls '{SD}/{name}' 2>/dev/null").strip() != ""


def use(name, file, row, then, made, seconds=180, choose=None, shots=False):
    """Long press on `file`, `row` of its menu, the action `choose`, and OK: it must leave `made`."""
    open_folder()
    if not tap(file, long=True):
        shot(f"{name}-failed")
        return result(False, name, f"{file} is not on the screen")
    for _ in range(5):
        if find(row, 0, exact=False):
            break
        shell("input swipe 540 1500 540 1000 300")
    if shots:
        shot(f"{name}-1-menu")
    if not tap(row, exact=False):
        shot(f"{name}-failed")
        return result(False, name, f"no row {row}")
    if choose and not tap(choose):
        shot(f"{name}-failed")
        return result(False, name, f"no action {choose}")
    for step in then:
        if not tap(step):
            shot(f"{name}-failed")
            return result(False, name, f"no {step}")
    if shots and then:
        shot(f"{name}-2-choice")
    if then is not None and find("OK", 2):
        tap("OK")
    start, end = time.time(), time.time() + seconds
    while time.time() < end and not exists(made):
        time.sleep(2)
    time.sleep(5)
    shot(f"{name}-3-result")
    return result(exists(made), name, f"{time.time() - start:.0f} s, {shell(f'''ls -s '{SD}/{made}' | head -4''').strip()}")


def install(slug):
    folder = pathlib.Path("plugins", slug).resolve()
    package = OUT / f"{slug}.omplugin"
    package.write_bytes(build_registry.build_zip(build_registry.package_files(folder, {"icon.png"})))
    adb("push", str(package), "/sdcard/om_tool/plugin.omplugin")
    adb("logcat", "-c")
    home()
    start = time.time()
    demo("tool_install")
    line = wait_line("install ready=", 900)
    ok = "ready=true" in line and "error=null" in line
    result(ok, f"{slug} installs", f"{time.time() - start:.0f} s: {line}")
    if not ok:
        print(adb("logcat", "-d")[-3000:])
    return ok


def ocr():
    use("ocr-text", "receipt.png", "Text from Images", [], "receipt.txt", choose="Extract the text", shots=True)
    text = shell(f"cat {SD}/receipt.txt")
    result("48213" in text and "mountain" in text, "ocr reads the words", repr(text[:80]))
    use("ocr-pdf", "receipt.png", "Text from Images", [], "receipt (OCR).pdf", choose="Make a searchable PDF")


def documents():
    use("documents-doc", "report.doc", "Convert the document", [], "report.pdf", shots=True)
    use("documents-xls", "sales.xls", "Convert the spreadsheet", ["Excel (XLSX)"], "sales.xlsx", shots=True)


def ffmpeg():
    use("ffmpeg-compress", "video.mp4", "FFmpeg", ["Medium", "480p"], "video (smaller).mp4", choose="Make it smaller", shots=True)
    use("ffmpeg-cut", "video.mp4", "FFmpeg", [], "video (cut).mp4", choose="Keep only a part")
    use("ffmpeg-mp3", "video.mp4", "FFmpeg", ["Sound: MP3"], "video.mp3", choose="Convert", shots=True)


def unity():
    use("unity", "game.apk", "Get the Unity classes", [], "game (Il2Cpp)/dump.cs", 400, shots=True)


def yt_dlp():
    print(run("cd /sdcard/om_tool && download https://samplelib.com/lib/preview/mp4/sample-5s.mp4 720 false false", 240)[-600:])
    result(shell("ls /sdcard/om_tool/*.mp4 2>/dev/null").strip() != "", "yt-dlp downloads a file")
    home()
    demo("tool_open")
    time.sleep(5)
    shot("yt-dlp-1-open")


def cloud():
    shell("mkdir -p '/sdcard/om_cloud/My photos'; echo hello > /sdcard/om_cloud/notes.txt")
    print(run("rclone config create Dropbox alias remote /sdcard/om_cloud && rclone listremotes --long"))
    demo("tool_open")
    result(bool(find("Dropbox", 25)), "the account is in the screen of the cloud")
    shot("cloud-1-accounts")
    tap("Open")
    result(bool(find("notes.txt", 40)), "its files are shown")
    shot("cloud-2-files")
    # From cold, where the folder may be asked for again while the service of the account starts.
    for i in range(6):
        shell(f"am force-stop {PKG}")
        home()
        demo("tool_open")
        find("Dropbox", 25)
        tap("Open")
        if i % 2:
            home()
            demo("tool_open")
            tap("Open")
        if not result(bool(find("notes.txt", 40)), f"its files are shown after a new start ({i + 1})"):
            shot(f"cloud-failed-{i + 1}")
            print("\n".join(l for l in adb("logcat", "-d").splitlines() if re.search(r"OMCloud|OMLinux", l))[-2000:])
    tap("notes.txt")
    time.sleep(6)
    result(bool(find("hello", 15, exact=False)), "a file of it opens")
    shot("cloud-3-file")
    home()
    demo("tool_open")
    find("Add", 25, exact=False)
    tap("Add account")
    result(bool(find("OneDrive", 5)), "the services are listed")
    shot("cloud-4-services")


def voices():
    demo("tool_open")
    ok = bool(find("Download", 20))
    result(ok, "the list of voices is shown")
    shot("voices-1-list")
    tap("Download")
    result(bool(find("Listen", 300)), "a voice is downloaded")
    shot("voices-2-installed")
    tap("Listen")
    end, spoke = time.time() + 90, ""
    while time.time() < end and not spoke:
        spoke = "".join(re.findall(r"OMVoices\s*: (Spoke.*|Could not.*)", adb("logcat", "-d"))[:1])
        time.sleep(2)
    result(spoke.startswith("Spoke"), "it speaks", spoke)
    if not spoke.startswith("Spoke"):
        print("\n".join(l for l in adb("logcat", "-d").splitlines() if re.search(r"OMVoices|TextToSpeech|avc: denied|linker", l))[-3000:])
    shell("am start -a com.android.settings.TTS_SETTINGS")
    time.sleep(5)
    shot("voices-3-android")
    # Only what these voices are called: the name of the app is also in its report of a crash.
    if not find(ENGINE, 5):
        tap("Preferred engine", 3, exact=False)
    result(bool(find(ENGINE, 10)), "Android offers it")
    shot("voices-4-engine")


def main():
    apk, samples, *slugs = sys.argv[1:]
    OUT.mkdir(exist_ok=True)
    print(adb("install", "-r", "-g", apk, timeout=300))
    shell(f"appops set {PKG} MANAGE_EXTERNAL_STORAGE allow; rm -rf /sdcard/om_tool /sdcard/om_plugins; mkdir -p /sdcard/om_tool {SD}")
    for sample in sorted(pathlib.Path(samples).iterdir()):
        adb("push", str(sample), f"{SD}/", timeout=600)
    adb("logcat", "-G", "8M")
    home()
    time.sleep(5)
    for slug in slugs:
        print(f"=== {slug}", flush=True)
        try:
            if install(slug):
                globals()[slug.replace("-", "_")]()
        except Exception as error:
            result(False, slug, repr(error))
        home()
        demo("tool_remove")
        line = wait_line("remove ", 180)
        result("error=null" in line, f"{slug} is removed", line)
    log = adb("logcat", "-d")
    (OUT / "logcat.txt").write_text(log)
    # The app keeps its own report of a crash, and then Android's log has none.
    crash = "\n".join(re.findall(r"FATAL EXCEPTION.*\n.*Process: com\.y\.om.*\n.*", log))
    crash += shell("cat /sdcard/OM2/logs/crash_*.log 2> /dev/null")
    result(not crash.strip(), "the app did not crash", crash[:3000])
    sys.exit(failed)


main()
