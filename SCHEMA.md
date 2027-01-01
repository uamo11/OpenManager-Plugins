# OpenManager Extension Schema (v1)

## 1. Repository Index (`registry.json`)

Place `registry.json` at the root of your GitHub repository (`main` or `master` branch):

```json
{
  "schemaVersion": 1,
  "name": "My OpenManager Repo",
  "description": "Community plugins and themes",
  "homepage": "https://github.com/owner/repo",
  "items": [
    {
      "format": "omplugin",
      "id": "com.example.my-plugin",
      "name": "My Plugin",
      "version": "1.0.0",
      "author": "yourname",
      "description": "What this plugin does",
      "downloadUrl": "https://raw.githubusercontent.com/owner/repo/main/dist/my-plugin-1.0.0.omplugin",
      "sha256": "<64 lowercase hex chars>",
      "sizeBytes": 2156,
      "permissions": ["terminal.exec", "file.read"],
      "tags": ["plugin"]
    }
  ]
}
```

## 2. Plugin Package (`.omplugin`)

A ZIP archive (max 8 MB unpacked, 4 MB before OpenManager 3.8.20; max 64 entries) containing `manifest.json` (and optional `icon.png`).

- **`icon.png`**: square RGBA PNG of 96 to 512 px (288 recommended). It may have no background: the store adds one that contrasts.
- **`screenshots`**: up to 8 `https://` images, shown whole in the details; phone screenshots work well. In this repository they live in `screenshots/` and are not packed. Use a new file name when an image changes.
- **`version`**: raise it for every change, or installed copies are not offered the update.

- **Allowed permissions**: `terminal.exec`, `file.read`, `editor.selection`, `network.https`, `clipboard.write`
- **Action types**: `file_action`, `editor_selection`, and since OpenManager 3.7.0 `folder_action` (long press on a folder; `{path}` and `{dir}` are the folder)
- **Runner kinds**:
  - `terminal_command`: `commandTemplate` (placeholders `{path}`, `{dir}`, `{name}`, `{stem}`, `{ext}` are automatically POSIX single-quoted — do not wrap them in quotes!), optional `cwd`.
  - `http_translate`: `endpoint` (`https://` only, public host), optional `defaultTargetLang`, optional `timeoutMs` (`1000..10000`).
    Since OpenManager 3.6.23 the settings of every plugin with this runner also let the user choose an own translation service. The app stores its key encrypted; the plugin never sees it.
  - `copy_transformed`: `transform` (`uppercase`, `lowercase`, `trim`, `base64_encode`, `base64_decode`, `url_encode`, `url_decode`, `sha256`).
  - `open_url`: `urlTemplate` (`https://` only, placeholders percent-encoded).
