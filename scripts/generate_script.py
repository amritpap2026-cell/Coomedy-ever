import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PROMPT = """\
Write an original, funny 4-6 minute Nepali YouTube comedy script for a recurring
show featuring one man and one woman sitting together on a couch in a cozy
Nepali mountain-region setting, drinking coffee.

The pair have playful, mutual flirting and affectionate teasing. Keep the jokes
lighthearted and respectful: no cruel insults, stereotypes, or jokes targeting
protected groups. Give both characters witty lines and let both get the better
of each other sometimes.

Write the dialogue in natural conversational Nepali (Devanagari). Include:
- A catchy episode title and a one-line premise.
- A short opening hook.
- Simple scene/action directions suitable for a fixed avatar, couch, and
  background.
- Clearly labeled dialogue for the two characters.
- A callback or punchline at the end and a brief viewer comment prompt.
- A suggested YouTube title and thumbnail text.

Make this episode feel fresh and self-contained. Do not claim that a real
person said or did anything. Output the script only, using clear headings.
"""


def generate_script(api_key: str, model: str) -> str:
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": PROMPT}]}],
        "generationConfig": {"temperature": 0.9, "maxOutputTokens": 4096},
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Gemini API returned HTTP {error.code}: {details}"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Could not reach the Gemini API: {error.reason}") from error

    try:
        text = "".join(
            part["text"]
            for part in result["candidates"][0]["content"]["parts"]
            if "text" in part
        ).strip()
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError("Gemini returned no usable script text.") from error

    if not text:
        raise RuntimeError("Gemini returned an empty script.")
    return text


def load_api_keys() -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(name: str, raw: str) -> None:
        value = "".join(raw.split())
        if not value or value in seen:
            return
        if not value.isascii() or any(ord(ch) < 33 or ord(ch) > 126 for ch in value):
            print(f"Skipping {name}: invalid whitespace or characters in key.", file=sys.stderr)
            return
        seen.add(value)
        keys.append((name, value))

    for line_number, line in enumerate(os.environ.get("GEMINI_KEYS", "").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        if name.startswith("GEMINI_API_KEY_") and name.removeprefix("GEMINI_API_KEY_").isdigit():
            slot = int(name.removeprefix("GEMINI_API_KEY_"))
            if 1 <= slot <= 20:
                add(name, value)
            else:
                print(f"Skipping out-of-range key entry on GEMINI_KEYS line {line_number}.", file=sys.stderr)

    for index in range(1, 21):
        add(f"GEMINI_API_KEY_{index}", os.environ.get(f"GEMINI_API_KEY_{index}", ""))
    add("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
    return keys


def main() -> int:
    api_keys = load_api_keys()
    if not api_keys:
        print("No usable Gemini key found. Add the multiline GEMINI_KEYS repository secret.", file=sys.stderr)
        return 1

    free_models = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    requested_model = os.environ.get("GEMINI_MODEL", "").strip()
    if requested_model:
        if requested_model not in free_models:
            print("GEMINI_MODEL must be gemini-3.8-flash or gemini-3.5-flash-lite.", file=sys.stderr)
            return 1
        free_models = [requested_model] + [model for model in free_models if model != requested_model]

    failures: list[str] = []
    script = None
    for model in free_models:
        for key_name, api_key in api_keys:
            try:
                script = generate_script(api_key, model)
                print(f"Gemini request succeeded with {model} using {key_name}.")
                break
            except RuntimeError as error:
                message = str(error).replace(api_key, "[REDACTED]")
                failures.append(f"{model} / {key_name}: {message}")
                print(f"{model} / {key_name} failed: {message}", file=sys.stderr)
                # Invalid model/request errors will not improve by rotating keys.
                if "HTTP 400" in message or "HTTP 404" in message:
                    break
        if script:
            break

    if not script:
        print("All configured free-tier Gemini model/key attempts failed.\\n" + "\\n".join(failures), file=sys.stderr)
        return 1

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M%S-utc")
    output_path = Path("output") / f"{timestamp}-nepali-comedy-script.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(f"# Nepali Comedy Script\\n\\n{script}\\n", encoding="utf-8")
    print(f"Generated script: {output_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
