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

A ZIP archive (max 4 MB unpacked, max 64 entries) containing `manifest.json` (and optional `icon.png`).

- **`icon.png`**: square RGBA PNG of 96 to 512 px (288 recommended). It may have no background: the store adds one that contrasts.
- **`screenshots`**: up to 8 `https://` images, shown whole in the details; phone screenshots work well. In this repository they live in `screenshots/` and are not packed. Use a new file name when an image changes.
- **`version`**: raise it for every change, or installed copies are not offered the update.

- **Allowed permissions**: `terminal.exec`, `file.read`, `editor.selection`, `network.https`, `clipboard.write`
- **Action types**: `file_action`, `editor_selection`
- **Runner kinds**:
  - `terminal_command`: `commandTemplate` (placeholders `{path}`, `{dir}`, `{name}`, `{stem}`, `{ext}` are automatically POSIX single-quoted — do not wrap them in quotes!), optional `cwd`.
  - `http_translate`: `endpoint` (`https://` only, public host), optional `defaultTargetLang`, optional `timeoutMs` (`1000..10000`).
    Since OpenManager 3.6.23 the settings of every plugin with this runner also let the user choose an own translation service. The app stores its key encrypted; the plugin never sees it.
  - `copy_transformed`: `transform` (`uppercase`, `lowercase`, `trim`, `base64_encode`, `base64_decode`, `url_encode`, `url_decode`, `sha256`).
  - `open_url`: `urlTemplate` (`https://` only, placeholders percent-encoded).

## 3. Theme Package (`.omtheme`)

A ZIP archive (max 8 MB unpacked, max 128 entries) containing `manifest.json` and PNG/WebP icon files.

- **Modes**: `dark`, `light`, `amoled`, `any`
- **Color tokens** (`#RRGGBB` or `#AARRGGBB`): `accent`, `toolbarBg`, `appBarBg`, `activePanelBg`, `inactivePanelBg`, `paneDivider`, `bottomBarBg`, `drawerBg`, `drawerHeaderBg`, `drawerCircleBg`, `dialogBg`, `cardBg`, `screenBg`, `textPrimary`, `filePrimaryText`, `textSecondary`, `iconTint`, `drawerIconTint`, `dividerLineColor`.
- **Supported icon slots**: `terminal_send`, `terminal_stop`, `terminal_audit`, `terminal_copy`, `terminal_more`, `nav_about`, `nav_exit`, `nav_terminal`, `nav_editor`, `nav_apps`, `nav_settings`, `toolbar_back`, `toolbar_menu`, `toolbar_more`, `bottom_home`, `bottom_add`, `bottom_swap`.
