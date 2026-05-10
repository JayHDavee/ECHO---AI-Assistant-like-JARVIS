# ECHO — Voice-Controlled OS Agent for Windows

```
  ███████╗ ██████╗██╗  ██╗ ██████╗
  ██╔════╝██╔════╝██║  ██║██╔═══██╗
  █████╗  ██║     ███████║██║   ██║
  ██╔══╝  ██║     ██╔══██║██║   ██║
  ███████╗╚██████╗██║  ██║╚██████╔╝
  ╚══════╝ ╚═════╝╚═╝  ╚═╝ ╚═════╝
```

ECHO is a voice assistant that runs on Windows and lets you control your computer with natural speech. You talk to it, it figures out what you want (using Google's Gemini as its brain), and then actually does it — opens apps, changes volume, searches the web, takes screenshots, whatever. Think of it like a JARVIS clone that sits on your desktop.

The speech recognition runs locally through OpenAI's Whisper, the text-to-speech is fully offline via pyttsx3, and the NLU (natural language understanding) is handled by Gemini's function calling API. So the only part that needs internet is the Gemini calls — everything else works offline.

---

## How It Works

The pipeline is pretty straightforward:

```
Microphone (16kHz mono)
    │
    ▼
Audio Recorder (sounddevice)
  ├── Waits for speech (RMS energy detection)
  ├── Records until silence is detected
  └── Saves as temp WAV
    │
    ▼
Whisper STT (base model, local)
  └── Transcribes audio → text
    │
    ▼
Gemini AI Brain (cloud)
  ├── Understands natural language
  ├── Decides: is this a system command or a question?
  ├── If command → returns a function call (open_app, set_volume, etc.)
  └── If question → returns a conversational text response
    │
    ▼
Action Executor
  ├── Opens applications (subprocess)
  ├── Opens URLs (webbrowser)
  ├── Sets exact volume % (pycaw)
  ├── Takes screenshots (PowerShell)
  ├── System controls (shutdown, lock, sleep, etc.)
  └── And more...
    │
    ▼
TTS Speaker (pyttsx3, offline)
  └── Speaks the result out loud
    │
    ▼
  loops back to listening
```

ECHO runs in an always-listening mode. As soon as you launch it, it continuously records, waiting for speech. When it detects you talking (based on audio energy/RMS threshold), it records your command, transcribes it, sends it to Gemini, executes whatever Gemini decides, and speaks back the result. Then it goes right back to listening.

---

## What Can It Do?

Since Gemini handles the intent parsing, you don't need to memorize specific command phrases. Just talk naturally.

**System Control:**
- "shut down the computer" / "restart" / "put it to sleep"
- "lock the screen"
- "log out"

**Volume:**
- "set the volume to 40" (exact percentage via pycaw)
- "turn the volume up" / "volume down"
- "mute" / "unmute"

**Applications:**
- "open chrome" / "open notepad" / "launch spotify"
- "open discord" / "open vscode" / "open task manager"
- Basically anything listed in `config.py → APP_PATHS`

**Websites:**
- "open youtube" / "open github" / "open netflix"
- "go to chatgpt" / "open gmail"
- Anything in `config.py → URL_MAPPINGS`

**Search:**
- "search for how to invert a binary tree"
- "search youtube for lofi hip hop"

**Utility:**
- "what time is it" / "what's the date"
- "take a screenshot" (saved to `Desktop/ECHO_Screenshots/`)

**General Questions:**
- "who was the first person on the moon"
- "explain quantum computing in simple terms"
- Anything Gemini can answer — it responds conversationally, and ECHO speaks it out loud.

**Easter Eggs:**
- Saying "daddy's home" or "wake up daddy" triggers a special welcome sequence.

---

## Project Structure

```
ECHO/
├── main.py                    # entry point — main command loop
├── config.py                  # all settings, API keys, paths, thresholds
├── calibrate.py               # (placeholder) mic calibration utility
├── requirements.txt           # python dependencies
│
├── parser/
│   ├── gemini_agent.py        # Gemini-powered NLU with function calling
│   └── intent_parser.py       # legacy rule-based parser (kept as fallback reference)
│
├── executor/
│   └── actions.py             # maps parsed intents to real OS operations
│
├── stt/
│   └── whisper_engine.py      # Whisper model loading & transcription (tiny + base)
│
├── tts/
│   └── speaker.py             # pyttsx3 wrapper, handles SAPI5 hang bug
│
├── wakeword/
│   └── oww_listener.py        # energy VAD wake word detection + Whisper validation
│
├── utils/
│   ├── recorder.py            # sounddevice-based audio recording with silence detection
│   └── logger.py              # colored console + rotating file logger
│
└── logs/
    └── echo.log               # runtime log (auto-rotated at 2MB)
```

### Quick file-by-file breakdown:

**`main.py`** — The main loop. Initializes all modules (speaker, executor, whisper), then enters an infinite loop: record → transcribe → parse via Gemini → execute → speak result → repeat. Filters out common Whisper hallucinations (it sometimes "hears" things like "thank you" or "subscribe" on background noise). Handles `Ctrl+C` for clean shutdown.

**`config.py`** — Single place for every tunable parameter. Audio sample rate, silence thresholds, Whisper model sizes, TTS voice settings, app paths for Windows, URL aliases, Gemini API key, screenshot save directory. If you need to change anything about how ECHO behaves, this is where you go.

**`parser/gemini_agent.py`** — The brain. Configures a Gemini model with a system prompt (telling it to act like JARVIS) and a set of tool functions (`open_application`, `open_website`, `search_web`, `set_system_volume`, `get_current_time`, `take_screenshot`, `lock_computer_screen`). When you say something, it sends the transcript to Gemini. If Gemini decides a tool should be called, it returns the function call which gets mapped to an executor action. If it's just a conversational question, Gemini answers in plain text. Has a fallback model chain (`gemini-2.5-flash → gemini-2.0-flash → gemini-2.0-flash-lite → gemini-2.5-flash-lite`) and automatic retry with exponential backoff for rate-limit errors.

**`parser/intent_parser.py`** — The original rule-based parser from v1. Uses regex patterns to match commands like "open chrome", "volume up", "what time is it". Still in the codebase but not used in the current main loop (Gemini replaced it). Kept around as a reference and potential offline fallback.

**`executor/actions.py`** — Takes a parsed intent dict (`{"action": "...", "payload": {...}}`) and dispatches it. Uses `subprocess` for launching apps, `webbrowser` for URLs, `pycaw` for precise volume control on Windows (sets exact percentage through the Windows audio API), PowerShell for screenshots, and standard Windows commands for shutdown/restart/lock/sleep. Every action returns a string that gets spoken by TTS.

**`stt/whisper_engine.py`** — Thin wrapper around OpenAI's Whisper. Loads models lazily (first call triggers download), caches them in memory. Two functions: `transcribe_wake()` (uses the `tiny` model for fast wake word checks) and `transcribe_command()` (uses the `base` model for full accuracy on commands).

**`tts/speaker.py`** — Wraps pyttsx3 for offline text-to-speech. Creates a fresh engine instance for every `speak()` call because of a well-known Windows SAPI5 bug where `runAndWait()` hangs on the second call if you reuse the engine. Thread-safe via a lock, has both sync and async speak methods.

**`utils/recorder.py`** — Records audio from the microphone using `sounddevice`. Auto-detects a working input device at import time (tries the configured device first, then scans all devices). Records until it detects silence (RMS below threshold for a configurable duration) or hits the max recording time. Always outputs mono 16kHz WAV regardless of how many channels the mic hardware has.

**`utils/logger.py`** — Sets up Python's `logging` module with colored console output (ANSI escape codes) and a rotating file handler that writes to `logs/echo.log`. Forces UTF-8 stdout on Windows so emoji characters don't crash the terminal.

**`wakeword/oww_listener.py`** — Continuous background mic listener for wake word detection. Uses energy-based VAD (voice activity detection): counts consecutive loud frames to detect speech onset, then records until silence, and passes the clip through Whisper-tiny to check if it matches a configured wake phrase ("echo", "daddy's home", etc.). Has a cooldown period after a successful detection to avoid double-triggers.

---

## Setup

### Prerequisites

- **Python 3.10+** (tested on 3.12 and 3.14)
- **Windows 10 or 11**
- A working microphone
- A Google Gemini API key (free tier works fine)

### Installation

1. **Clone the repo:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/ECHO.git
   cd ECHO
   ```

2. **Install PyTorch (CPU only):**
   ```bash
   pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
   ```
   Skip this if you already have PyTorch installed. If you have an NVIDIA GPU and want faster Whisper inference, install the CUDA version instead from [pytorch.org](https://pytorch.org/get-started/locally/).

3. **Install the rest:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set your Gemini API key:**

   Open `config.py` and replace the `GEMINI_API_KEY` value with your own key. You can get one for free at [aistudio.google.com](https://aistudio.google.com/apikey).

   ```python
   GEMINI_API_KEY = "your-api-key-here"
   ```

5. **Check your mic device index:**

   Run this to see your audio devices:
   ```bash
   python -c "import sounddevice; print(sounddevice.query_devices())"
   ```
   Find your microphone in the list, note the index number, and update `DEVICE_INDEX` in `config.py` if needed. The recorder will also try to auto-detect a working device if the configured one doesn't work.

6. **Run it:**
   ```bash
   python main.py
   ```

On first run, Whisper will download its models (~150MB for base). After that, it's cached locally.

---

## Configuration

Everything lives in `config.py`. Here's what you might want to tweak:

| Setting | What it does | Default |
|---|---|---|
| `GEMINI_API_KEY` | Your Google Gemini API key | (set your own) |
| `DEVICE_INDEX` | Which microphone to use (see `sounddevice.query_devices()`) | `1` |
| `WHISPER_COMMAND_MODEL` | Whisper model for commands. `"small"` = better accuracy but slower | `"base"` |
| `WHISPER_WAKE_MODEL` | Whisper model for wake word checks. Keep this small | `"tiny"` |
| `SILENCE_THRESHOLD` | RMS level below which audio counts as silence. Lower = more sensitive | `150` |
| `SILENCE_DURATION` | How many seconds of silence before recording stops | `1.8` |
| `COMMAND_DURATION` | Max recording time in seconds | `6` |
| `TTS_RATE` | Speech speed in words per minute | `185` |
| `TTS_VOICE` | Which system voice to use (0 = first, 1 = second, etc.) | `0` |
| `APP_PATHS` | Dictionary mapping app names → executable paths | (see config.py) |
| `URL_MAPPINGS` | Dictionary mapping site names → URLs | (see config.py) |

### Adding new apps

Just add them to `APP_PATHS` in `config.py`:

```python
APP_PATHS = {
    # ... existing apps ...
    "obs":      r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
    "vlc":      r"C:\Program Files\VideoLAN\VLC\vlc.exe",
}
```

Then just say "open obs" or "launch vlc" and ECHO will handle it.

### Adding new websites

Same idea with `URL_MAPPINGS`:

```python
URL_MAPPINGS = {
    # ... existing sites ...
    "stackoverflow": "https://stackoverflow.com",
    "figma":         "https://figma.com",
}
```

---

## Gemini Model Fallback

The Gemini integration uses a fallback chain to handle rate limits gracefully:

```
gemini-2.5-flash → gemini-2.0-flash → gemini-2.0-flash-lite → gemini-2.5-flash-lite
```

If the current model returns a 429 (rate limit), ECHO automatically switches to the next model in the chain. If all models are rate-limited, it retries with exponential backoff (5s, 10s, 20s). If everything fails, it tells you the API is temporarily unavailable instead of crashing.

---

## Dependencies

| Package | Purpose |
|---|---|
| `openai-whisper` | Local speech-to-text (no cloud needed) |
| `torch`, `torchaudio` | Whisper's backend |
| `sounddevice` | Mic recording (replaces PyAudio, works on Python 3.14) |
| `pyttsx3` | Offline text-to-speech (uses Windows SAPI5) |
| `google-generativeai` | Gemini API for natural language understanding |
| `pycaw` | Windows audio API for precise volume control |
| `numpy`, `scipy` | Audio processing (RMS calculation, etc.) |
| `openwakeword` | Wake word detection models (used in the wake word listener) |

---

## Troubleshooting

**"No audio device found" / PortAudioError:**
Check that your mic is plugged in and set as the default recording device in Windows Sound Settings. Run `python -c "import sounddevice; print(sounddevice.query_devices())"` to see what devices are available. Update `DEVICE_INDEX` in `config.py` to match your mic.

**ECHO hears phantom commands:**
Whisper sometimes hallucinates on background noise — it'll "hear" things like "thank you" or "subscribe" when nobody's talking. ECHO filters out the most common ones (see `HALLUCINATIONS` in `main.py`). If it keeps picking up specific phantom phrases, add them to that set. You can also raise `SILENCE_THRESHOLD` in `config.py` to make it harder for ambient noise to trigger recording.

**Commands aren't recognized accurately:**
Switch to a larger Whisper model. In `config.py`, change `WHISPER_COMMAND_MODEL = "small"` (or `"medium"` if your machine can handle it). Bigger models are slower but more accurate.

**App won't open:**
ECHO needs the exact path to the `.exe` file. Check `APP_PATHS` in `config.py` and make sure the paths match where things are actually installed on your system.

**Gemini API errors / "quota exhausted":**
The free tier has rate limits. ECHO handles this with automatic model fallback and retry, but if you're hitting limits constantly, you might need to wait a bit or upgrade to a paid Gemini tier.

**TTS hangs or crashes:**
The pyttsx3 SAPI5 engine on Windows has a known bug where it hangs on repeated calls. ECHO works around this by creating a fresh engine per `speak()` call. If it still hangs, try changing `TTS_VOICE` in `config.py` to use a different system voice.

---

## Known Limitations

- **Windows only** for now. The executor actions (volume control, shutdown, screenshots) use Windows-specific APIs and PowerShell. The core pipeline (Whisper + Gemini + TTS) would work cross-platform with some executor modifications.
- **Gemini needs internet.** The speech recognition and TTS are fully offline, but the NLU brain requires a Gemini API call. The old rule-based parser (`parser/intent_parser.py`) is still in the codebase if you want a fully offline fallback.
- **Single-turn commands.** ECHO doesn't maintain multi-turn conversation context right now — each command is processed independently.
- **No custom wake word training.** The energy VAD + Whisper approach works but isn't as power-efficient as a dedicated wake word model would be.

---

## License

This project is for personal/educational use. Do whatever you want with it.
