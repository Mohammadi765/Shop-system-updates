#!/usr/bin/env python3
"""Rotate the legacy patch slot in update.json through old app versions.

Phones on 1.0.10-1.0.16 read only the legacy fields
(patchUrl / patchFromVersionCode / patchSize) and ignore the "patches"
list, so that single slot can serve only one old version at a time.
This script points the slot at the next old version on a fixed
10-minute rotation (codes 11-17), so every old phone gets a window in
which its small patch downloads inside the app instead of the full
APK opening in Chrome. Phones on 1.0.17+ use the "patches" list,
which this script never changes.

The update notes are rewritten to name the version now serving, so a
shopkeeper whose version is not up yet can see whose turn it is and
wait instead of tapping into a full download.
"""

import json
import os
import re
import sys
import time

VERSION_BY_CODE = {
    11: "1.0.10",
    12: "1.0.11",
    13: "1.0.12",
    14: "1.0.13",
    15: "1.0.14",
    16: "1.0.15",
    17: "1.0.16",
}
INTERVAL_MINUTES = 10
UPDATE_JSON = os.environ.get("UPDATE_JSON", "update.json")

# Rotation sentence appended to each language's notes. The markers let
# the next run strip the old sentence before writing the new one.
NOTE_TEMPLATES = {
    "ps": "(اوس نوبت: {version} نسخه — که ستا نسخه دا نه وي، لږ صبر وکړه، ستا نوبت راځي.)",
    "fa": "(نوبت فعلی: نسخه {version} — اگر نسخه شما این نیست، کمی صبر کنید، نوبت شما می‌رسد.)",
    "en": "(Now serving: version {version} — if that is not your version, please wait, your turn is coming.)",
}
NOTE_STRIP = {
    "ps": re.compile(r"\s*\(اوس نوبت:.*?\)\s*$"),
    "fa": re.compile(r"\s*\(نوبت فعلی:.*?\)\s*$"),
    "en": re.compile(r"\s*\(Now serving:.*?\)\s*$"),
}


def pick_code(codes, now=None):
    forced = os.environ.get("FORCE_CODE", "").strip()
    if forced:
        code = int(forced)
        if code not in codes:
            raise SystemExit(f"FORCE_CODE {code} has no patch entry in update.json")
        return code
    slot = int((now if now is not None else time.time()) // (INTERVAL_MINUTES * 60))
    return codes[slot % len(codes)]


def main():
    with open(UPDATE_JSON, encoding="utf-8") as fh:
        data = json.load(fh)

    patches = {p["fromVersionCode"]: p for p in data.get("patches", [])}
    codes = [c for c in sorted(VERSION_BY_CODE) if c in patches]
    if not codes:
        raise SystemExit("No patches for codes 11-17 in update.json; nothing to rotate.")
    missing = [c for c in sorted(VERSION_BY_CODE) if c not in patches]
    if missing:
        print(f"warning: no patch entries for codes {missing}; rotating among {codes}")

    code = pick_code(codes)
    patch = patches[code]
    version = VERSION_BY_CODE[code]

    data["patchUrl"] = patch["url"]
    data["patchFromVersionCode"] = code
    data["patchSize"] = patch["size"]
    data["legacyRotation"] = {
        "currentFromVersionCode": code,
        "currentFromVersion": version,
        "intervalMinutes": INTERVAL_MINUTES,
        "order": codes,
    }

    notes = data.setdefault("notes", {})
    for lang, template in NOTE_TEMPLATES.items():
        base = NOTE_STRIP[lang].sub("", notes.get(lang, "")).rstrip()
        notes[lang] = f"{base} {template.format(version=version)}".strip()

    with open(UPDATE_JSON, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(f"Legacy slot now serving {version} (code {code}), patch {patch['size']} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
