#!/usr/bin/env python3
"""Tests what build.sh leaves, in an Alpine that only has what the plugin installs.

    python3 native/r2/smoke.py OUT      # needs docker

Every answer has to be strict JSON with exactly the fields that OpenManager reads. It also measures the
sizes for sizes.json, the way scripts/measure_sizes.py does it.
"""
import concurrent.futures
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from measure_sizes import BASE_PACKAGES, Container  # noqa: E402

PACKAGES = "libstdc++ jq"
HOME = "/root/.om-r2"
VERSION = "r2om 1.0.0 (radare2 6.2.6 + r2ghidra 6.2.6)"
ADDRESS = re.compile(r"0x[0-9a-f]+")


def strict(text):
    def unique(pairs):
        assert len(dict(pairs)) == len(pairs), "repeated keys"
        return dict(pairs)

    def constant(name):
        raise ValueError(name)
    assert text.endswith("\n") and text.count("\n") == 1, "not one line: " + repr(text[-200:])
    return json.loads(text, object_pairs_hook=unique, parse_constant=constant)


def fields(value, **types):
    assert list(value) == list(types), f"fields {list(value)}, not {list(types)}"
    for key, kind in types.items():
        if kind == "address":
            assert isinstance(value[key], str) and ADDRESS.fullmatch(value[key]), f"{key}: {value[key]!r}"
        else:
            assert type(value[key]) is kind, f"{key}: {value[key]!r}"


class Program:
    def __init__(self, container):
        self.container = container

    def raw(self, *arguments):
        done = subprocess.run(["docker", "exec", self.container.id, f"{HOME}/bin/r2om", *arguments], capture_output=True, timeout=600)
        return done.returncode, done.stdout.decode("utf-8", "strict"), done.stderr.decode("utf-8", "replace")

    def __call__(self, *arguments):
        status, text, errors = self.raw(*arguments)
        answer = strict(text)
        assert status == 0 and answer["ok"] is True and not errors, f"{arguments}: {status} {text[:600]} {errors[:600]}"
        return answer

    def fails(self, *arguments):
        status, text, _ = self.raw(*arguments)
        answer = strict(text)
        fields(answer, ok=bool, error=str)
        assert status != 0 and answer["ok"] is False and answer["error"], f"{arguments}: {status} {text}"
        return answer["error"]


def check(r2om, file, arch, bits, kind, decompiles=True, names=True):
    info = r2om("info", file)
    fields(info, ok=bool, file=str, arch=str, bits=int, format=str, endian=str, entry="address", sections=list, imports=list, exports=list)
    assert (info["file"], info["arch"], info["bits"], info["format"], info["endian"]) == (file, arch, bits, kind, "little"), str(info)[:400]
    for section in info["sections"]:
        fields(section, name=str, vaddr="address", size=int, perm=str)
        assert re.fullmatch("[r-][w-][x-]", section["perm"])
    for item in info["imports"]:
        fields(item, name=str, plt="address")
    for item in info["exports"]:
        fields(item, name=str, vaddr="address", size=int)
    assert info["sections"]
    assert len({(item["name"], item["vaddr"]) for item in info["exports"]}) == len(info["exports"]), info["exports"]

    functions = r2om("functions", file)
    fields(functions, ok=bool, total=int, functions=list)
    for item in functions["functions"]:
        fields(item, name=str, addr="address", size=int)
    assert functions["total"] == len(functions["functions"]) > 0
    limited = r2om("functions", file, "--limit", "1")
    assert limited["total"] == functions["total"] and len(limited["functions"]) == 1
    if not names:
        where = max(functions["functions"], key=lambda item: item["size"])["addr"]
    else:
        assert {"om_add", "om_sum"} <= {item["name"] for item in info["exports"]}, info["exports"]
        exports = {item["name"]: item["vaddr"] for item in info["exports"]}
        found = r2om("functions", file, "--filter", "OM_SUM")
        assert found["total"] == 1 and found["functions"][0]["addr"] == exports["om_sum"], found
        assert any(item["addr"] == exports["om_add"] and "om_add" in item["name"] for item in functions["functions"]), functions
        if kind.startswith("elf"):
            assert all(item["size"] for item in info["exports"]), info["exports"]
            assert [item["name"] for item in info["imports"] if item["plt"] != "0x0"] == ["puts"], info["imports"]
        where = "om_sum"

    strings = r2om("strings", file, "--filter", "openmanager")
    fields(strings, ok=bool, total=int, strings=list)
    assert strings["total"] >= 1, strings
    fields(strings["strings"][0], vaddr="address", paddr="address", section=str, string=str)
    assert "Hello from OpenManager" in strings["strings"][0]["string"]

    disasm = r2om("disasm", file, where)
    fields(disasm, ok=bool, addr="address", name=str, asm=str)
    assert disasm["asm"].count("\n") > 5 and "\x1b" not in disasm["asm"], disasm
    short = r2om("disasm", file, disasm["addr"], "--lines", "3")
    assert short["addr"] == disasm["addr"] and len(short["asm"]) < len(disasm["asm"])

    references = r2om("xrefs", file, "om_add" if names else where)
    fields(references, **{"ok": bool, "addr": "address", "to": list, "from": list})
    for item in references["to"]:
        fields(item, **{"from": "address", "func": str, "type": str})
    for item in references["from"]:
        fields(item, to="address", func=str, type=str)
    if names:
        assert disasm["addr"] == exports["om_sum"]
        assert any(item["type"] == "call" and "om_sum" in item["func"] for item in references["to"]), references
        calls = r2om("xrefs", file, "om_sum")["from"]
        assert any(item["to"] == exports["om_add"] for item in calls), calls

    code = None
    if decompiles:
        result = r2om("decompile", file, where)
        fields(result, ok=bool, addr="address", name=str, c=str)
        code = result["c"]
        assert "return" in code and "{" in code and ("while" in code or "for" in code or "do" in code) and "\x1b" not in code and code[0] != "\n", code
        assert r2om("decompile", file, result["addr"])["c"] == code
        assert "* 3" in r2om("decompile", file, "om_add")["c"]
        assert "om_add" in code and "entry0" not in code, code
    print(f"✓ {file}: {arch} {bits} {kind}, {functions['total']} functions, {len(info['imports'])} imports, {len(info['exports'])} exports", flush=True)
    return code


