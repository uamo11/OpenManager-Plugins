#!/usr/bin/env python3
"""Validate, package and index every plugin and theme in this repository.

Usage:
    python3 scripts/build_registry.py           # build dist/ and registry.json
    python3 scripts/build_registry.py --check   # verify they are up to date

Only the Python standard library is needed.
"""

import argparse
import hashlib
import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
REGISTRY = ROOT / "registry.json"

HOMEPAGE = "https://github.com/uamo11/OpenManager-Plugins"
RAW_BASE = "https://raw.githubusercontent.com/uamo11/OpenManager-Plugins/main/"
DOWNLOAD_BASE = RAW_BASE + "dist/"
SCHEMA_VERSION = 1
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
ICON_SIZE = 96
# icon.png is shown bigger in the store: up to 54 dp, 216 px on the densest phones.
STORE_ICON_SIZES = range(96, 513)

ID_RE = re.compile(r"[a-z][a-z0-9]*(\.[a-z0-9]+(-[a-z0-9]+)*)+")
VERSION_RE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
SLUG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
NAME_RE = re.compile(r"[a-z][a-z0-9_]*")
EXTENSION_RE = re.compile(r"[a-z0-9]+")
COLOR_RE = re.compile(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")
LANG_RE = re.compile(r"[a-z]{2,3}(-[A-Za-z]{2,4})?")
PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_.]+)\}")
SETTING_KEY_RE = re.compile(r"[a-z0-9_]{1,40}")

PERMISSIONS = {"terminal.exec", "file.read", "network.https", "editor.selection"}
ACTION_TYPES = {"file_action", "editor_selection", "folder_action"}
RUNNER_PERMISSION = {"terminal_command": "terminal.exec", "http_translate": "network.https"}
PLACEHOLDERS = {"path", "dir", "name", "stem", "ext"}
SETTING_TYPES = {"string", "bool", "select", "int", "folder"}
# What an action asks before running.
INPUT_TYPES = {"string", "bool", "select", "int", "link", "file"}
# Its own screens in the app: what the tool must be, and what it can be allowed.
LOCKED = {"proxy_check", "voices"}
SCREENS = {"proxy_check": "android", "voices": "android", "cloud": "linux"}
COMMAND_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")
# What each program downloads and takes up, by phone: scripts/measure_sizes.py.
SIZES = json.loads((ROOT / "sizes.json").read_text(encoding="utf-8"))
# Code the app itself runs: each version of OpenManager has the SHA-256 of the one it accepts.
CODES = {"java_tools", "key_attestation", "localsend", "mcp", "music"}
CODE_FILE = "code.jar"
TOOL_KEYS = {"runtime", "commands", "abis", "downloadMb"}
OPTIONAL_TOOL_KEYS = {"packages", "install", "files", "release", "version", "env", "packageManager", "ui", "images", "folder"}

COMMON_KEYS = {"format", "schemaVersion", "id", "name", "version", "author", "description"}
OPTIONAL_PLUGIN_KEYS = {"category", "icon", "screenshots", "settings", "tool", "translations", "minVersionCode", "credit", "code"}
OPTIONAL_THEME_KEYS = {"category", "screenshots", "translations"}
COLOR_KEYS = {
    "accent", "toolbarBg", "appBarBg", "activePanelBg", "inactivePanelBg", "paneDivider",
    "bottomBarBg", "drawerBg", "drawerHeaderBg", "drawerCircleBg", "dialogBg", "cardBg",
    "screenBg", "textPrimary", "filePrimaryText", "textSecondary", "iconTint",
    "drawerIconTint", "dividerLineColor",
}
ICON_SLOTS = {
    "terminal_send", "terminal_stop", "terminal_audit", "terminal_copy", "terminal_more",
    "nav_about", "nav_exit", "nav_terminal", "nav_editor", "nav_apps", "nav_settings",
    "toolbar_back", "toolbar_menu", "toolbar_more",
    "bottom_home", "bottom_add", "bottom_swap",
}


class ManifestError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ManifestError(message)


