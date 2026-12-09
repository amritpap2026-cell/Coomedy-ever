# AI Mountain Comedy Studio

This is the production repository for the Nepali AI comedy series. The canonical character bible is `studio/characters/character_profiles.json`: ten recurring adults across five pairings plus two recurring children (आरव and आरोही), for **12 permanent characters** total.

## Current production workflow

Use **Build Nepali Comedy Episode** in GitHub Actions for script/episode packages:
- Short: 30–50 seconds, vertical 9:16.
- Long: 1–2 minutes, horizontal 16:9.
- Five pairings: mother–son, father–daughter, husband–wife, brother–sister and two friends.
- Outputs include episode JSON/Markdown, shot prompts, dialogue/subtitle cues, audio notes and a thumbnail prompt.
- The workflow updates `studio/series_state.json` only after a successful episode generation.

### Gemini key setup

Create one GitHub **Repository secret** named `GEMINI_KEYS`. Its value is multiline text, for example:

```text
GEMINI_API_KEY_1=YOUR_REAL_AI_STUDIO_KEY
GEMINI_API_KEY_2=YOUR_SECOND_REAL_AI_STUDIO_KEY
```

Add only real Google AI Studio Gemini API keys. Do not paste keys into source files, issues, or chat. The episode and character-image workflows also retain backward compatibility with older individually named key secrets.

## Character reference images

Use **Generate 12 Nepali Comedy Character Images** to generate one clean master portrait per permanent character. The generator now reads the canonical character bible directly, rather than the older incomplete `cast_11.json` list. It validates that exactly 12 unique profiles are present and saves images under `studio/characters/generated/`.

For best visual consistency, generate one character at a time first, review and approve the face, then use that approved image as the reference for wardrobe and pose sheets. The prompt guide is in [GEMINI-REFERENCE-PROMPTS.md](characters/GEMINI-REFERENCE-PROMPTS.md).

## Not yet a finished MP4 pipeline

The episode workflow currently creates a production package, **not a rendered video**. The following stages still need to be integrated and tested:
1. Approved reference images for all 12 characters.
2. A Nepali-capable TTS provider and fixed tested voice IDs per character.
3. Character animation/video generation.
4. Speaker-specific lip-sync.
5. FFmpeg assembly, subtitles, music, ambience and sound effects.
6. Automated media quality checks and final MP4 export.

GitHub Actions orchestrates the work; it does not itself provide realistic avatar video, TTS or lip-sync. Provider free tiers and costs vary. Never report an MP4 as ready until it has been rendered and checked.