def dex(folder):
    """A .dex with the tools of Android, which only some machines have."""
    tools = sorted(pathlib.Path("/usr/local/lib/android/sdk/build-tools").glob("*/d8"))
    if not tools or not shutil.which("javac"):
        return None
    with tempfile.TemporaryDirectory() as work:
        source = pathlib.Path(work, "Sample.java")
        source.write_text("""class Sample {
    static int sum(int[] values) { int total = 0; for (int value : values) total += value * 3; return total; }
    static String text() { return "Hello from OpenManager"; }
}""")
        subprocess.run(["javac", "--release", "8", "-Xlint:-options", "-d", work, source], check=True)
        subprocess.run([tools[-1], "--release", "--output", work, pathlib.Path(work, "Sample.class")], check=True)
        shutil.copy(pathlib.Path(work, "classes.dex"), folder / "classes.dex")
    return "/samples/classes.dex"


def main(out):
    samples = out / "work" / "samples"
    archive, = out.glob("r2om-*.tar.xz")
    has_dex = dex(samples)
    container = Container("alpine:3.25")
    try:
        container.run(f"apk add -q --no-progress {BASE_PACKAGES}")
        network, disk = container.received(), container.files()
        container.run(f"apk add -q --no-progress -U -t .plugin {PACKAGES}")
        network = container.received() - network + archive.stat().st_size
        subprocess.run(["docker", "cp", "-q", archive, f"{container.id}:/tmp/r2om.tar.xz"], check=True)
        # As the plugin does it, with the tar of Alpine.
        container.run(f"mkdir -p {HOME}; tar -xJf /tmp/r2om.tar.xz -C {HOME}; rm /tmp/r2om.tar.xz")
        sizes = {"downloadBytes": network, "installedBytes": container.files() - disk}
        subprocess.run(["docker", "cp", "-q", samples, f"{container.id}:/samples"], check=True)

        r2om = Program(container)
        assert r2om.raw("--version") == (0, VERSION + "\n", ""), r2om.raw("--version")
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            checks = [pool.submit(check, r2om, f"/samples/{name}", *what) for name, *what in (
                ("libaarch64.so", "arm", 64, "elf64"), ("libx86_64.so", "x86", 64, "elf64"), ("libarmv7a.so", "arm", 32, "elf32"), ("libi686.so", "x86", 32, "elf32"),
                ("libhigh.so", "arm", 64, "elf64"), ("sample.dll", "x86", 64, "pe64"), ("sample.wasm", "wasm", 32, "wasm", False, False))]
            # All of them, to see every failure at once.
            failed = [item.exception() for item in checks if item.exception()]
        for error in failed:
            print(f"✗ {type(error).__name__}: {error}")
        assert not failed
        code = checks[0].result()
        exports = r2om("info", "/samples/libhigh.so")["exports"]
        assert all(item["vaddr"].startswith("0x7fedcba9876") for item in exports), exports
        r2om.fails("decompile", "/samples/sample.wasm", r2om("functions", "/samples/sample.wasm")["functions"][0]["addr"])
        if has_dex:
            info = r2om("info", has_dex)
            assert info["arch"] == "dalvik", info
            found = r2om("functions", has_dex, "--filter", "sum")["functions"]
            text = r2om("decompile", has_dex, found[0]["addr"])["c"]
            assert "return" in text, text
            print("✓ classes.dex\n" + text)

        # The actions of the plugin, with the script that its manifest installs.
        install = json.loads((ROOT / "plugins/r2-decompiler/manifest.json").read_text(encoding="utf-8"))["tool"]["install"]
        assert hashlib.sha256(archive.read_bytes()).hexdigest() in install, "the plugin has the checksum of another build: put this one in programs/build.py"
        container.run(install[install.index("mkdir -p /root/.local/bin\n"):])
        for arguments, result, texts in (
                (("report", "libaarch64.so", "", ""), "libaarch64.so (report).txt", ("om_sum", "== Imports (1) ==", "Hello from OpenManager")),
                (("decompile", "libaarch64.so", "om_sum"), "libaarch64.so - *om_sum.c", ("return", "om_add")),
                (("disasm", "sample.wasm", r2om("functions", "/samples/sample.wasm")["functions"][-1]["addr"]), "sample.wasm - *.asm", ("0x",))):
            container.run(f"mkdir -p /actions; cp /samples/{arguments[1]} /actions/; r2-decompiler {arguments[0]} /actions/{arguments[1]} " + " ".join(f"'{a}'" for a in arguments[2:])
                          + "".join(f"; grep -qF '{text}' /actions/{result.replace(' ', chr(92) + ' ').replace('(', chr(92) + '(').replace(')', chr(92) + ')')}" for text in texts), {"LANGUAGE": "es_ES"})
        container.run("! LANGUAGE=es_ES r2-decompiler decompile /actions/libaarch64.so nothing 2> /tmp/error; grep -q '^✗ There is no function' /tmp/error; rm -r /actions")
        print("✓ the actions of the plugin")

        # Nothing of what is written is run, and every error is an answer.
        container.run("cp /samples/libaarch64.so '/samples/a;!touch pwned `touch pwned`.so'; echo text > /samples/text.so; "
                      "head -c 900 /samples/libaarch64.so > /samples/cut.so; : > /samples/empty.so")
        r2om("info", "/samples/a;!touch pwned `touch pwned`.so")
        file = "/samples/libaarch64.so"
        names = ("!touch /tmp/pwned", ";!touch /tmp/pwned", "om_sum;!touch /tmp/pwned", "`!touch /tmp/pwned`", "om_sum\n!touch /tmp/pwned", "$(touch /tmp/pwned)",
                 "om_sum | touch /tmp/pwned", "om_sum > /tmp/pwned", "0x10;!touch /tmp/pwned", "0x", "0x1ffffffffffffffff", "0xffffffffffffffff", "nothing", "", "-1", "fcn.zz")
        wrong = [(command, file, name) for name in names for command in ("disasm", "decompile", "xrefs")]
        wrong += [(), ("info",), ("other", file), ("info", "/samples/none.so"), ("info", "/samples"), ("info", "exec:///bin/ls"), ("info", "malloc://512"),
                  ("info", "/samples/text.so"), ("info", "/samples/empty.so"), ("functions", file, "--limit", "x"), ("functions", file, "--limit"),
                  ("disasm", file, "om_sum", "--lines", "0"), ("info", file, "a", "b", "c")]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda arguments: r2om.fails(*arguments), wrong))
        # It can be read or not, but it answers.
        strict(r2om.raw("functions", "/samples/cut.so")[1])
        container.run("! find / -xdev -name '*pwned' | grep -v '^/samples/a;'")
        print("✓ names, files and arguments that are not valid")
    finally:
        container.close()
    print("\n--- om_sum of libaarch64.so ---\n" + code)
    print("sizes.json: " + json.dumps(sizes))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]).resolve())