def matches(regex, value):
    return isinstance(value, str) and regex.fullmatch(value) is not None


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def check_keys(obj, expected, where, optional=frozenset()):
    require(isinstance(obj, dict), f"{where} must be an object")
    missing = expected - obj.keys()
    unknown = obj.keys() - expected - optional
    require(not missing, f"{where}: missing {sorted(missing)}")
    require(not unknown, f"{where}: unknown {sorted(unknown)}")


def check_settings(settings, where="settings", types=SETTING_TYPES):
    require(isinstance(settings, list) and len(settings) <= 24, f"{where} must be a list (<= 24)")
    seen = set()
    for index, setting in enumerate(settings):
        s_where = f"{where}[{index}]"
        check_keys(setting, {"key", "title", "type"}, s_where, {"defaultValue", "options", "description", "optionsCommand", "reinstall"})
        require(matches(SETTING_KEY_RE, setting["key"]), f"{s_where}: invalid key")
        require(setting["key"] not in seen, f"{s_where}: duplicate key {setting['key']!r}")
        seen.add(setting["key"])
        require(is_text(setting["title"]), f"{s_where}: title must be non-empty")
        require(len(setting["title"]) <= 80 and len(setting.get("description", "")) <= 300, f"{s_where}: too long")
        require(setting["type"] in types, f"{s_where}: invalid type {setting['type']!r}")
        if setting["type"] == "select":
            opts = setting.get("options")
            require(isinstance(opts, list) and opts and all(is_text(o) for o in opts),
                    f"{s_where}: select requires non-empty options list")
    return seen


def check_screenshots(screenshots, where="screenshots"):
    require(isinstance(screenshots, list) and len(screenshots) <= 8, f"{where} must be a list (<= 8)")
    for shot in screenshots:
        require(is_text(shot), f"{where}: URL must be non-empty")
        url = urlsplit(shot)
        require(url.scheme == "https" and url.hostname and "@" not in url.netloc,
                f"{where}: must be an https:// URL without credentials: {shot!r}")
        if shot.startswith(RAW_BASE):
            require((ROOT / shot[len(RAW_BASE):]).is_file(), f"{where}: not in the repository: {shot!r}")


def check_tool(tool, permissions):
    """The app checks it again, more strictly: OmPackageSecurity.validateTool."""
    check_keys(tool, TOOL_KEYS, "tool", OPTIONAL_TOOL_KEYS)
    require(tool["runtime"] in ("linux", "system", "android"), "tool: runtime must be linux, system or android")
    if "ui" in tool:
        require(SCREENS.get(tool["ui"]) == tool["runtime"], "tool: unknown ui")
        require(tool["ui"] != "cloud" or "rclone" in tool["commands"], "tool: the screen of the cloud runs rclone")
    if tool.get("ui") in LOCKED:
        require(permissions == ["network.https"], "tool: with its own screen it can only have network.https")
    else:
        require({"terminal.exec", "network.https"} <= set(permissions), "tool: needs terminal.exec and network.https")
    require(tool["commands"] and all(matches(COMMAND_RE, name) for name in tool["commands"]), "tool: invalid commands")
    if tool["runtime"] == "system":
        require(matches(SLUG_RE, tool.get("folder")), "tool: a system needs the name of its folder")
        require(set(tool.get("images", {})) == set(tool["abis"]), "tool: a system needs an image for each of its abis")
        for image in tool["images"].values():
            check_keys(image, {"url", "sha256"}, "tool.images")
            require(image["url"].startswith("https://") and matches(SHA256_RE, image["sha256"]), "tool: invalid image")
        require(not tool.get("packages") and not tool.get("files"), "tool: a system has no packages or files")
    else:
        require("images" not in tool and "folder" not in tool, "tool: only a system has images and a folder")
    if tool["runtime"] != "android":
        require(is_text(tool.get("install")), "tool: install must be a script")
        # Older versions of the app accept half of this.
        require(len(tool["install"]) <= 16000, "tool: install is too long")
        require(all(p.startswith("/") for p in tool["commands"].values()), "tool: programs must be absolute paths")
    else:
        require(str(tool.get("release", "")).startswith("https://"), "tool: release must be an https:// URL")
    for path in tool.get("files", []):
        require(path.startswith("/root/") and len(path) > 6 and ".." not in path.split("/"), f"tool: cannot delete {path!r}")


