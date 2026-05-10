"""
ECHO — Wake Word Listener (Energy VAD edition)
Uses RMS energy VAD to detect speech, then Whisper-tiny validates
the exact wake phrase. Works for "ECHO" and "WAKE UP DADDY'S HOME"
with zero model training needed.
"""

import collections
import queue
import numpy as np
import sounddevice as sd

from utils.logger       import get_logger
from utils.recorder     import save_wav
from stt.whisper_engine import transcribe_wake
import config

log = get_logger("WakeWord")

# consecutive loud chunks needed to trigger recording
SPEECH_ONSET_FRAMES  = 3    # ~240ms
# consecutive quiet chunks needed to stop recording
SPEECH_OFFSET_FRAMES = 8    # ~640ms


def _rms(chunk: np.ndarray) -> float:
    return float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))


class WakeWordListener:
    """
    Streams mic audio continuously.
    Energy VAD detects speech onset -> records clip -> Whisper validates phrase.
    Yields (phrase_key, response, mode) on confirmed wake phrase.
    """

    def __init__(self):
        self._audio_q = queue.Queue()

        pre_frames = int(config.SAMPLE_RATE * config.PRE_BUFFER_SEC / config.OWW_CHUNK)
        self._pre_buf = collections.deque(maxlen=pre_frames)

        self.stream = sd.InputStream(
            samplerate=config.SAMPLE_RATE,
            channels=config.CHANNELS,
            dtype="int16",
            blocksize=config.OWW_CHUNK,
            device=config.DEVICE_INDEX,
            callback=self._audio_callback,
        )
        self.stream.start()
        log.info("Mic stream started (Energy VAD mode) ✓")

    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            log.debug(f"Audio status: {status}")
        self._audio_q.put(indata[:, 0].copy())

    def _check_phrase(self, chunks):
        audio_bytes = b"".join(c.tobytes() for c in chunks)
        save_wav(audio_bytes, config.TEMP_WAKE)
        text = transcribe_wake(config.TEMP_WAKE)

        if not text:
            return None

        for phrase_key, info in config.WAKE_PHRASES.items():
            if phrase_key in text:
                log.info(f"Wake phrase confirmed: '{phrase_key}' in '{text}'")
                return phrase_key, info["response"], info["mode"]

        log.debug(f"Speech detected but no wake phrase in: '{text}'")
        return None

    def listen(self):
        """
        Generator. Yields (phrase_key, response, mode) on confirmed wake phrase.
        """
        log.info(
            "Listening for wake word...  "
            "(say 'ECHO' or 'WAKE UP DADDY\\'S HOME')"
        )

        loud_count  = 0
        quiet_count = 0
        recording   = False
        capture     = []
        cooldown    = False

        while True:
            chunk = self._audio_q.get()
            rms   = _rms(chunk)

            if cooldown:
                quiet_count += 1
                if quiet_count > 20:
                    cooldown    = False
                    quiet_count = 0
                continue

            if not recording:
                self._pre_buf.append(chunk)

                if rms > config.SILENCE_THRESHOLD:
                    loud_count += 1
                    if loud_count >= SPEECH_ONSET_FRAMES:
                        log.debug(f"Speech onset (RMS={rms:.0f}) -- capturing...")
                        recording   = True
                        loud_count  = 0
                        quiet_count = 0
                        capture     = list(self._pre_buf)
                else:
                    loud_count = max(0, loud_count - 1)

            else:
                capture.append(chunk)

                if rms < config.SILENCE_THRESHOLD:
                    quiet_count += 1
                    if quiet_count >= SPEECH_OFFSET_FRAMES:
                        recording   = False
                        quiet_count = 0
                        result      = self._check_phrase(capture)
                        capture     = []

                        if result:
                            cooldown = True
                            yield result
                else:
                    quiet_count = 0

                max_frames = int(config.SAMPLE_RATE * 4.0 / config.OWW_CHUNK)
                if len(capture) > max_frames:
                    recording = False
                    capture   = []
                    log.debug("Max wake-capture length reached -- resetting.")

    def close(self):
        self.stream.stop()
        self.stream.close()
        log.info("Audio stream closed.")
