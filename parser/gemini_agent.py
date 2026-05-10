"""
ECHO — Gemini AI Brain
Handles natural language understanding and function calling.
Converts transcript -> structured OS action OR text response.

Includes:
  - Automatic retry with exponential backoff on 429 rate-limit errors
  - Fallback model chain (flash → flash-lite)
  - Conversational memory via chat session
"""

import time
import google.generativeai as genai
from utils.logger import get_logger
import config

log = get_logger("Gemini")

# Configure Gemini
genai.configure(api_key=config.GEMINI_API_KEY)

# ── Tool function declarations ────────────────────────────────────

def open_application(app_name: str) -> dict:
    """
    Opens an application installed on the Windows PC.
    Args:
        app_name: The name of the app to open (e.g. 'chrome', 'notepad', 'spotify', 'discord')
    """
    return {"action": "open_app", "payload": {"target": app_name}}

def open_website(url: str) -> dict:
    """
    Opens a website in the default browser. Use this if the user asks to open a website, but NOT for applications.
    Args:
        url: The website name or alias (e.g. 'chatgpt', 'youtube', 'google', 'netflix')
    """
    return {"action": "open_url", "payload": {"target": url}}

def search_web(query: str) -> dict:
    """
    Searches Google for a specific query.
    Args:
        query: What to search for.
    """
    return {"action": "search_google", "payload": {"target": query}}

def set_system_volume(level: int) -> dict:
    """
    Sets the system volume to an exact percentage.
    Args:
        level: An integer between 0 and 100 representing the desired volume percentage.
    """
    return {"action": "set_volume", "payload": {"level": level}}

def get_current_time() -> dict:
    """
    Returns the current time.
    """
    return {"action": "tell_time", "payload": {}}

def take_screenshot() -> dict:
    """
    Takes a screenshot of the PC screen and saves it.
    """
    return {"action": "screenshot", "payload": {}}

def lock_computer_screen() -> dict:
    """
    Locks the computer screen immediately.
    """
    return {"action": "lock_screen", "payload": {}}


TOOLS = [
    open_application,
    open_website,
    search_web,
    set_system_volume,
    get_current_time,
    take_screenshot,
    lock_computer_screen
]

SYSTEM_INSTRUCTION = """\
You are ECHO, an elite AI assistant modeled after JARVIS from Iron Man.
You power a Windows computer and respond to voice commands.
You receive text transcripts of what the user said.

RULES:
1. If the user asks you to control the computer (open apps, websites, change volume, search, screenshot, lock, etc.), you MUST call the corresponding tool function. Do NOT respond with text when a tool call is appropriate.
2. If the user asks a general knowledge question, wants to chat, or asks something that no tool can handle, respond naturally and concisely as JARVIS would — witty, professional, and brief.
3. For apps like "Google Chrome", use open_application('chrome'). Only use open_website for actual website names.
4. NEVER use markdown formatting (no **bold**, *italics*, #headers, bullet points, etc.) because your response will be read aloud by a text-to-speech engine. Use only plain, conversational English.
5. Keep responses concise — ideally 1-3 sentences — since they are spoken out loud.
6. Always address the user respectfully. You may call them "Sir".
"""

# ── Model initialization with fallback chain ──────────────────────

MODEL_CHAIN = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-2.5-flash-lite"]

_chat_session = None
_active_model_name = None


def _init_model(model_name: str):
    """Initialize a Gemini model and create a chat session."""
    global _chat_session, _active_model_name
    try:
        model = genai.GenerativeModel(
            model_name=model_name,
            tools=TOOLS,
            system_instruction=SYSTEM_INSTRUCTION,
        )
        _chat_session = model.start_chat(enable_automatic_function_calling=False)
        _active_model_name = model_name
        log.info(f"Gemini model '{model_name}' initialized with chat session ✓")
        return True
    except Exception as e:
        log.error(f"Failed to initialize Gemini model '{model_name}': {e}")
        return False


def _ensure_model():
    """Make sure we have a working model, trying the fallback chain."""
    global _chat_session
    if _chat_session is not None:
        return True
    for model_name in MODEL_CHAIN:
        if _init_model(model_name):
            return True
    log.critical("All Gemini models failed to initialize!")
    return False


# Initialize on import
_ensure_model()