def translatable(manifest):
    """The texts of a plugin that can be in other languages: see SCHEMA.md."""
    keys, settings = {"description"}, list(manifest.get("settings", []))
    for action in manifest.get("actions", []):
        keys.add(f"action.{action['id']}")
        settings += action.get("inputs", [])
    for setting in settings:
        keys |= {f"setting.{setting['key']}", f"setting.{setting['key']}.description"}
        keys |= {f"option.{setting['key']}.{option}" for option in setting.get("options", [])}
    return keys


def check_translations(translations, manifest):
    allowed = translatable(manifest)
    for language, texts in translations.items():
        require(matches(LANG_RE, language), f"translations: invalid language {language!r}")
        check_keys(texts, set(), f"translations.{language}", allowed)
        for key, text in texts.items():
            limit = 2000 if key == "description" else 300 if key.endswith(".description") else 80
            require(is_text(text) and len(text) <= limit, f"translations.{language}.{key}: empty or too long")


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate keys in manifest.json")
    return obj


def check_icon(folder, relative, sizes=(ICON_SIZE,)):
    require(is_text(relative), "icon path must be a non-empty string")
    require(not relative.startswith("/") and "\\" not in relative and ":" not in relative
            and all(part not in ("", ".", "..") for part in relative.split("/")),
            f"unsafe icon path: {relative!r}")
    path = folder / relative
    require(path.is_file(), f"icon not found: {relative}")
    data = path.read_bytes()
    require(data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR" and len(data) > 33,
            f"not a PNG file: {relative}")
    width, height, depth, color_type = struct.unpack(">IIBB", data[16:26])
    require(width == height and width in sizes and (depth, color_type) == (8, 6),
            f"icon must be a square 8-bit RGBA PNG of {min(sizes)} to {max(sizes)} px: {relative}")


def check_common(manifest, fmt):
    require(manifest["format"] == fmt, f"format must be {fmt!r}")
    require(type(manifest["schemaVersion"]) is int and manifest["schemaVersion"] == SCHEMA_VERSION,
            f"schemaVersion must be {SCHEMA_VERSION}")
    require(matches(ID_RE, manifest["id"]), f"invalid id: {manifest['id']!r}")
    require(matches(VERSION_RE, manifest["version"]), "version must look like 1.2.3")
    for key in ("name", "author", "description"):
        require(is_text(manifest[key]), f"{key} must be a non-empty string")


def check_runner(runner, permissions, where, setting_keys=frozenset(), input_keys=frozenset()):
    require(isinstance(runner, dict), f"{where}: runner must be an object")
    kind = runner.get("kind")
    require(isinstance(kind, str) and kind in RUNNER_PERMISSION,
            f"{where}: runner kind not allowed: {kind!r}")
    require(RUNNER_PERMISSION[kind] in permissions,
            f"{where}: {kind} requires permission {RUNNER_PERMISSION[kind]}")
    if kind == "terminal_command":
        check_keys(runner, {"kind", "commandTemplate", "cwd"}, f"{where}.runner")
        allowed_placeholders = PLACEHOLDERS | {f"setting.{k}" for k in setting_keys} | {f"input.{k}" for k in input_keys}
        for key in ("commandTemplate", "cwd"):
            require(is_text(runner[key]), f"{where}: {key} must be a non-empty string")
            unknown = set(PLACEHOLDER_RE.findall(runner[key])) - allowed_placeholders
            require(not unknown, f"{where}: unknown placeholders in {key}: {sorted(unknown)}")
        require(".." not in runner["cwd"].split("/"), f"{where}: cwd must not contain '..'")
    else:
        check_keys(runner, {"kind", "endpoint", "defaultTargetLang", "timeoutMs"},
                   f"{where}.runner")
        require(is_text(runner["endpoint"]), f"{where}: endpoint must be a string")
        url = urlsplit(runner["endpoint"])
        require(url.scheme == "https" and url.hostname and "@" not in url.netloc,
                f"{where}: endpoint must be an https:// URL without credentials")
        require(matches(LANG_RE, runner["defaultTargetLang"]),
                f"{where}: invalid defaultTargetLang")
        timeout = runner["timeoutMs"]
        require(type(timeout) is int and 1000 <= timeout <= 30000,
                f"{where}: timeoutMs must be between 1000 and 30000")


