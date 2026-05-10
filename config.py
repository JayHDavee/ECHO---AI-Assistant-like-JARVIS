"""
ECHO — Configuration
All tuneable parameters live here. Edit this file to customize behavior.
"""

import os
import getpass

# ─────────────────────────────────────────────
# API KEYS
# ─────────────────────────────────────────────
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyBTYMTFQgBrCxTgwUrkkk0UfhFErlYnups")

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR    = os.path.join(BASE_DIR, "logs")
TEMP_AUDIO  = os.path.join(BASE_DIR, "temp_command.wav")
TEMP_WAKE   = os.path.join(BASE_DIR, "temp_wake.wav")
DEVICE_INDEX = 1      # Microphone Array (Intel Smart Sound) — 4 input channels

USERNAME = getpass.getuser()

# ─────────────────────────────────────────────
# WAKE WORD (openWakeWord)
# ─────────────────────────────────────────────
# OWW pre-trained models used as a lightweight speech pre-filter.
# Whisper then validates the EXACT wake phrase.
OWW_MODELS      = ["hey_jarvis"]   # pre-built model downloaded automatically
OWW_THRESHOLD   = 0.3              # lower = more sensitive pre-filter
OWW_FRAMEWORK   = "onnx"

# Phrases Whisper must detect to actually wake ECHO
WAKE_PHRASES = {
    "echo": {
        "response": "Yes? I'm listening, Sir.",
        "mode": "standard",
    },
    "wake up daddy": {
        "response": "WELCOME HOME, SIR! All systems are online and standing by.",
        "mode": "daddy_home",
    },
    "daddy's home": {
        "response": "WELCOME HOME, SIR! All systems are online and standing by.",
        "mode": "daddy_home",
    }
}

# ─────────────────────────────────────────────
# AUDIO
# ─────────────────────────────────────────────
SAMPLE_RATE       = 16000   # Hz  (Whisper + OWW both require 16kHz)
CHANNELS          = 1
OWW_CHUNK         = 1280    # samples per OWW frame (~80ms)
PRE_BUFFER_SEC    = 1.5     # seconds of audio kept before OWW fires
COMMAND_DURATION  = 6       # max seconds to record a command
SILENCE_THRESHOLD = 150     # RMS below this = silence  (device 5 max=444, ambient~0)
SILENCE_DURATION  = 1.8     # seconds of silence = end of command

# ─────────────────────────────────────────────
# SPEECH-TO-TEXT (Whisper)
# ─────────────────────────────────────────────
WHISPER_WAKE_MODEL    = "tiny"    # fast — used for wake phrase validation
WHISPER_COMMAND_MODEL = "base"    # accurate — used for full command recognition
STT_LANGUAGE          = "en"

# ─────────────────────────────────────────────
# TEXT-TO-SPEECH (pyttsx3)
# ─────────────────────────────────────────────
TTS_RATE   = 185    # words per minute
TTS_VOLUME = 1.0
TTS_VOICE  = 0      # 0=first system voice, 1=second, etc.

# ─────────────────────────────────────────────
# APPS  (Windows paths — update if needed)
# ─────────────────────────────────────────────
APP_PATHS = {
    "chrome":        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "firefox":       r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "notepad":       "notepad.exe",
    "calculator":    "calc.exe",
    "explorer":      "explorer.exe",
    "paint":         "mspaint.exe",
    "word":          r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel":         r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
    "powerpoint":    r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
    "vscode":        rf"C:\Users\{USERNAME}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "spotify":       rf"C:\Users\{USERNAME}\AppData\Roaming\Spotify\Spotify.exe",
    "discord":       rf"C:\Users\{USERNAME}\AppData\Local\Discord\app-*/Discord.exe",
    "terminal":      "wt.exe",
    "cmd":           "cmd.exe",
    "task manager":  "taskmgr.exe",
    "control panel": "control.exe",
    "settings":      "ms-settings:",
    "snipping tool": "snippingtool.exe",
}

# ─────────────────────────────────────────────
# URLs
# ─────────────────────────────────────────────
URL_MAPPINGS = {
    "chatgpt":    "https://chat.openai.com",
    "youtube":    "https://youtube.com",
    "google":     "https://google.com",
    "github":     "https://github.com",
    "gmail":      "https://mail.google.com",
    "netflix":    "https://netflix.com",
    "reddit":     "https://reddit.com",
    "twitter":    "https://twitter.com",
    "instagram":  "https://instagram.com",
    "linkedin":   "https://linkedin.com",
    "whatsapp":   "https://web.whatsapp.com",
    "maps":       "https://maps.google.com",
    "drive":      "https://drive.google.com",
    "meet":       "https://meet.google.com",
    "spotify":    "https://open.spotify.com",
}

# ─────────────────────────────────────────────
# SCREENSHOT
# ─────────────────────────────────────────────
SCREENSHOT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "ECHO_Screenshots")
