"""Optional live thinking voice: speak each turn/agreement using KittenTTS (small local TTS).

Each agent (openai, gemini, claude) uses a distinct KittenTTS voice so you can tell who is speaking.
KittenTTS voices: Bella, Jasper, Luna, Bruno, Rosie, Hugo, Kiki, Leo.

Requires: pip install kittentts sounddevice
Or use system player: we write WAV and call afplay (macOS) / aplay (Linux).
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from shutil import which
from typing import Any, Callable

# Default voice per agent (KittenTTS: Bella, Jasper, Luna, Bruno, Rosie, Hugo, Kiki, Leo)
DEFAULT_AGENT_VOICES = {
    "openai": "Jasper",   # Codex – male
    "gemini": "Luna",     # Gemini – female
    "claude": "Hugo",     # Claude – male
}

# Lazy state
_tts_model = None
_playback_ok = False
_playback_via = "none"  # "sounddevice" | "afplay" | "aplay" | "none"


def _ensure_tts():
    """Lazy-load KittenTTS. Returns model or None on failure."""
    global _tts_model
    if _tts_model is not None:
        return _tts_model
    try:
        from kittentts import KittenTTS
        model_id = __import__("os").environ.get("ELENCHUS_TTS_MODEL", "KittenML/kitten-tts-nano-0.8")
        _tts_model = KittenTTS(model_id)
        return _tts_model
    except Exception as e:
        print(f"[TTS] KittenTTS not available: {e}", file=sys.stderr)
        return None


def _voice_for_agent(agent: str | None) -> str:
    """Return KittenTTS voice for agent. Override via ELENCHUS_TTS_VOICE_OPENAI etc."""
    os = __import__("os")
    if agent:
        key = f"ELENCHUS_TTS_VOICE_{agent.upper()}"
        env_voice = os.environ.get(key)
        if env_voice:
            return env_voice
        return DEFAULT_AGENT_VOICES.get(agent, "Jasper")
    return os.environ.get("ELENCHUS_TTS_VOICE", "Jasper")


def _ensure_playback():
    """Determine playback method: sounddevice, afplay, or aplay."""
    global _playback_ok, _playback_via
    if _playback_via != "none":
        return _playback_ok
    try:
        import sounddevice as sd
        sd.query_devices(kind="output")
        _playback_ok = True
        _playback_via = "sounddevice"
        return True
    except Exception:
        pass
    if which("afplay"):
        _playback_ok = True
        _playback_via = "afplay"
        return True
    if which("aplay"):
        _playback_ok = True
        _playback_via = "aplay"
        return True
    return False


def _speak_audio(audio, sample_rate: int = 24000) -> None:
    """Play numpy audio (float32). Uses sounddevice or writes WAV and uses afplay/aplay."""
    import numpy as np
    if _playback_via == "sounddevice":
        try:
            import sounddevice as sd
            sd.play(audio, sample_rate)
            sd.wait()
            return
        except Exception:
            pass
    # Fallback: write WAV and play with system command
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        wav_path = f.name
    try:
        import wave
        # KittenTTS returns float32 in [-1, 1]; convert to int16
        if audio.dtype != np.int16:
            audio_int = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
        else:
            audio_int = audio
        with wave.open(wav_path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(audio_int.tobytes())
        cmd = "afplay" if _playback_via == "afplay" else "aplay"
        subprocess.run([cmd, "-q", wav_path], check=True, capture_output=True, timeout=120)
    finally:
        Path(wav_path).unlink(missing_ok=True)


def _chunk_text(text: str, max_chars: int = 400) -> list[str]:
    """Split into chunks for natural TTS; prefer sentence boundaries."""
    text = text.strip()
    if not text or len(text) <= max_chars:
        return [text] if text else []
    chunks = []
    for sent in re.split(r'(?<=[.!?])\s+', text):
        if not sent:
            continue
        if len(sent) > max_chars:
            for i in range(0, len(sent), max_chars):
                chunks.append(sent[i : i + max_chars].strip())
        else:
            if chunks and len(chunks[-1]) + 1 + len(sent) <= max_chars:
                chunks[-1] += " " + sent
            else:
                chunks.append(sent)
    return [c for c in chunks if c]


def speak(text: str, *, voice: str | None = None, agent: str | None = None) -> bool:
    """Generate and play TTS for `text`. Use `voice` or `agent` (openai/gemini/claude) for per-model voice."""
    model = _ensure_tts()
    if model is None:
        return False
    if not _ensure_playback():
        print("[TTS] No playback available (install sounddevice or use macOS/Linux with afplay/aplay)", file=sys.stderr)
        return False
    text = (text or "").strip()
    if not text:
        return True
    voice_name = voice if voice else _voice_for_agent(agent)
    for chunk in _chunk_text(text):
        if not chunk:
            continue
        try:
            audio = model.generate(chunk, voice=voice_name)
            if audio is not None:
                _speak_audio(audio, 24000)
        except Exception as e:
            print(f"[TTS] Error: {e}", file=sys.stderr)
            return False
    return True


def make_speak_callback(
    next_cb: Callable[[dict[str, Any]], None] | None,
    *,
    speak_turns: bool = True,
    speak_agreements: bool = True,
) -> Callable[[dict[str, Any]], None]:
    """Return an event callback that optionally speaks turn/agreement content then calls next_cb."""

    def on_event(event: dict[str, Any]) -> None:
        if next_cb:
            next_cb(event)
        kind = event.get("type")
        if kind == "turn" and speak_turns:
            content = event.get("content") or ""
            agent = event.get("agent")  # openai, gemini, claude → unique voice per model
            if content:
                speak(content, agent=agent)
        elif kind == "agreement" and speak_agreements:
            content = event.get("text") or ""
            if content:
                speak(f"Agreed: {content}")  # neutral default voice for agreements
        # skip: start, final_plan, ping, connected

    return on_event
