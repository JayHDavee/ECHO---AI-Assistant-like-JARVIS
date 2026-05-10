"""
ECHO — Text-to-Speech
Wraps pyttsx3 for offline voice output.
Re-initializes the engine per call to avoid the Windows SAPI5 hang bug.
"""

import pyttsx3
import threading
from utils.logger import get_logger
import config

log = get_logger("TTS")


class Speaker:
    """Reliable offline TTS using pyttsx3.
    
    Creates a fresh engine instance for each speak() call to avoid the
    well-known Windows SAPI5 bug where runAndWait() hangs after the
    first invocation.
    """

    def __init__(self):
        self._lock = threading.Lock()
        # Do a test init to log the voice name
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")
        if voices and config.TTS_VOICE < len(voices):
            log.info(f"TTS voice: {voices[config.TTS_VOICE].name}")
        engine.stop()
        del engine

    def _make_engine(self):
        """Create a fresh pyttsx3 engine with configured properties."""
        engine = pyttsx3.init()
        engine.setProperty("rate",   config.TTS_RATE)
        engine.setProperty("volume", config.TTS_VOLUME)
        voices = engine.getProperty("voices")
        if voices and config.TTS_VOICE < len(voices):
            engine.setProperty("voice", voices[config.TTS_VOICE].id)
        return engine

    def speak(self, text: str):
        """Speak text synchronously (blocks until done).
        
        Creates a fresh engine each call to prevent the SAPI5 hang bug.
        """
        if not text or not text.strip():
            return
        log.info(f"[ECHO] {text}")
        print(f"\n  🔊  ECHO: {text}\n")
        with self._lock:
            try:
                engine = self._make_engine()
                engine.say(text)
                engine.runAndWait()
                engine.stop()
                del engine
            except Exception as e:
                log.error(f"TTS error: {e}")

    def speak_async(self, text: str):
        """Speak without blocking the caller."""
        t = threading.Thread(target=self.speak, args=(text,), daemon=True)
        t.start()
        return t
