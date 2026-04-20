"""
Optional text-to-speech for hackathon voice demo (short phrases only).
Tries pyttsx3 (offline), then gTTS + temp file playback if available.
"""
from __future__ import annotations

import os
import tempfile
import warnings


def speak_safe(text: str) -> None:
    """Speak a short phrase; never raises (fails silently if no TTS backend)."""
    t = (text or "").strip()
    if not t:
        return

    if os.getenv("DATAPULSE_DISABLE_TTS", "").strip().lower() in ("1", "true", "yes"):
        return

    try:
        import pyttsx3  # type: ignore

        engine = pyttsx3.init()
        try:
            engine.setProperty("rate", int(os.getenv("DATAPULSE_TTS_RATE", "178")))
        except Exception:
            pass
        engine.say(t)
        engine.runAndWait()
        return
    except Exception:
        pass

    try:
        from gtts import gTTS  # type: ignore
        import playsound  # type: ignore

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            path = tmp.name
        try:
            gTTS(text=t, lang=os.getenv("DATAPULSE_TTS_LANG", "en")).save(path)
            playsound.playsound(path, block=True)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        return
    except Exception as e:
        warnings.warn(f"TTS unavailable ({e}); install pyttsx3 or gTTS+playsound.", stacklevel=2)
