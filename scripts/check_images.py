#!/usr/bin/env python3
"""Check that the Linux images that the plugins download are still at their address.

Ubuntu only keeps the last three point releases of each version: when this fails, put the newest one
in the manifest, with its sha256, and raise the version of the plugin.
"""

import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
failed = False
for path in sorted((ROOT / "plugins").glob("*/manifest.json")):
    for abi, image in json.loads(path.read_text(encoding="utf-8")).get("tool", {}).get("images", {}).items():
        try:
            with urllib.request.urlopen(urllib.request.Request(image["url"], method="HEAD"), timeout=60) as answer:
                print("ok", abi, answer.headers["Content-Length"], image["url"])
        except OSError as error:
            failed = True
            print("GONE", abi, error, image["url"])
sys.exit(failed)
