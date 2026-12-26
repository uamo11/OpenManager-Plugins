#!/usr/bin/env python3
"""Installs plugins in OpenManager, on an Android emulator, and uses them as a person would.

    python3 scripts/test_plugins.py OpenManager-debug.apk SAMPLES ocr documents ...

SAMPLES is the folder with the files to use. The screenshots, and what each program printed, are left in out/.
"""
import json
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
                if value.strip().lower() == text.lower() if exact else text in value:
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


def has_program(slug):
    return "tool" in json.loads(pathlib.Path("plugins", slug, "manifest.json").read_text())


def install(slug, only_send=False):
    folder = pathlib.Path("plugins", slug).resolve()
    package = OUT / f"{slug}.omplugin"
    assets = {"icon.png"} if has_program(slug) else {"icon.png", build_registry.CODE_FILE}
    package.write_bytes(build_registry.build_zip(build_registry.package_files(folder, assets)))
    adb("push", str(package), "/sdcard/om_tool/plugin.omplugin")
    adb("logcat", "-c")
    home()
    if only_send:
        return True
    if not has_program(slug):
        # Opening it installs it.
        return True
    start = time.time()
    demo("tool_install")
    line = wait_line("install ready=", 900)
    ok = "ready=true" in line and "error=null" in line
    result(ok, f"{slug} installs", f"{time.time() - start:.0f} s: {line}")
    if not ok:
        print(adb("logcat", "-d")[-3000:])
    return ok


def notifications():
    return re.findall(r"android\.(?:title|text)=\w+ \((.*?)\)\n", shell(f"dumpsys notification --noredact | sed -n '/pkg={PKG}/,/^    NotificationRecord/p'"))


def background():
    """A program is downloaded while the user does something else."""
    name = "Text from Images (OCR)"
    install("ocr", only_send=True)
    # The network of GitHub is so fast that it ended before looking at it.
    adb("root")
    time.sleep(4)
    adb("wait-for-device")
    slow = "INPUT -p tcp --sport 443 -m limit --limit 150/second --limit-burst 40 -j ACCEPT; iptables {} INPUT {}-p tcp --sport 443 -j DROP"
    print("      slow network:", shell("iptables -I " + slow.format("-I", "2 ")).strip() or "on")
    for again in (False, True):
        if again:
            # The store is still on top, with its button again.
            result(bool(tap("Install", 15)), "cancelled, the store offers it again")
        else:
            demo("tool_open")
        result(bool(tap("Install", 15)), "the download is offered first")
        if not again:
            shot("background-1-progress")
        result(bool(tap("In background", 15)), "it can go on in the background")
        end, seen = time.time() + 60, []
        while time.time() < end and not any("%" in text for text in seen):
            seen = notifications()
        result(name in seen, "a notification says how it goes", str(seen))
        demo("store")
        time.sleep(4)
        if not again:
            tap("Installed", 3, exact=False)
            result(bool(find(" %", 20, exact=False)) or bool(find("…", 1)), "the store says how it goes")
            shot("background-2-store")
        shell("input keyevent HOME; cmd statusbar expand-notifications")
        time.sleep(3)
        if not again:
            shot("background-3-notification")
            # Android 14 shows it folded: dragging it down shows its buttons.
            for _ in range(5):
                if find("Cancel", 2):
                    break
                row = find(name, 5)
                if row:
                    shell(f"input swipe {row[0]} {row[1]} {row[0]} {row[1] + 500} 600")
                    time.sleep(2)
            at = find("Cancel", 5)
            result(bool(at), "it can be cancelled from the notification")
            if at:
                shell(f"input tap {at[0]} {at[1]}")
            time.sleep(5)
            result(name not in notifications(), "cancelled, its notification goes away", str(notifications()))
        shell("cmd statusbar collapse")
        home()
    shell("iptables -D " + slow.format("-D", ""))
    end, seen = time.time() + 600, []
    while time.time() < end and not any("is ready" in text for text in seen):
        time.sleep(4)
        seen = notifications()
    result(any("is ready" in text for text in seen), "a notification says that it ended", str(seen))
    time.sleep(4)
    result("Checking that it starts" not in notifications(), "the one with the progress goes away", str(notifications()))
    shot("background-4-ended")
    shell("cmd statusbar expand-notifications")
    time.sleep(3)
    tap("is ready", 5, exact=False)
    time.sleep(5)
    shot("background-5-opened")
    result(not any("is ready" in text for text in notifications()), "opening it takes the notification away")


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


