# Production pipeline status

## Implemented

- Canonical character bible with ten recurring adults across five pairings and two recurring children: **12 permanent characters total**.
- Stable character IDs, visual identity, wardrobe options, personality, mannerisms, Nepali voice descriptions, reference-image prompts and negative prompts.
- Nepali dialogue policy: Devanagari, natural spoken Nepali, light character-appropriate English code-switching, stable voice profiles and no silent voice substitution.
- Five selectable character pairings.
- Short (30–50 seconds, 9:16) and long (1–2 minutes, 16:9) episode formats.
- Gemini-generated episode JSON/Markdown with shot prompts, speaker-labelled dialogue, subtitle cues, audio notes and a thumbnail prompt.
- Nepali calendar/patro lookup with safe fallback when the calendar API is unavailable.
- Persistent series memory in `studio/series_state.json`: episode number, story day, recap, current situation, character state, ongoing arcs, unresolved threads, running gags and recent premises.
- Main episode workflow commits continuity only after successful generation and uploads downloadable artifacts.
- Character-image workflow now reads all 12 characters from the canonical character bible and accepts the bundled `GEMINI_KEYS` secret.

## Not yet implemented or verified

1. Generate and review/approve one master reference image for each of the 12 characters.
2. Generate and approve seven-outfit sheets and pose/expression sheets from each approved master image.
3. Select a Nepali-capable TTS provider, test pronunciation and lock real provider/model/voice IDs per character. The current voice descriptions are design requirements, not configured voice IDs.
4. Generate consistent character video/avatar shots.
5. Generate speaker-specific lip-sync from each character's own audio.
6. Assemble video with FFmpeg, subtitles, ambience, music and SFX.
7. Run automated audio/video/subtitle checks and export a verified MP4.

## Important boundaries

GitHub Actions is the orchestrator. It does not by itself generate realistic talking-avatar footage, Nepali TTS or lip-sync. Those stages require external APIs or self-hosted models and may incur costs. Never report an MP4 as ready until it has been rendered and checked.

The older `scripts/generate_script.py` workflow is a legacy standalone script generator. Use **Build Nepali Comedy Episode** as the canonical continuity-aware episode workflow.
