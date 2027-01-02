# OpenManager Plugins & Themes

Official multi-plugin and multi-theme GitHub repository for **OpenManager** (`.omplugin` and `.omtheme`).

A single GitHub repository can host any number of plugins and themes using one `registry.json` index at the repository root.

## How to add this repository in OpenManager

OpenManager pre-registers this repository by default. To add any community GitHub repository:

1. Open **Tools → Extensions & Themes** in OpenManager.
2. Go to the **Repos** tab and tap **Add GitHub repo**.
3. Paste `owner/repo` or `https://github.com/owner/repo` (or a direct `https://.../registry.json` URL).
4. Browse, review declared permissions, and install with automatic **SHA-256 verification**.

## Included packages

### Plugins (`.omplugin`)
| Package | ID | Description | Permissions |
| --- | --- | --- | --- |
| `dist/run-python-1.5.0.omplugin` | `org.openmanager.run-python` | Adds **Run Python** when opening/managing `.py` files and runs them in the built-in terminal, with the Python of Pip (uv) when it is installed. | `terminal.exec`, `file.read` |
| `dist/text-translator-1.4.0.omplugin` | `org.openmanager.text-translator` | Adds **Translate (Plugin)** to the text editor selection menu. Free by default, or with your own service (DeepL, Google Cloud, Microsoft, LibreTranslate, OpenAI-compatible) from its settings. | `network.https`, `editor.selection` |

### Plugins with a program (OpenManager 3.7.0 or later, 64-bit phones)

They download the official program and add it to the terminal, without root or Termux.

