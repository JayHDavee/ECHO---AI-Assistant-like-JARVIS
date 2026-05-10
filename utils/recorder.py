"""
ECHO — Audio Recorder (sounddevice edition)
Records a voice command after wake word fires.
Uses energy-based silence detection for dynamic stop.
Compatible with Python 3.14 (no PyAudio dependency).

Auto-detects a working input device and its channel count
so it never crashes on "Invalid number of channels".
"""

import wave
import struct
import queue
import numpy as np
import sounddevice as sd
from utils.logger import get_logger
import config

log = get_logger("Recorder")

# ── Auto-detect working mic device + channels at import time ──────

_device_index = None
_device_channels = None


def _find_input_device():
    """Find a working input device. Prefers config.DEVICE_INDEX if valid."""
    global _device_index, _device_channels

    # Try the configured device first
    try:
        info = sd.query_devices(config.DEVICE_INDEX)
        if info["max_input_channels"] > 0:
            _device_index = config.DEVICE_INDEX
            _device_channels = info["max_input_channels"]
            log.info(f"Using configured device {_device_index}: "
                     f"'{info['name']}' ({_device_channels} ch)")
            return
    except Exception:
        pass

    # Fallback: scan all devices for one with input channels
    log.warning(f"Configured device {config.DEVICE_INDEX} is not a valid input. Scanning...")
    devices = sd.query_devices()
    for i, dev in enumerate(devices):
        if dev["max_input_channels"] > 0 and "mapper" not in dev["name"].lower():
            _device_index = i
            _device_channels = dev["max_input_channels"]
            log.info(f"Auto-selected device {i}: '{dev['name']}' ({_device_channels} ch)")
            return

    # Last resort: use system default
    _device_index = None  # sounddevice will use default
    _device_channels = 1
    log.warning("No specific input device found. Using system default.")


_find_input_device()


def _rms(chunk: np.ndarray) -> float:
    """Root Mean Square of int16 numpy array."""
    return float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))


def record_command(oww_stream=None) -> str:
    """
    Record a voice command using sounddevice.
    Stops after SILENCE_DURATION seconds of quiet OR COMMAND_DURATION max.
    Saves to TEMP_AUDIO and returns the file path.

    oww_stream: the running InputStream from WakeWordListener (not used here,
    we open a fresh blocking stream to avoid queue contention).
    """
    log.info("Recording command…")

    frames: list[np.ndarray] = []
    chunk        = config.OWW_CHUNK
    sr           = config.SAMPLE_RATE
    max_frames   = int(sr / chunk * config.COMMAND_DURATION)
    sil_frames   = int(sr / chunk * config.SILENCE_DURATION)
    silent_count = 0
    got_speech   = False

    audio_q: queue.Queue = queue.Queue()

    def _cb(indata, frames_count, time_info, status):
        # Take first channel only (mono) regardless of device channel count
        audio_q.put(indata[:, 0].copy())

    with sd.InputStream(
        samplerate=sr,
        channels=_device_channels,
        dtype="int16",
        blocksize=chunk,
        device=_device_index,
        callback=_cb,
    ):
        while True:
            data = audio_q.get()
            rms = _rms(data)

            if not got_speech:
                if rms > config.SILENCE_THRESHOLD:
                    got_speech = True
                    frames.append(data)
            else:
                frames.append(data)
                if rms < config.SILENCE_THRESHOLD:
                    silent_count += 1
                    if silent_count >= sil_frames:
                        break
                else:
                    silent_count = 0
                
                if len(frames) >= max_frames:
                    break

    path = config.TEMP_AUDIO
    save_wav(b"".join(c.tobytes() for c in frames), path)
    log.info(f"Command audio saved → {path}")
    return path


def save_wav(audio_bytes: bytes, path: str):
    """Save raw int16 PCM bytes as a WAV file (always mono)."""
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)      # always mono (we extract channel 0)
        wf.setsampwidth(2)      # 16-bit
        wf.setframerate(config.SAMPLE_RATE)
        wf.writeframes(audio_bytes)
