#!/usr/bin/env python3
"""Generate one approved master portrait per permanent cast member with Nano Banana."""
from __future__ import annotations
import argparse, base64, json, os, re, sys, time
from pathlib import Path
import requests
from io import BytesIO
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PROFILE_PATH = ROOT / "studio" / "characters" / "character_profiles.json"
OUT_DIR = ROOT / "studio" / "characters" / "generated"

def safe_id(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", value)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--character", default="all", help="all or one exact character_id")
    parser.add_argument("--image-size", choices=["1K", "2K", "4K"], default="2K")
    parser.add_argument("--aspect-ratio", default="3:4")
    parser.add_argument("--force", action="store_true", help="Regenerate even if an image already exists")
    args = parser.parse_args()

    # Preferred format: one Repository secret named GEMINI_KEYS with numbered lines.
    api_keys = []
    seen_values = set()

    def add_key(key_name: str, raw_value: str) -> None:
        value = raw_value.strip()
        if not value or value in seen_values:
            return
        if not value.isascii() or any(ord(ch) < 33 or ord(ch) > 126 for ch in value):
            print(f"Skipping {key_name}: contains whitespace/control/non-ASCII characters.", file=sys.stderr)
            return
        seen_values.add(value)
        api_keys.append((key_name, value))

    for line in os.getenv("GEMINI_KEYS", "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key_name, _, key_value = line.partition("=")
        key_name = key_name.strip()
        if key_name.startswith("GEMINI_API_KEY_") and key_name.removeprefix("GEMINI_API_KEY_").isdigit():
            slot = int(key_name.removeprefix("GEMINI_API_KEY_"))
            if 1 <= slot <= 20:
                add_key(key_name, key_value)

    # Backward compatibility with individually stored secrets and the legacy key.
    for key_name in [f"GEMINI_API_KEY_{i}" for i in range(1, 21)] + ["GEMINI_API_KEY"]:
        add_key(key_name, os.getenv(key_name, ""))

    if not api_keys:
        sys.exit("No usable Gemini key found. Add one Repository secret named GEMINI_KEYS with lines GEMINI_API_KEY_1=YOUR_KEY (optionally _2 through _20).")

    model = os.getenv("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1").strip()
    profiles = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    characters = []
    for pairing_id, pairing in profiles.get("pairings", {}).items():
        for speaker_id in ("A", "B"):
            character = dict(pairing["characters"][speaker_id])
            character.setdefault("name_ne", character.get("name", character.get("character_id", speaker_id)))
            characters.append(character)
    for character in profiles.get("supporting_characters", {}).values():
        character = dict(character)
        character.setdefault("name_ne", character.get("name", character.get("character_id", "पात्र")))
        characters.append(character)

    ids = [c.get("character_id") for c in characters]
    if len(characters) != 12 or len(set(ids)) != 12 or any(not c.get("reference_image_prompt") or not c.get("negative_prompt") for c in characters):
        sys.exit(f"Expected 12 complete unique character profiles in character_profiles.json; found {len(characters)}.")
    if args.character != "all":
        characters = [c for c in characters if c["character_id"] == args.character]
        if not characters:
            sys.exit(f"Unknown character_id: {args.character}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"model": model, "image_size": args.image_size, "aspect_ratio": args.aspect_ratio, "images": []}

    for index, character in enumerate(characters, start=1):
        character_id = character["character_id"]
        target = OUT_DIR / f"{safe_id(character_id)}.png"
        if target.exists() and not args.force:
            print(f"[{index}/{len(characters)}] SKIP existing: {target.name}")
            manifest["images"].append({"character_id": character_id, "name_ne": character["name_ne"], "file": target.name, "status": "existing"})
            continue

        prompt = (
            character["reference_image_prompt"]
            + "\n\nCAST-WIDE VISUAL RULES: All people are original fictional Nepali characters, not real people. "
            "Photorealistic high-definition portrait, natural skin texture, realistic facial anatomy, natural hands if visible, "
            "lifelike eyes, fine individual hair strands, physically believable light and shadows. "
            "No collage, no contact sheet, no split panels, no captions, no labels, no text, no watermark. "
            "Show exactly one character, centered, head and upper torso fully visible, neutral relaxed pose. "
            "Create a clean master identity reference, not a poster."
            + "\n\nAVOID: " + character["negative_prompt"]
        )
        print(f"[{index}/{len(characters)}] GENERATING: {character_id} ({character['name_ne']})", flush=True)
        last_error = None
        generated = False
        network_timeouts = 0
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {
                    "aspectRatio": args.aspect_ratio,
                    "imageSize": args.image_size,
                },
            },
        }

        # Use the documented generateContent image endpoint with a bounded
        # network timeout so a stuck request cannot consume the full job limit.
        for key_name, key_value in api_keys:
            for attempt in range(1, 3):
                try:
                    response = requests.post(
                        endpoint,
                        headers={
                            "x-goog-api-key": key_value,
                            "Content-Type": "application/json",
                        },
                        json=payload,
                        timeout=(15, 180),
                    )
                    if response.status_code >= 400:
                        try:
                            detail = response.json().get("error", {}).get("message", response.text)
                        except ValueError:
                            detail = response.text
                        error_text = f"HTTP {response.status_code}: {detail}"
                        last_error = RuntimeError(error_text)
                        print(f"{key_name} attempt {attempt} failed for {character_id}: {error_text}", file=sys.stderr)
                        # Quota is project-scoped; more keys from the same
                        # project do not fix a zero or exhausted quota.
                        if response.status_code in (400, 404, 429) or "quota" in str(detail).lower():
                            break
                        break

                    result = response.json()
                    parts = result.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    image_data = None
                    for part in parts:
                        inline = part.get("inlineData") or part.get("inline_data") or {}
                        if inline.get("data"):
                            image_data = inline["data"]
                            break
                    if not image_data:
                        raise RuntimeError("Gemini returned no inline image data.")
                    image_bytes = base64.b64decode(image_data)
                    try:
                        with Image.open(BytesIO(image_bytes)) as generated_image:
                            generated_image.convert("RGB").save(target, format="PNG", optimize=True)
                    except Exception as image_error:
                        raise RuntimeError(f"Gemini returned image data that Pillow could not decode: {image_error}") from image_error
                    image_bytes = target.read_bytes()
                    manifest["images"].append({
                        "character_id": character_id,
                        "name_ne": character["name_ne"],
                        "file": target.name,
                        "status": "generated",
                        "bytes": len(image_bytes),
                        "key_slot": key_name,
                    })
                    print(f"[{index}/{len(characters)}] GENERATED: {target.name} using {key_name} ({len(image_bytes)} bytes)", flush=True)
                    generated = True
                    last_error = None
                    break
                except requests.RequestException as exc:
                    last_error = exc
                    print(f"{key_name} network attempt {attempt} failed for {character_id}: {type(exc).__name__}: {exc}", file=sys.stderr)
                    network_timeouts += 1
                    if network_timeouts >= 2:
                        print("Stopping after two network timeouts to avoid a stalled Actions job.", file=sys.stderr)
                        break
                    if attempt < 2:
                        time.sleep(10 * attempt)
                except (ValueError, RuntimeError) as exc:
                    last_error = exc
                    print(f"{key_name} failed for {character_id}: {exc}", file=sys.stderr)
                    break
            if generated:
                break
            if network_timeouts >= 2 or (last_error and ("HTTP 400" in str(last_error) or "HTTP 404" in str(last_error) or "HTTP 429" in str(last_error) or "quota" in str(last_error).lower())):
                break

        if not generated:
            sys.exit(
                f"Image generation failed for {character_id}: {last_error}. "
                "Check model availability and the Gemini project's image-generation quota."
            )

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    gallery_lines = ["# १२ स्थायी पात्र — Character Image Gallery", "", f"Model: {model} | Resolution: {args.image_size}", ""]
    for item in manifest["images"]:
        gallery_lines.extend([f"## {item['name_ne']}", f"![{item['name_ne']}]({item['file']})", f"Character ID: `{item['character_id']}`", ""])
    (OUT_DIR / "GALLERY.md").write_text(chr(10).join(gallery_lines), encoding="utf-8")
    print(f"Completed {len(characters)} character image(s). Output: {OUT_DIR}")

if __name__ == "__main__":
    main()
