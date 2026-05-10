"""
ECHO — Main Entry Point
The heartbeat of the JARVIS experience.

Pipeline:
  Mic → Record command → Whisper-base STT
      → Gemini AI Brain → Action Executor → TTS response
      → Back to listening
"""

import sys
import os
import time

# ── Make sure root is on PYTHONPATH ──────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.logger        import get_logger
from tts.speaker         import Speaker
from stt.whisper_engine  import transcribe_command
from parser.gemini_agent import parse_with_ai as parse
from executor.actions    import ActionExecutor
from utils.recorder      import record_command
import config

log = get_logger("ECHO")

# ─────────────────────────────────────────────
BANNER = r"""
  ███████╗ ██████╗██╗  ██╗ ██████╗
  ██╔════╝██╔════╝██║  ██║██╔═══██╗
  █████╗  ██║     ███████║██║   ██║
  ██╔══╝  ██║     ██╔══██║██║   ██║
  ███████╗╚██████╗██║  ██║╚██████╔╝
  ╚══════╝ ╚═════╝╚═╝  ╚═╝ ╚═════╝
  Offline Voice OS Agent  |  JARVIS Edition
  ALWAYS LISTENING MODE
  Just say your commands! (e.g. "open chrome")
  Press Ctrl+C to exit.
"""

# Common Whisper hallucinations to ignore
HALLUCINATIONS = frozenset([
    "you", "thank you", "thanks", "bye", "goodbye",
    "ok", "okay", "test", "testing", "the end",
    "thanks for watching", "subscribe", "like and subscribe",
    "so", "um", "uh", "hmm", "huh",
])


def _is_hallucination(transcript: str) -> bool:
    """Check if Whisper produced a hallucination on background noise."""
    cleaned = transcript.lower().strip()
    for char in ".,!?;:":
        cleaned = cleaned.replace(char, "")
    return cleaned in HALLUCINATIONS


def run():
    print(BANNER)
    log.info("Booting ECHO…")

    # ── Initialise all modules ────────────────────────────────────
    speaker  = Speaker()
    executor = ActionExecutor(speaker)

    speaker.speak("ECHO online. All systems initialised. I'm ready, Sir.")

    # ── Pre-load Whisper models (avoids first-command delay) ──────
    log.info("Pre-loading Whisper models…")
    from stt.whisper_engine import transcribe_command as _tc
    log.info("Whisper models ready ✓")

    # ── Main loop ─────────────────────────────────────────────────
    while True:
        try:
            # ── Record command ────────────────────────────────────
            log.info("🎙 Listening for a command…")
            audio_path = record_command()

            if not audio_path:
                continue

            # ── STT (full accuracy) ───────────────────────────────
            transcript = transcribe_command(audio_path)

            if not transcript or len(transcript.strip()) < 3:
                continue

            # Filter hallucinations
            if _is_hallucination(transcript):
                log.debug(f"Ignoring likely Whisper hallucination: '{transcript}'")
                continue

            print(f"\n  🎤  You said: \"{transcript}\"\n")

            # ── Special Sequence ──────────────────────────────────
            if "daddy's home" in transcript or "wake up daddy" in transcript:
                print("\n" + "="*60)
                print("  🏠  DADDY'S HOME SEQUENCE ACTIVATED")
                print("="*60 + "\n")
                speaker.speak("WELCOME HOME, SIR! All systems are online and standing by.")
                speaker.speak("How may I assist you today, Sir?")
                continue

            # ── Parse intent via Gemini ───────────────────────────
            intent = parse(transcript)

            if intent["action"] == "unknown":
                log.info("Ignoring unknown speech...")
                continue

            if intent["action"] == "cancel":
                speaker.speak("Understood. Standing by, Sir.")
                continue

            # ── Execute + respond ─────────────────────────────────
            if intent["action"] != "ai_response":
                speaker.speak("Right away, Sir.")

            result = executor.execute(intent)

            if result:
                speaker.speak(result)

            log.info(f"Command cycle complete. Returning to idle.\n{'─'*60}")

        except KeyboardInterrupt:
            print("\n")
            log.info("Shutdown requested by user.")
            speaker.speak("Shutting down. It was an honour, Sir. Goodbye.")
            sys.exit(0)

        except Exception as e:
            log.error(f"Error in command loop: {e}", exc_info=True)
            speaker.speak("I encountered an error, Sir, but I'm still operational. Standing by.")
            time.sleep(1)  # Brief pause before resuming
            continue


if __name__ == "__main__":
    run()
