"""
Microphone capture for Streamlit — extended listen + optional continuous segments until stop.
"""
from __future__ import annotations

import threading
from typing import Any, Optional, Tuple

# Demo-friendly: long windows so users can pause mid-sentence.
LISTEN_TIMEOUT_SEC = 60.0
PHRASE_TIME_LIMIT_SEC = 60.0
# Ambient calibration only — keep short so Start feels responsive.
AMBIENT_NOISE_SEC = 1.5
# Between phrase segments, return control to check stop_event (~Stop responsiveness).
SEGMENT_POLL_TIMEOUT_SEC = 2.0
MAX_VOICE_SEGMENTS = 80

PYAUDIO_HELP = (
    "Mic not detected. Install PyAudio (e.g. pipwin install pyaudio) or try again. "
    "Python 3.13 often needs Python 3.11/3.12. You can still type queries."
)


def _configure_recognizer(r: Any) -> None:
    """Less aggressive end-of-phrase detection; tolerate short pauses mid-sentence."""
    r.pause_threshold = 1.2
    r.energy_threshold = 200
    r.dynamic_energy_threshold = True


def capture_microphone_audio() -> Tuple[Optional[Any], Optional[str]]:
    """
    Open mic, calibrate noise, record until silence or phrase limit.
    Returns (AudioData | None, error_message).
    """
    try:
        import speech_recognition as sr
    except ImportError:
        return None, "Install SpeechRecognition: `pip install SpeechRecognition`"

    try:
        import pyaudio  # noqa: F401
    except ImportError:
        return None, PYAUDIO_HELP

    r = sr.Recognizer()
    _configure_recognizer(r)
    try:
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source, duration=AMBIENT_NOISE_SEC)
            audio = r.listen(
                source,
                timeout=LISTEN_TIMEOUT_SEC,
                phrase_time_limit=PHRASE_TIME_LIMIT_SEC,
            )
    except sr.WaitTimeoutError:
        return None, "Could not understand audio. Try again."
    except AttributeError as e:
        if "pyaudio" in str(e).lower():
            return None, PYAUDIO_HELP
        return None, str(e)
    except OSError as e:
        return None, f"Microphone error: {e}"

    return audio, None


def transcribe_google_audio(audio: Any) -> Tuple[Optional[str], Optional[str]]:
    """Google Web Speech API. Returns (transcript | None, error_message)."""
    try:
        import speech_recognition as sr
    except ImportError:
        return None, "Install SpeechRecognition: `pip install SpeechRecognition`"

    r = sr.Recognizer()
    _configure_recognizer(r)
    try:
        raw = r.recognize_google(audio)
        if not raw or not str(raw).strip():
            return None, None
        # Preserve full transcript (normalize whitespace only; do not lowercase or trim words).
        cleaned = " ".join(str(raw).split())
        return cleaned, None
    except sr.UnknownValueError:
        return None, None
    except sr.RequestError as e:
        return None, f"Speech service error (check internet): {e}"


def continuous_listen_and_transcribe(
    stop_event: threading.Event,
    *,
    phrase_time_limit: float = PHRASE_TIME_LIMIT_SEC,
    segment_timeout: float = SEGMENT_POLL_TIMEOUT_SEC,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Keep taking phrases until ``stop_event`` is set (Stop button) or limits hit.
    Each segment allows up to ``phrase_time_limit`` seconds of speech after voice activity.
    Returns (merged transcript | None, error_message).
    """
    try:
        import speech_recognition as sr
    except ImportError:
        return None, "Install SpeechRecognition: `pip install SpeechRecognition`"

    try:
        import pyaudio  # noqa: F401
    except ImportError:
        return None, PYAUDIO_HELP

    r = sr.Recognizer()
    _configure_recognizer(r)
    parts: list[str] = []
    segments = 0

    try:
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source, duration=AMBIENT_NOISE_SEC)
            while not stop_event.is_set() and segments < MAX_VOICE_SEGMENTS:
                try:
                    audio = r.listen(
                        source,
                        timeout=segment_timeout,
                        phrase_time_limit=phrase_time_limit,
                    )
                except sr.WaitTimeoutError:
                    continue
                if stop_event.is_set():
                    break
                segments += 1
                txt, err = transcribe_google_audio(audio)
                if err:
                    return None, err
                if txt:
                    parts.append(txt)
    except AttributeError as e:
        if "pyaudio" in str(e).lower():
            return None, PYAUDIO_HELP
        return None, str(e)
    except OSError as e:
        return None, f"Microphone error: {e}"

    joined = " ".join(parts).strip()
    if not joined:
        if stop_event.is_set():
            return None, "Listening stopped before any speech was captured."
        return None, "No speech detected — click Start, speak, then Stop when finished."

    return joined, None


def listen_once() -> Tuple[Optional[str], Optional[str]]:
    """Capture + transcribe in one call (backward compatible)."""
    audio, err = capture_microphone_audio()
    if err:
        return None, err
    return transcribe_google_audio(audio)