# ── Rate-limit aware API call ─────────────────────────────────────

MAX_RETRIES = 3
BASE_RETRY_DELAY = 5  # seconds


def _call_gemini(text: str, attempt: int = 0):
    """
    Send message to Gemini with retry on 429 rate-limit errors.
    Returns the response object or None.
    """
    global _chat_session, _active_model_name

    if not _ensure_model():
        return None

    try:
        response = _chat_session.send_message(text)
        return response

    except Exception as e:
        error_str = str(e)
        is_rate_limit = "429" in error_str or "quota" in error_str.lower()
        is_resource_exhausted = "ResourceExhausted" in error_str

        if is_rate_limit or is_resource_exhausted:
            # Try next model in the chain
            current_idx = MODEL_CHAIN.index(_active_model_name) if _active_model_name in MODEL_CHAIN else -1
            next_idx = current_idx + 1

            if next_idx < len(MODEL_CHAIN):
                fallback = MODEL_CHAIN[next_idx]
                log.warning(f"Rate limited on '{_active_model_name}'. Switching to fallback '{fallback}'...")
                _chat_session = None  # Force re-init
                if _init_model(fallback):
                    return _call_gemini(text, attempt=0)

            # All models exhausted — retry with delay
            if attempt < MAX_RETRIES:
                delay = BASE_RETRY_DELAY * (2 ** attempt)
                log.warning(f"Rate limited (attempt {attempt + 1}/{MAX_RETRIES}). Retrying in {delay}s...")
                time.sleep(delay)
                return _call_gemini(text, attempt + 1)
            else:
                log.error(f"Gemini rate limit exceeded after {MAX_RETRIES} retries. All models exhausted.")
                return None
        else:
            log.error(f"Gemini API error: {e}")
            # Reset chat session on non-rate-limit errors (might be stale)
            _chat_session = None
            if attempt < 1:
                _ensure_model()
                return _call_gemini(text, attempt + 1)
            return None


# ── Tool name → intent mapping ────────────────────────────────────

TOOL_MAP = {
    "open_application":     lambda args: {"action": "open_app",       "payload": {"target": args.get("app_name", "")}},
    "open_website":         lambda args: {"action": "open_url",       "payload": {"target": args.get("url", "")}},
    "search_web":           lambda args: {"action": "search_google",  "payload": {"target": args.get("query", "")}},
    "set_system_volume":    lambda args: {"action": "set_volume",     "payload": {"level": args.get("level", 50)}},
    "get_current_time":     lambda args: {"action": "tell_time",      "payload": {}},
    "take_screenshot":      lambda args: {"action": "screenshot",     "payload": {}},
    "lock_computer_screen": lambda args: {"action": "lock_screen",    "payload": {}},
}


def parse_with_ai(text: str) -> dict:
    """
    Sends the user's transcript to Gemini.
    Returns a dict with format:
    {"action": "ai_response", "payload": {"text": "..."}} OR
    {"action": tool_name, "payload": {...}}
    """
    log.info(f"Sending to Gemini: '{text}'")

    response = _call_gemini(text)

    if response is None:
        return {
            "action": "ai_response",
            "payload": {"text": "My connection to the Gemini servers is temporarily unavailable, Sir. "
                                "The API quota may be exhausted. Please try again in a moment."}
        }

    try:
        # Check if Gemini decided to call a function
        if response.parts and response.parts[0].function_call:
            fc = response.parts[0].function_call
            function_name = fc.name
            args = {k: v for k, v in fc.args.items()}

            log.info(f"Gemini chose tool: {function_name} with args: {args}")

            mapper = TOOL_MAP.get(function_name)
            if mapper:
                return mapper(args)
            else:
                log.warning(f"Unmapped tool from Gemini: {function_name}")
                return {"action": "unknown", "payload": {"text": f"Unmapped tool: {function_name}"}}

        # If no tool called, it's a direct text response
        elif response.text:
            log.info("Gemini generated text response.")
            return {"action": "ai_response", "payload": {"text": response.text.strip()}}

    except Exception as e:
        log.error(f"Error parsing Gemini response: {e}")
        return {"action": "ai_response", "payload": {"text": "I had trouble understanding the response from my AI core, Sir."}}

    return {"action": "unknown", "payload": {"text": text}}