| Package | Commands | Description |
| --- | --- | --- |
| `dist/linux-alpine-1.0.0.omplugin` | `linux`, `bash`, `git`, `ssh`, `scp`, `sftp`, `nano`, `apk` | A small [Alpine Linux](https://alpinelinux.org) with bash, git, ssh and the GNU tools; `apk add` installs thousands more programs. On kernels older than 4.8 (Android 7 and some later phones) git and `apk add` need OpenManager 3.8.12. |
| `dist/linux-ubuntu-1.0.0.omplugin` | `ubuntu` | [Ubuntu](https://ubuntu.com) 26.04 LTS in its smallest official form (Ubuntu Base): a 35 MB download, about 110 MB on the phone, with the real `apt`. It only sees its own folder, `OM2/ubuntu-plugin`, unless the user lets it use all the storage. OpenManager 3.8.12 or later. |
| `dist/pip-uv-1.0.1.omplugin` | `python3`, `pip`, `uv`, `uvx` | Real Python and its packages, with [uv](https://github.com/astral-sh/uv). |
| `dist/opencode-1.0.1.omplugin` | `opencode` | [OpenCode](https://opencode.ai), an open source AI coding agent with free models. |
| `dist/antigravity-1.0.1.omplugin` | `agy` | Google's [Antigravity CLI](https://antigravity.google), its build for Android. |
| `dist/claude-code-1.0.1.omplugin` | `claude` | Anthropic's [Claude Code](https://claude.com/claude-code). |

These need OpenManager 3.8.20. Press and hold a file or folder to use them; each asks what it needs in a dialog.

| Package | Commands | Description |
| --- | --- | --- |
| `dist/ocr-1.0.0.omplugin` | `ocr`, `tesseract` | The text of photos, screenshots and scanned PDFs, or a PDF whose text can be searched, with [Tesseract](https://github.com/tesseract-ocr/tesseract). |
| `dist/documents-1.0.0.omplugin` | `document` | Word, Excel, ODT and RTF to PDF, Word, Excel, web page or text, with [AbiWord](https://www.abisource.com) and [Gnumeric](http://www.gnumeric.org); optionally with [LibreOffice](https://www.libreoffice.org), much bigger, which also reads presentations. |
| `dist/ffmpeg-1.0.0.omplugin` | `mediatool`, `ffmpeg`, `ffprobe` | Converts, compresses and cuts video and sound with [FFmpeg](https://ffmpeg.org). |
| `dist/yt-dlp-1.0.0.omplugin` | `download`, `yt-dlp` | Downloads videos and music with [yt-dlp](https://github.com/yt-dlp/yt-dlp). Only download what is yours or what you have permission for. |
| `dist/il2cpp-dumper-1.0.0.omplugin` | `il2cpp`, `il2cpp-dumper` | The classes, fields and methods of games made with Unity, from the app or from `libil2cpp.so` and `global-metadata.dat`, with [il2cpp-dumper-rs](https://github.com/rodroidmods/il2cpp-dumper-rs) by Rodroid. |
| `dist/r2-decompiler-1.0.0.omplugin` | `r2-decompiler`, `r2om` | The functions, imports and texts of programs and native libraries (`.so`, `.elf`, `.dll`, `.exe`, `.wasm`), and their code in assembly or C, with [radare2](https://github.com/radareorg/radare2) and [r2ghidra](https://github.com/radareorg/r2ghidra). `r2om` answers in JSON. |
| `dist/lua-1.0.0.omplugin` | `lua`, `luac` | [Lua 5.4](https://www.lua.org) built for Android, with [lfs](https://github.com/lunarmodules/luafilesystem), [cjson](https://github.com/openresty/lua-cjson), [lpeg](https://www.inf.puc-rio.br/~roberto/lpeg/) and [linenoise](https://github.com/antirez/linenoise). |

The programs of the first six are in [`programs/`](programs), and `python3 programs/build.py` puts them in their manifests.

### Parts of OpenManager (3.8.20 or later)

Left out of the APK because few people need them. OpenManager offers the download the first time it needs one.

| Package | Description |
| --- | --- |
| `dist/java-tools-1.0.0.omplugin` | JAR to DEX, DEX to JAR and the Java code of `.class` files and apps, with [D8](https://r8.googlesource.com/r8) (BSD-3-Clause), [dex2jar](https://github.com/ThexXTURBOXx/dex2jar) (Apache-2.0), [ASM](https://asm.ow2.io) (BSD-3-Clause) and [CFR](https://github.com/leibnitz27/cfr) (MIT). Android 7 or later. |
| `dist/key-attestation-1.0.0.omplugin` | A screen with what the phone's security chip certifies: bootloader, security level, Verified Boot, certificates up to Google's root and revoked keyboxes. Its source is in [OpenManager](https://github.com/uamo11/OpenManager/tree/main/tools/key-attestation). The idea is that of [Key Attestation](https://github.com/vvb2060/KeyAttestation) (Apache-2.0). Android 7 or later. |
| `dist/mcp-1.0.0.omplugin` | A server of the [Model Context Protocol](https://modelcontextprotocol.io): an AI assistant (Claude Code, OpenCode…) works with the phone using 49 tools of OpenManager: files and archives, apps and backups, the code of APKs, bytes, SQLite, terminal, system and, with root, what an app does seen from the kernel. Off by default, with a key and permissions for each assistant. Its source is in [OpenManager](https://github.com/uamo11/OpenManager/tree/main/tools/mcp). Android 7 or later. |
| `dist/music-1.1.1.omplugin` | YouTube Music with an account or without one: songs, albums, artists and playlists, the quick picks with a button to play them all, a radio of similar songs, automatic downloads without notifications, what was heard kept to be played without a connection, favorites and playlists kept on the phone, the music that is already on it, and lyrics from [LRCLIB](https://lrclib.net). It plays in the player of OpenManager 3.8.47 or later. How to talk with YouTube Music was learnt from [Prism](https://github.com/Yigder/Prism) (GPL-3.0). Its source is in [OpenManager](https://github.com/uamo11/OpenManager/tree/main/tools/music). Android 7 or later. |
| `dist/localsend-1.1.0.omplugin` | Sends and receives files, folders and texts on the local network, with [LocalSend](https://localsend.org) on the other device: what is chosen in OpenManager, also several folders, what is inside an archive or on a server. Receiving is off by default, each delivery is asked and can need a PIN. It is written from the [protocol of LocalSend](https://github.com/localsend/protocol), without its code. Needs OpenManager 3.8.43 or later. Its source is in [OpenManager](https://github.com/uamo11/OpenManager/tree/main/tools/localsend). Android 7 or later. |

### Plugins with their own screen (OpenManager 3.8.0 or later)

| Package | Description |
| --- | --- |
| `dist/netvex-1.0.3.omplugin` | Checks which proxies work and how fast. The engine of [NetVex](https://github.com/drag-team/netvex-go), built from source in [OpenManager-NetVex](https://github.com/uamo11/OpenManager-NetVex) and locked to outgoing connections. |
| `dist/cloud-1.0.0.omplugin` | Dropbox, OneDrive, Google Drive, MEGA, pCloud, Box, Yandex Disk and the other services of [rclone](https://rclone.org) as folders of the app. OpenManager 3.8.20 or later. |
| `dist/voices-1.0.0.omplugin` | More than 160 voices of [Piper](https://github.com/OHF-Voice/piper1-gpl) without a connection, for the reader and for Android's speech, with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), built from source here (workflow *Voices engine*). OpenManager 3.8.20 or later. |

<img src="plugins/netvex/screenshots/netvex-1-results.png" width="200"> <img src="plugins/netvex/screenshots/netvex-2-start.png" width="200">

### Themes (`.omtheme`)
| Package | ID | Description | Mode |
| --- | --- | --- | --- |
| `dist/cyber-emerald-1.2.0.omtheme` | `org.openmanager.theme.cyber-emerald` | Deep obsidian palette with emerald accents and **17 custom 96×96 RGBA icons** (including `terminal_send`, terminal toolbar, drawer, top toolbar, and bottom bar). | `dark` |

## Screenshots

**Python Runner**

<img src="plugins/run-python/screenshots/run-1-choose.png" width="200"> <img src="plugins/run-python/screenshots/run-2-output.png" width="200"> <img src="plugins/run-python/screenshots/run-3-settings.png" width="200">

**Linux (Alpine)**

<img src="plugins/linux-alpine/screenshots/linux-1-git.png" width="200">

**Linux (Ubuntu)**

<img src="plugins/linux-ubuntu/screenshots/ubuntu-1-git.png" width="200"> <img src="plugins/linux-ubuntu/screenshots/ubuntu-2-folder.png" width="200">

**OpenCode**

<img src="plugins/opencode/screenshots/opencode-2-chat.png" width="200"> <img src="plugins/opencode/screenshots/opencode-1-folder.png" width="200"> <img src="plugins/opencode/screenshots/opencode-3-models.png" width="200">

**Pip (uv), Antigravity and Claude Code**

<img src="plugins/pip-uv/screenshots/pip-1-packages.png" width="200"> <img src="plugins/pip-uv/screenshots/pip-2-run.png" width="200"> <img src="plugins/antigravity/screenshots/antigravity-1-start.png" width="200"> <img src="plugins/claude-code/screenshots/claude-1-start.png" width="200">

**Text Translator**

<img src="plugins/text-translator/screenshots/translate-1-select.png" width="200"> <img src="plugins/text-translator/screenshots/translate-2-result.png" width="200"> <img src="plugins/text-translator/screenshots/translate-3-own-api.png" width="200">

**Cyber Emerald**

<img src="themes/cyber-emerald/screenshots/emerald-1-drawer.png" width="200"> <img src="themes/cyber-emerald/screenshots/emerald-2-terminal.png" width="200">

## Security & Performance

- **Declarative, sandboxed manifests only** — no arbitrary DEX, native `.so`, or reflection code is loaded.
- **Sub-100 ms runtime** — OpenManager pre-indexes installed manifests into a single cached `index.json` and keeps custom theme icons in an in-memory `LruCache`.
- **Verified installs** — strict central-directory ZIP validation (blocks zip-slip, symlinks, zip bombs > 50×, duplicate names), SHA-256 verification, SSRF-blocked HTTPS checks, and automatic POSIX single-quote escaping for shell commands.

## Build & validate

```bash
python3 scripts/build_registry.py
python3 scripts/build_registry.py --check
```

The programs built here from their source are in [`native/`](native) (workflow *Native programs*).

See [SCHEMA.md](SCHEMA.md) for the complete v1 format specification.

## Credits

- Python Runner icon: the [Python logo](https://www.python.org/community/logos/), a trademark of the Python Software Foundation.
- Ubuntu and its logo are trademarks of Canonical Ltd. The plugin downloads Ubuntu Base from ubuntu.com and is not made or endorsed by them.
- Text Translator icon: [Flaticon](https://www.flaticon.com/) (icon 8462185).
- NetVex is made by [drag-team](https://github.com/drag-team/netvex-go) (Apache-2.0). The plugin packs its engine and is not made or endorsed by them.
- The uv, OpenCode, Antigravity and Claude icons belong to Astral, Anomaly, Google and Anthropic. These plugins are not made or endorsed by them.
- Lua and its logo belong to Lua.org, PUC-Rio. Lua and its libraries have the MIT licence (linenoise, BSD-2-Clause).
- radare2 and r2ghidra are made by [radareorg](https://github.com/radareorg) under the LGPL-3.0, and the decompiler inside r2ghidra is that of [Ghidra](https://github.com/NationalSecurityAgency/ghidra) (Apache-2.0). The release of the engine has the source of everything it is built from. They do not make or endorse this plugin.
- il2cpp-dumper-rs is made by [Rodroid](https://github.com/rodroidmods) under the GPL-3.0. The [release](https://github.com/uamo11/OpenManager-Plugins/releases/tag/il2cpp-8.5.0) has the source that it is built from, with what is changed in it. Unity and its logo are trademarks of Unity Technologies, which does not make or endorse this plugin.
- OM Music is based on [Prism](https://github.com/Yigder/Prism) (GPL-3.0). YouTube and YouTube Music are trademarks of Google LLC. The plugin is not made or endorsed by them.
- LocalSend and its logo belong to [its authors](https://github.com/localsend/localsend); the icon file comes from [selfh.st/icons](https://github.com/selfhst/icons) (CC BY 4.0). The plugin speaks its protocol and is not made or endorsed by them.
