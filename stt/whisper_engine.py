"""
ECHO — Whisper STT Engine
Loads Whisper models once (cached) for both wake validation and command STT.
"""

import whisper
import numpy as np
from utils.logger import get_logger
import config

log = get_logger("Whisper")

# Model cache — loaded lazily on first use
_models: dict = {}


def _get_model(name: str) -> whisper.Whisper:
    if name not in _models:
        log.info(f"Loading Whisper '{name}' model (first-time download if needed)…")
        _models[name] = whisper.load_model(name)
        log.info(f"Whisper '{name}' ready ✓")
    return _models[name]


def transcribe_wake(audio_path: str) -> str:
    """
    Fast transcription using whisper-tiny for wake-phrase validation.
    Returns lowercase string.
    """
    model = _get_model(config.WHISPER_WAKE_MODEL)
    result = model.transcribe(
        audio_path,
        language=config.STT_LANGUAGE,
        fp16=False,
        verbose=False,
    )
    text = result["text"].strip().lower()
    log.debug(f"Wake-check transcript: '{text}'")
    return text


def transcribe_command(audio_path: str) -> str:
    """
    Accurate transcription using whisper-base for full command recognition.
    Returns lowercase string.
    """
    model = _get_model(config.WHISPER_COMMAND_MODEL)
    result = model.transcribe(
        audio_path,
        language=config.STT_LANGUAGE,
        fp16=False,
        verbose=False,
    )
    text = result["text"].strip().lower()
    log.info(f"Command transcript: '{text}'")
    return text