def check_plugin(folder, manifest):
    check_keys(manifest, COMMON_KEYS | {"permissions", "actions"}, "manifest", OPTIONAL_PLUGIN_KEYS)
    check_common(manifest, "omplugin")
    setting_keys = check_settings(manifest.get("settings", []))
    if "screenshots" in manifest:
        check_screenshots(manifest["screenshots"])
    if "credit" in manifest:
        credit = manifest["credit"]
        require(isinstance(credit, dict), "credit must be an object")
        check_keys(credit, {"name", "author", "url"}, "credit", {"license"})
        for key in credit.keys() - {"url"}:
            require(is_text(credit[key]) and len(credit[key]) <= 60, f"credit.{key} must be text (<= 60 chars)")
        require(is_text(credit["url"]) and urlsplit(credit["url"]).scheme == "https"
                and urlsplit(credit["url"]).hostname and "@" not in credit["url"],
                "credit.url must be an https:// address")
    if "category" in manifest:
        require(is_text(manifest["category"]) and len(manifest["category"]) <= 32,
                "category must be a non-empty string (<= 32 chars)")
    permissions = manifest["permissions"]
    require(isinstance(permissions, list) and all(isinstance(p, str) for p in permissions),
            "permissions must be a list of strings")
    require(len(set(permissions)) == len(permissions), "duplicate permissions")
    unknown = set(permissions) - PERMISSIONS
    require(not unknown, f"permissions not allowed: {sorted(unknown)}")

    actions = manifest["actions"]
    screen = manifest["tool"].get("ui") if isinstance(manifest.get("tool"), dict) else None
    has_screen = screen is not None
    has_code = "code" in manifest
    require(isinstance(actions, list) and bool(actions) != (has_screen or has_code),
            "actions must be a non-empty list, or empty with a screen or with code")
    minimum = manifest.get("minVersionCode", 0)
    require(type(minimum) is int and minimum >= 0, "minVersionCode must be a number")
    if has_code:
        require(manifest["code"] in CODES, f"unknown code {manifest['code']!r}")
        require("tool" not in manifest and not permissions, "a plugin with code has no tool or permissions")
        require(minimum > 0, "a plugin with code needs the minVersionCode that accepts it")
        require((folder / CODE_FILE).is_file(), f"{CODE_FILE} is missing")
    seen = set()
    for index, action in enumerate(actions):
        where = f"actions[{index}]"
        require(isinstance(action, dict), f"{where} must be an object")
        kind = action.get("type")
        require(isinstance(kind, str) and kind in ACTION_TYPES,
                f"{where}: type not allowed: {kind!r}")
        keys = {"id", "type", "title", "icon", "runner"}
        if kind == "file_action":
            keys.add("extensions")
        check_keys(action, keys, where, {"inputs", "menuOnly"})
        # The versions before 3.8.20 would run the command without asking.
        require(minimum >= 259 or not action.keys() & {"inputs", "menuOnly"}, f"{where}: inputs and menuOnly need minVersionCode 259")
        require(matches(NAME_RE, action["id"]), f"{where}: invalid id")
        require(action["id"] not in seen, f"{where}: duplicate id {action['id']!r}")
        seen.add(action["id"])
        require(is_text(action["title"]), f"{where}: title must be a non-empty string")
        require(matches(NAME_RE, action["icon"]), f"{where}: icon must be a built-in icon name")
        if kind == "file_action":
            extensions = action["extensions"]
            require(isinstance(extensions, list) and extensions
                    and all(matches(EXTENSION_RE, e) for e in extensions),
                    f"{where}: extensions must be lowercase and without a dot")
            require("file.read" in permissions, f"{where}: file_action requires file.read")
        elif kind == "folder_action":
            require("file.read" in permissions, f"{where}: folder_action requires file.read")
        else:
            require("editor.selection" in permissions,
                    f"{where}: editor_selection requires editor.selection")
        input_keys = check_settings(action.get("inputs", []), f"{where}.inputs", INPUT_TYPES)
        require(not input_keys or action["runner"].get("kind") == "terminal_command", f"{where}: only a terminal_command has inputs")
        check_runner(action["runner"], permissions, where, setting_keys, input_keys)

    if "tool" in manifest:
        check_tool(manifest["tool"], permissions)
        if manifest["tool"]["runtime"] == "system":
            require(any(s["key"] == "all_storage" and s["type"] == "bool" and s.get("defaultValue") == "false"
                        for s in manifest.get("settings", [])), "a system needs the setting all_storage, off by default")
    check_translations(manifest.get("translations", {}), manifest)
    icon_rel = manifest.get("icon", "icon.png")
    check_icon(folder, icon_rel, STORE_ICON_SIZES)
    return {icon_rel, CODE_FILE} if has_code else {icon_rel}


