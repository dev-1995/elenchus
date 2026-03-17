# Live thinking voice (TTS)

Elenchus can speak each agent turn and agreement aloud using a small, local TTS model so you hear the debate as it happens (“live thinking voice”).

## Approach

- **Turn-level voice**: When a `turn` or `agreement` event is emitted, the text is sent to TTS and played. No streaming from the LLM yet; we speak each full reply. This already gives a strong “live” feel.
- **Optional streaming later**: If we switch to streaming LLM output (token- or sentence-by-sentence), we can buffer into phrase chunks and speak each chunk as it completes for lower latency.

## Recommended: KittenTTS

[KittenTTS](https://github.com/KittenML/KittenTTS) is a small, CPU-friendly TTS model that fits this use case:

| Model              | Params | Size   | Use case        |
|--------------------|--------|--------|-----------------|
| kitten-tts-nano     | 15M    | ~25MB (int8) | Fastest, lowest resource |
| kitten-tts-micro    | 40M    | 41MB   | Better quality  |
| kitten-tts-mini     | 80M    | 80MB   | Best quality    |

- Runs on CPU, no GPU required.
- Voices: Bella, Jasper, Luna, Bruno, Rosie, Hugo, Kiki, Leo.
- Sample rate 24 kHz; good for real-time playback.

Install (optional, only if you use `--tts`):

```bash
pip install -r requirements-tts.txt
```

Or manually: `kittentts` (from the project release) and `sounddevice` for playback; on macOS/Linux, `afplay`/`aplay` can be used instead of sounddevice.

Usage:

```bash
elenchus run "Your problem" --tts
```

## Other small / streaming TTS options

- **Nanospeech** (PyTorch/MLX): 82M params, 3–5× realtime on Apple Silicon; MIT.
- **NeuTTS**: On-device, instant voice clone from 3 s; GGUF; good for edge.
- **VoXtream**: Streaming TTS, word-by-word; more setup, lower first-packet latency.
- **XTTS v2**: 17 languages, voice clone from 6 s; heavier, good for multilingual.

For “live thinking” with minimal deps and CPU-only, KittenTTS is the default; others can be wired in behind the same `tts_voice` interface.

## Implementation

- **`elenchus/tts_voice.py`**: Optional module; lazy-imports KittenTTS. **Each model has a distinct voice**: Codex → Jasper, Gemini → Luna, Claude → Hugo (KittenTTS supports Bella, Jasper, Luna, Bruno, Rosie, Hugo, Kiki, Leo). Override per agent with `ELENCHUS_TTS_VOICE_OPENAI`, `ELENCHUS_TTS_VOICE_GEMINI`, `ELENCHUS_TTS_VOICE_CLAUDE`; default single voice with `ELENCHUS_TTS_VOICE`. On each `turn` or `agreement` event, generates audio and plays via `sounddevice` or afplay/aplay.
- **CLI**: `run` accepts `--tts`; when set, the debate event callback is chained so that after pushing to the UI (if any), the same event is passed to TTS for speaking. If KittenTTS (or playback) isn’t installed, a clear message is printed and TTS is skipped.

No .env or config file is required; standard env vars and CLI flags are enough.
