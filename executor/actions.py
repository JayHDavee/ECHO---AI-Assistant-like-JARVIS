"""
ECHO — Action Executor
Dispatches parsed intents to real OS operations.
Windows-first with graceful stubs for unsupported actions.
"""

import os
import sys
import platform
import subprocess
import webbrowser
import glob
import datetime
import urllib.parse
from ctypes import cast, POINTER
try:
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    PYCAW_AVAILABLE = True
except ImportError:
    PYCAW_AVAILABLE = False

from utils.logger import get_logger
import config

log = get_logger("Executor")

IS_WINDOWS = platform.system() == "Windows"


class ActionExecutor:

    def __init__(self, speaker):
        self._speak = speaker.speak

    # ──────────────────────────────────────────────────────────────
    # Public dispatch
    # ──────────────────────────────────────────────────────────────

    def execute(self, intent: dict) -> str:
        """Run intent, return a human-readable result string for TTS."""
        action  = intent.get("action", "unknown")
        payload = intent.get("payload", {})

        handler = getattr(self, f"_do_{action}", None)
        if handler:
            try:
                return handler(payload)
            except Exception as e:
                log.error(f"Action '{action}' failed: {e}")
                return f"Sorry Sir, I encountered an error: {e}"
        else:
            return self._do_unknown(payload)

    # ──────────────────────────────────────────────────────────────
    # System commands
    # ──────────────────────────────────────────────────────────────

    def _do_shutdown_system(self, _):
        self._speak("Initiating shutdown sequence, Sir. Goodbye.")
        if IS_WINDOWS:
            subprocess.run(["shutdown", "/s", "/t", "5"])
        else:
            subprocess.run(["shutdown", "-h", "now"])
        return ""   # TTS already done

    def _do_restart_system(self, _):
        self._speak("Restarting system. I'll be right back, Sir.")
        if IS_WINDOWS:
            subprocess.run(["shutdown", "/r", "/t", "5"])
        else:
            subprocess.run(["reboot"])
        return ""

    def _do_sleep_system(self, _):
        if IS_WINDOWS:
            subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return "Putting the system to sleep, Sir."

    def _do_lock_screen(self, _):
        if IS_WINDOWS:
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
        return "Screen locked, Sir."

    def _do_log_out(self, _):
        if IS_WINDOWS:
            subprocess.run(["shutdown", "/l"])
        return "Logging out, Sir."

    # ──────────────────────────────────────────────────────────────
    # Precise Volume control (via pycaw)
    # ──────────────────────────────────────────────────────────────

    def _do_set_volume(self, payload):
        level = payload.get("level", 50)
        # Clamp between 0 and 100
        level = max(0, min(100, level))
        
        if IS_WINDOWS and PYCAW_AVAILABLE:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                
                # SetMasterVolumeLevelScalar takes a float between 0.0 and 1.0
                volume.SetMasterVolumeLevelScalar(level / 100.0, None)
                return f"Volume set to {level} percent, Sir."
            except Exception as e:
                log.error(f"Failed to set volume via pycaw: {e}")
                return "I was unable to adjust the volume, Sir."
        else:
            return "Precise volume control is not available on this system, Sir."

    def _do_volume_up(self, _):
        if IS_WINDOWS:
            # Simulate pressing volume-up key 5 times
            ps = (
                "for($i=0;$i -lt 5;$i++){"
                "$wsh=New-Object -ComObject wscript.shell;"
                "$wsh.SendKeys([char]175)}"
            )
            subprocess.run(["powershell", "-Command", ps], capture_output=True)
        return "Volume increased, Sir."

    def _do_volume_down(self, _):
        if IS_WINDOWS:
            ps = (
                "for($i=0;$i -lt 5;$i++){"
                "$wsh=New-Object -ComObject wscript.shell;"
                "$wsh.SendKeys([char]174)}"
            )
            subprocess.run(["powershell", "-Command", ps], capture_output=True)
        return "Volume decreased, Sir."

    def _do_toggle_mute(self, _):
        if IS_WINDOWS:
            ps = (
                "$wsh=New-Object -ComObject wscript.shell;"
                "$wsh.SendKeys([char]173)"
            )
            subprocess.run(["powershell", "-Command", ps], capture_output=True)
        return "Audio toggled, Sir."

    # ──────────────────────────────────────────────────────────────
    # Screenshot
    # ──────────────────────────────────────────────────────────────

    def _do_screenshot(self, _):
        os.makedirs(config.SCREENSHOT_DIR, exist_ok=True)
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(config.SCREENSHOT_DIR, f"echo_{ts}.png")
        if IS_WINDOWS:
            ps = f"Add-Type -Assembly System.Windows.Forms; [System.Windows.Forms.Screen] | Out-Null; $bmp = [System.Drawing.Bitmap]::new([System.Windows.Forms.Screen]::PrimaryScreen.Bounds.Width, [System.Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen(0,0,0,0,$bmp.Size); $bmp.Save('{path}')"
            # Simpler approach using PrintScreen + PowerShell clipboard
            ps_simple = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
                "$bmp = New-Object System.Drawing.Bitmap $s.Width,$s.Height;"
                "$g = [System.Drawing.Graphics]::FromImage($bmp);"
                "$g.CopyFromScreen($s.Location,[System.Drawing.Point]::Empty,$s.Size);"
                f"$bmp.Save('{path}');"
            )
            subprocess.run(["powershell", "-Command", ps_simple], capture_output=True)
        return f"Screenshot saved to your Desktop, Sir."

    # ──────────────────────────────────────────────────────────────
    # Time / Date
    # ──────────────────────────────────────────────────────────────

    def _do_tell_time(self, _):
        now = datetime.datetime.now()
        t   = now.strftime("%-I:%M %p") if sys.platform != "win32" else now.strftime("%I:%M %p").lstrip("0")
        return f"The current time is {t}, Sir."

    def _do_tell_date(self, _):
        now = datetime.datetime.now()
        return f"Today is {now.strftime('%A, %B %d, %Y')}, Sir."

    # ──────────────────────────────────────────────────────────────
    # Web search
    # ──────────────────────────────────────────────────────────────

    def _do_search_google(self, payload):
        query = payload.get("target", "")
        url   = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return f"Searching Google for '{query}', Sir."

    def _do_search_youtube(self, payload):
        query = payload.get("target", "")
        url   = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return f"Searching YouTube for '{query}', Sir."

    # ──────────────────────────────────────────────────────────────
    # Open URL
    # ──────────────────────────────────────────────────────────────

    def _do_open_url(self, payload):
        target = payload.get("target", "").lower().strip()
        url    = config.URL_MAPPINGS.get(target)
        if url:
            webbrowser.open(url)
            return f"Opening {target}, Sir."
        return f"Sorry Sir, I don't have a URL for '{target}'."

    # ──────────────────────────────────────────────────────────────
    # Open Application
    # ──────────────────────────────────────────────────────────────

    def _do_open_app(self, payload):
        target = payload.get("target", "").lower().strip()

        # Check URL aliases first (e.g. "open chatgpt")
        if target in config.URL_MAPPINGS:
            webbrowser.open(config.URL_MAPPINGS[target])
            return f"Opening {target} in your browser, Sir."

        # Lookup app path
        app_path = config.APP_PATHS.get(target)

        if app_path:
            # Resolve glob patterns (e.g. discord path with wildcard)
            if "*" in app_path:
                matches = glob.glob(app_path)
                app_path = matches[0] if matches else None

            if app_path and os.path.exists(app_path):
                subprocess.Popen([app_path])
                return f"Opening {target}, Sir."
            elif app_path:
                # Try running as a command (calc.exe, notepad.exe, etc.)
                subprocess.Popen(app_path, shell=True)
                return f"Launching {target}, Sir."

        # Fallback: try running the name directly as a shell command
        try:
            subprocess.Popen(target, shell=True)
            return f"Attempting to launch {target}, Sir."
        except Exception:
            return f"I couldn't find {target} on this system, Sir."

    # ──────────────────────────────────────────────────────────────
    # Cancel
    # ──────────────────────────────────────────────────────────────

    def _do_cancel(self, _):
        return "Understood, Sir. Cancelling."

    # ──────────────────────────────────────────────────────────────
    # AI Response / Unknown
    # ──────────────────────────────────────────────────────────────

    def _do_ai_response(self, payload):
        text = payload.get("text", "")
        # The executor just returns the text so main.py will speak it
        return text

    def _do_unknown(self, payload):
        text = payload.get("text", "")
        return f"I didn't quite catch that. You said: {text}"