def check_theme(folder, manifest):
    check_keys(manifest, COMMON_KEYS | {"mode", "colors", "icons"}, "manifest", OPTIONAL_THEME_KEYS)
    check_common(manifest, "omtheme")
    if "screenshots" in manifest:
        check_screenshots(manifest["screenshots"])
    require(manifest["mode"] in ("dark", "light"), "mode must be 'dark' or 'light'")
    check_keys(manifest["colors"], COLOR_KEYS, "colors")
    for key, value in manifest["colors"].items():
        require(matches(COLOR_RE, value), f"colors.{key}: expected #RRGGBB or #AARRGGBB")
    check_keys(manifest["icons"], ICON_SLOTS, "icons")
    assets = set(manifest["icons"].values())
    for relative in assets:
        check_icon(folder, relative)
    if (folder / "icon.png").is_file():
        check_icon(folder, "icon.png", STORE_ICON_SIZES)
        assets.add("icon.png")
    return assets


KINDS = (
    ("plugins", "plugin", ".omplugin", check_plugin),
    ("themes", "theme", ".omtheme", check_theme),
)


def package_files(folder, assets):
    """Return the files to ship, rejecting anything the manifest does not use."""
    found = {}
    for path in folder.rglob("*"):
        relative = path.relative_to(folder)
        require(not path.is_symlink(), f"symlinks are not allowed: {relative}")
        # Screenshots are downloaded when the details are opened, not installed.
        if relative.parts[0] == "screenshots":
            continue
        # The versions that OM Music says it is, which it reads from here when YouTube no longer takes its own.
        if relative.as_posix() == "clients.json":
            continue
        if path.is_file() and not any(part.startswith(".") for part in relative.parts):
            found[relative.as_posix()] = path
    extra = found.keys() - assets - {"manifest.json", "preview.png"}
    require(not extra, f"files not referenced by the manifest: {sorted(extra)}")
    return {k: v for k, v in found.items() if k != "preview.png"}