def il2cpp_dumper():
    use("il2cpp-apk", "game.apk", "Get the Il2Cpp classes", [], "game (Il2Cpp)/dump.cs", 500, shots=True)
    time.sleep(6)
    top = shell("dumpsys activity activities | grep -m1 -i ResumedActivity")
    result("TextEditor" in top and bool(find("dump.cs", 10, exact=False)), "dump.cs opens in the editor", top.strip())
    shot("il2cpp-apk-4-editor")
    # The two files on their own: first with the other one in the same folder, then with one chosen.
    use("il2cpp-so", "libil2cpp.so", "Get the Il2Cpp classes", ["Everything: script.json, il2cpp.h, DLL…"], "om_plugins (Il2Cpp)/script.json", 500, shots=True)
    open_folder()
    shell(f"mkdir -p {SD}/alone; mv {SD}/libil2cpp.so {SD}/alone/")
    shell(f"am start -W -n {MAIN} -a android.intent.action.VIEW --es {PKG}.extra.PATH_URI file://{SD}/alone")
    time.sleep(6)
    tap("libil2cpp.so", long=True)
    for _ in range(5):
        if find("Get the Il2Cpp classes", 0, exact=False):
            break
        shell("input swipe 540 1500 540 1000 300")
    tap("Get the Il2Cpp classes", exact=False)
    tap("Choose")
    time.sleep(4)
    result("FilePicker" in shell("dumpsys activity activities | grep -m1 -i ResumedActivity"), "the other file can be chosen")
    shot("il2cpp-choose-1-picker")
    for step in ("om_plugins", "global-metadata.dat"):
        for _ in range(8):
            if find(step, 0):
                break
            shell("input swipe 540 1600 540 900 400")
        tap(step)
        time.sleep(2)
    result(bool(find(f"{SD}/global-metadata.dat", 5)), "the file chosen is in the dialog")
    shot("il2cpp-choose-2-dialog")
    # One class.
    shell("input swipe 540 1500 540 600 300")
    tap("One file per class", 3)
    tap("OK")
    end = time.time() + 400
    while time.time() < end and not exists("alone/alone (Il2Cpp)/dump.cs"):
        time.sleep(3)
    result(exists("alone/alone (Il2Cpp)/dump.cs"), "il2cpp with a file chosen")
    shot("il2cpp-choose-3-result")


def lua():
    use("lua-run", "hello.lua", "Lua 5.4", [], "hello.txt", 30, choose="Run", shots=True)
    text = shell(f"cat {SD}/hello.txt")
    result("Lua 5.4 0 [1,2,{" in text and "true" in text, "lua has its libraries", repr(text))
    shell(f"rm -f {SD}/hello.txt")
    open_folder()
    tap("hello.lua", long=True)
    for _ in range(5):
        if find("Lua 5.4", 0, exact=False):
            break
        shell("input swipe 540 1500 540 1000 300")
    tap("Lua 5.4", exact=False)
    tap("Run with arguments…")
    shot("lua-arguments-1-dialog")
    shell("input text 'one%s\"two%sthree\"'")
    time.sleep(1)
    if not find("OK", 1):
        shell("input keyevent BACK")
    tap("OK")
    time.sleep(5)
    text = shell(f"cat {SD}/hello.txt")
    result("Lua 5.4 2 " in text and "two three" in text, "lua gets its arguments", repr(text))
    shot("lua-arguments-2-result")
    home()
    demo("tool_open")
    time.sleep(6)
    shell("input text 'io.open(\"/sdcard/om_tool/c.txt\",\"w\"):write(6*7):close()'; input keyevent ENTER")
    time.sleep(1)
    for line in ("t%s=%s{4,8,15,16,23,42}", "for%si,v%sin%sipairs(t)%sdo%sio.write(v,%s\"%s\")%send%sprint()", "require(\"cjson\").encode(t)"):
        shell(f"input text '{line}'; input keyevent ENTER")
        time.sleep(1)
    time.sleep(2)
    shot("lua-console")
    result(shell("cat /sdcard/om_tool/c.txt").strip() == "42", "the console of lua works")


def key_attestation():
    demo("tool_open")
    ok = bool(find("Security level", 40, exact=False)) or bool(find("could not certify", 5, exact=False))
    result(ok, "the screen says what the phone certifies", "; ".join(re.findall(r"OMAttestation\s*: (.*)", adb("logcat", "-d"))[:2])[:300])
    shot("attestation-1-top")
    print(" | ".join(n.get("text", "") for n in nodes() if n.get("text"))[:2500])
    result(bool(tap("Save the result")), "it can be saved")
    time.sleep(5)
    text = shell("cat /sdcard/OM2/key-attestation/*.txt")
    result("Android" in text, "the report is saved", repr(text[:200]))
    print(text[:3000])
    shot("attestation-2-saved")
    shell("input keyevent BACK")
    for i in range(3, 6):
        shell("input swipe 540 1700 540 500 500")
        time.sleep(1)
        shot(f"attestation-{i}")
    home()
    demo("tool_open")
    find("Save the result", 20)
    tap("Update the list")
    time.sleep(12)
    shot("attestation-6-updated")
    result(bool(find("Save the result", 30)) and "status.json" in shell(f"run-as {PKG} ls files/key_attestation"), "the list of Google is updated")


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
            if slug == "background":
                background()
                slug = "ocr"
            elif install(slug):
                globals()[slug.replace("-", "_")]()
        except Exception as error:
            result(False, slug, repr(error))
        home()
        # Several screens of the app may answer: a late one must not be taken for the next plugin.
        adb("logcat", "-c")
        demo("tool_remove")
        wait_line("remove ", 180)
        count = -1
        while count != (count := sum(text.startswith("remove ") for text in lines())):
            time.sleep(5)
        line = next((text for text in reversed(lines()) if text.startswith("remove ")), "")
        result("error=null" in line and slug in line and f"org.openmanager.{slug}" not in line.partition("programs=")[2], f"{slug} is removed", line)
    log = adb("logcat", "-d")
    (OUT / "logcat.txt").write_text(log)
    # The app keeps its own report of a crash, and then Android's log has none.
    crash = "\n".join(re.findall(r"FATAL EXCEPTION.*\n.*Process: com\.y\.om.*\n.*", log))
    crash += shell("cat /sdcard/OM2/logs/crash_*.log 2> /dev/null")
    result(not crash.strip(), "the app did not crash", crash[:3000])
    sys.exit(failed)


main()
