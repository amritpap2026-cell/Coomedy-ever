#!/usr/bin/env python3
"""Validate manually uploaded character portraits and build the cast gallery.

Images are created outside GitHub (for example in Google Flow), then uploaded
as studio/characters/generated/<character_id>.png. This script makes no API
calls and does not require Gemini API keys.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PROFILE_PATH = ROOT / "studio" / "characters" / "character_profiles.json"
OUT_DIR = ROOT / "studio" / "characters" / "generated"


def load_characters() -> list[dict]:
    profiles = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    characters: list[dict] = []
    for pairing in profiles.get("pairings", {}).values():
        for speaker in ("A", "B"):
            item = dict(pairing["characters"][speaker])
            item.setdefault("name_ne", item.get("name", item.get("character_id", speaker)))
            characters.append(item)
    for item in profiles.get("supporting_characters", {}).values():
        item = dict(item)
        item.setdefault("name_ne", item.get("name", item.get("character_id", "पात्र")))
        characters.append(item)

    ids = [item.get("character_id") for item in characters]
    if len(characters) != 12 or len(set(ids)) != 12:
        raise SystemExit(f"Expected 12 unique character profiles; found {len(characters)}.")
    return characters


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate manually uploaded portraits and rebuild the character gallery."
    )
    parser.add_argument(
        "--character",
        default="all",
        help="Validate all portraits or one exact character_id.",
    )
    args = parser.parse_args()

    characters = load_characters()
    if args.character != "all":
        characters = [c for c in characters if c["character_id"] == args.character]
        if not characters:
            raise SystemExit(f"Unknown character_id: {args.character}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    available = []
    missing = []
    invalid = []

    for character in characters:
        character_id = character["character_id"]
        path = OUT_DIR / character_id / "identity-master.png"
        if not path.is_file():
            missing.append(character_id)
            continue
        try:
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                width, height = image.size
                image_format = image.format
            if width < 512 or height < 512:
                invalid.append(f"{character_id}: image too small ({width}x{height})")
                continue
            available.append({
                "character_id": character_id,
                "name_ne": character["name_ne"],
                "file": f"{character_id}/identity-master.png",
                "status": "available",
                "width": width,
                "height": height,
                "format": image_format,
                "bytes": path.stat().st_size,
            })
            print(f"VALID: {character_id} ({width}x{height})")
        except Exception as exc:
            invalid.append(f"{character_id}: {exc}")

    if invalid:
        print("Invalid portraits:", file=sys.stderr)
        for item in invalid:
            print(f" - {item}", file=sys.stderr)
        raise SystemExit(1)

    manifest = {
        "source": "manual_upload",
        "image_directory": "studio/characters/generated",
        "images": available,
        "missing_character_ids": missing,
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# १२ स्थायी पात्र — Character Image Gallery",
        "",
        "Images generated externally and uploaded manually.",
        "",
        f"Available portraits: {len(available)} / 12",
        "",
    ]
    for item in available:
        lines.extend([
            f"## {item['name_ne']}",
            f"![{item['name_ne']}]({item['file']})",
            f"Character ID: `{item['character_id']}`",
            f"Image: {item['width']} × {item['height']}",
            "",
        ])
    if missing:
        lines.extend(["## बाँकी फोटो", ""])
        lines.extend([f"- `{character_id}`" for character_id in missing])
        lines.append("")
    (OUT_DIR / "GALLERY.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"Gallery prepared: {len(available)}/12 portraits available.")
    if missing:
        print("Still missing: " + ", ".join(missing))


if __name__ == "__main__":
    main()