- **`menuOnly`** (`file_action`, since 3.8.20): the action is in the menu of the file, and a tap keeps opening the file as before.
- **`inputs`** (`terminal_command`, since 3.8.20): what the action asks before it runs. They are written as settings (`key`, `title`, `type`, `defaultValue`, `options`), of the types `string`, `bool`, `select`, `int`, `link` (an `http(s)` address, offered from the clipboard) and `file` (chosen with OpenManager's picker). The last two are never kept. The command gets them as `{input.key}`, quoted like the others. The last answers are offered again.

- **Settings** (`settings`): types `string`, `bool`, `select`, `int`, and since 3.7.0 `folder` (chosen with OpenManager's picker). With a `tool`, `optionsCommand` prints one value per line to choose from, and `reinstall: true` installs the program again when the value changes.
- **`minVersionCode`**: the first `versionCode` of OpenManager that can install it. 3.7.0 (243) and later do not offer it before.
- **`credit`** (shown since 3.8.1): whose work the plugin is made with, when that is not its `author`: `{"name": "NetVex", "author": "drag-team", "url": "https://github.com/drag-team/netvex-go", "license": "Apache-2.0"}`. `license` is optional. The store shows it with a link, and with the GitHub icon if it is there.
- **`translations`** (since 3.7.0): `{"es": {"description": "..."}}`. Since 3.8.20 also `action.ID`, `setting.KEY` (of settings and inputs), `setting.KEY.description` and `option.KEY.VALUE`. An option has no text in the manifest, only its value, so its English text goes here too, in `en`. A manifest that uses `inputs` or `menuOnly` needs `minVersionCode` 259 or later.

### Plugins that bring a program (`tool`, since OpenManager 3.7.0)

The program becomes a command of the terminal, without root or Termux. Needs the permissions `terminal.exec` and `network.https`. In `registry.json` these plugins go in the list `tools`, next to `items`, so older versions do not offer them. There they also have `runtime` and `programSizes`: `{"arm64-v8a": {"downloadBytes": 130529652, "installedBytes": 352870066}}`, what the program itself downloads and takes up, without the Alpine it may share. OpenManager 3.8.3 shows them, adding Alpine if it is not installed yet, instead of `sizeBytes`, which is only the package. In this repository they are measured by installing every program: `scripts/measure_sizes.py` (workflow *Measure sizes*) writes `sizes.json`.

| Key | Meaning |
| --- | --- |
| `runtime` | `linux`: runs in OpenManager's Alpine Linux (musl). `system`: another Linux of its own, from `images` (since 3.8.12). `android`: a program built for Android (Bionic), run directly. |
| `commands` | Name in the terminal → program: an absolute path in Linux, or the file's name in the Android package. |
| `abis` | Phones it works on: `arm64-v8a`, `x86_64`. |
| `downloadMb` | Approximate download, shown before starting. |
| `packages` | `linux`: Alpine packages it needs. |
| `images` | `system`: for each of `abis`, the `url` of its file system (a `.tar.gz` from its official site) and its `sha256`. |
| `folder` | `system`: the name of its folder in `OM2`, the only part of the storage it sees. The user is asked once whether it may use the rest; the plugin must have the `bool` setting `all_storage`, off by default, to change it later. |
| `install` | `linux` and `system`: shell script that installs it, and updates it when run again. Settings arrive as `$SETTING_KEY`, and since 3.8.20 the language of the phone as `$LANGUAGE` (`es_ES`). Up to 16,000 characters (4,000 before 3.8.20). Packages that depend on a setting are added with `apk add -t "$EXTRA_GROUP" ...`, so they are removed with the plugin. |
| `files` | `linux`: what is deleted when it is removed; only below `/root/`. |
| `release` | `android`: address of a JSON with `version`, `url` (a `.tar.gz`) and `sha512`. `{abi}` is replaced by the phone's (since 3.8.0). |
| `version` | Command that prints the version. |
| `env` | Variables of the program. |
| `packageManager` | `uv`: adds a screen to manage Python packages. |
| `ui` | Since 3.8.0. `proxy_check`: a screen of OpenManager instead of the terminal. The program is not a command, the plugin has no `actions` and its only permission is `network.https`: it runs behind a kernel filter that only leaves it outgoing TCP connections. Since 3.8.20 also `cloud` (accounts of rclone, shown as folders of the app) and `voices` (voices for the reader and for Android's speech). |

Since 3.8.20 the fonts of the phone are in `/system/fonts` of the Linux of every plugin.

The plugins whose program is a script are written in [`programs/`](programs): `python3 programs/build.py` puts each script and its texts in the `manifest.json`.

Settings with the keys `all_storage`, `start_dir`, `model`, `continue_last`, `auto_approve` and `extra_args` are shown in the language of the phone. `start_dir` is where the program opens.

### Plugins that bring code for the app (`code`, since OpenManager 3.8.20)

Parts of OpenManager that few people need, left out of the APK. `"code": "java_tools"` names the part, and `code.jar` has its DEX files. The app runs this code itself, so each version only installs the exact file it was tested with: its SHA-256 is written in the app, and other repositories cannot offer their own. These plugins have no `actions`, `permissions` or `tool`, need `minVersionCode`, and go in the list `tools` of `registry.json`.

`"code": "key_attestation"` is another one: what the security chip of the phone certifies. It has a screen of its own, which opens from its card and from the menu of the plugin.

`"code": "mcp"` (since 3.8.24) is a server for AI assistants, with its screen and with a service that goes on in the background until the person turns it off.

Their source is in OpenManager, in `tools/java-tools`, `tools/key-attestation`, `tools/localsend`, `tools/mcp` and `tools/music`, with the scripts that build them.

## 3. Theme Package (`.omtheme`)

A ZIP archive (max 8 MB unpacked, max 128 entries) containing `manifest.json` and PNG/WebP icon files.

- **Modes**: `dark`, `light`, `amoled`, `any`
- **Color tokens** (`#RRGGBB` or `#AARRGGBB`): `accent`, `toolbarBg`, `appBarBg`, `activePanelBg`, `inactivePanelBg`, `paneDivider`, `bottomBarBg`, `drawerBg`, `drawerHeaderBg`, `drawerCircleBg`, `dialogBg`, `cardBg`, `screenBg`, `textPrimary`, `filePrimaryText`, `textSecondary`, `iconTint`, `drawerIconTint`, `dividerLineColor`.
- **Supported icon slots**: `terminal_send`, `terminal_stop`, `terminal_audit`, `terminal_copy`, `terminal_more`, `nav_about`, `nav_exit`, `nav_terminal`, `nav_editor`, `nav_apps`, `nav_settings`, `toolbar_back`, `toolbar_menu`, `toolbar_more`, `bottom_home`, `bottom_add`, `bottom_swap`.