def build_zip(files):
    """Build byte-for-byte reproducible ZIP data.

    Entries are stored, not deflated: deflate output varies between zlib
    versions, and the PNGs are already compressed.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, ZIP_TIMESTAMP)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name].read_bytes())
    return buffer.getvalue()


def build_all():
    """Return (packages by filename, registry), or raise with every error found."""
    packages, errors, seen_ids = {}, [], set()
    registry = {
        "schemaVersion": SCHEMA_VERSION,
        "name": "OpenManager Plugins",
        "description": "Official plugins (.omplugin) and themes (.omtheme) for OpenManager",
        "homepage": HOMEPAGE,
        "items": [],
        # Plugins that bring a program or code. Apart, so OpenManager before 3.7.0, which cannot install
        # them, does not offer them.
        "tools": [],
    }
    for directory, item_type, suffix, check in KINDS:
        fmt = "omplugin" if item_type == "plugin" else "omtheme"
        for manifest_path in sorted((ROOT / directory).glob("*/manifest.json")):
            folder = manifest_path.parent
            try:
                require(matches(SLUG_RE, folder.name), "folder name must be kebab-case")
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"),
                                      object_pairs_hook=unique_object)
                assets = check(folder, manifest)
                require(manifest["id"] not in seen_ids, f"duplicate id: {manifest['id']}")
                data = build_zip(package_files(folder, assets))
            except (ManifestError, ValueError, OSError) as error:
                errors.append(f"{directory}/{folder.name}: {error}")
                continue
            seen_ids.add(manifest["id"])
            filename = f"{folder.name}-{manifest['version']}{suffix}"
            packages[filename] = data
            entry = {
                "format": fmt,
                "id": manifest["id"],
                "name": manifest["name"],
                "version": manifest["version"],
                "author": manifest["author"],
                "description": manifest["description"],
                "downloadUrl": DOWNLOAD_BASE + filename,
                "sha256": hashlib.sha256(data).hexdigest(),
                "sizeBytes": len(data),
                "permissions": manifest["permissions"] if item_type == "plugin" else [],
                "tags": [item_type, manifest["mode"]] if item_type == "theme" else [item_type, folder.name],
            }
            if manifest.get("category"):
                entry["category"] = manifest["category"]
            elif item_type == "theme":
                entry["category"] = "Themes"
            icon_rel = manifest.get("icon", "icon.png") if item_type == "plugin" else "icon.png"
            if (folder / icon_rel).is_file():
                # Up to 3.6.22 the app kept an image forever: a new icon needs a new address.
                digest = hashlib.sha256((folder / icon_rel).read_bytes()).hexdigest()[:8]
                entry["iconUrl"] = f"{RAW_BASE}{directory}/{folder.name}/{icon_rel}?v={digest}"
            shots = list(manifest.get("screenshots", []))
            if not shots and (folder / "preview.png").is_file():
                shots = [f"{RAW_BASE}{directory}/{folder.name}/preview.png"]
            if shots:
                entry["screenshots"] = shots
            if manifest.get("settings"):
                entry["settings"] = manifest["settings"]
            if manifest.get("translations"):
                # The catalog only shows the description.
                entry["translations"] = {language: {"description": texts["description"]}
                                         for language, texts in manifest["translations"].items() if "description" in texts}
            if manifest.get("credit"):
                entry["credit"] = manifest["credit"]
            if manifest.get("minVersionCode"):
                entry["minVersionCode"] = manifest["minVersionCode"]
            if manifest.get("tool"):
                entry["abis"] = manifest["tool"]["abis"]
                entry["runtime"] = manifest["tool"]["runtime"]
                sizes = SIZES.get(manifest["id"], {})
                require(set(sizes) == set(entry["abis"]), "its program is not in sizes.json: run scripts/measure_sizes.py")
                entry["programSizes"] = sizes
            registry["tools" if manifest.get("tool") or manifest.get("code") else "items"].append(entry)
    if errors:
        raise ManifestError("\n".join(errors))
    return packages, registry


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="verify dist/ and registry.json without writing anything")
    args = parser.parse_args()

    try:
        packages, registry = build_all()
    except ManifestError as error:
        print(error, file=sys.stderr)
        return 1

    outputs = {DIST / name: data for name, data in packages.items()}
    outputs[REGISTRY] = (json.dumps(registry, indent=2, ensure_ascii=False) + "\n").encode()

    if args.check:
        stale = [path.relative_to(ROOT).as_posix() for path, data in outputs.items()
                 if not path.is_file() or path.read_bytes() != data]
        if stale:
            print("out of date: " + ", ".join(stale), file=sys.stderr)
            return 1
    else:
        DIST.mkdir(exist_ok=True)
        for path, data in outputs.items():
            path.write_bytes(data)

    for entry in registry["items"] + registry["tools"]:
        filename = entry["downloadUrl"].rsplit("/", 1)[1]
        print(f"{entry['sha256']}  {entry['sizeBytes']:>6}  {filename}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
