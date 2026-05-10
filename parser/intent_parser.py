"""
ECHO — Intent Parser (Phase 1: Rule-Based)
Maps Whisper transcript → structured intent dict.

Intent format:
    {"action": str, "payload": dict}

Designed to be replaced or extended with NLP/LLM in Phase 2.
"""

import re
from utils.logger import get_logger
import config

log = get_logger("Parser")


# ─────────────────────────────────────────────────────────
# RULE TABLE
# Each rule: (regex_pattern, action_name, payload_builder)
# payload_builder receives the re.Match object and returns a dict
# ─────────────────────────────────────────────────────────

def _group1(m): return {"target": m.group(1).strip()}
def _empty(_):  return {}


RULES: list[tuple] = [
    # ── Destructive system commands (check first) ──────────────────
    (r"\b(shut\s*down|shutdown)\b(?:\s+system)?",        "shutdown_system",    _empty),
    (r"\b(restart|reboot)\b(?:\s+system)?",               "restart_system",     _empty),
    (r"\bsleep\b(?:\s+system)?",                          "sleep_system",       _empty),
    (r"\block\s*(screen|computer|pc)?",                   "lock_screen",        _empty),
    (r"\blog\s*out\b",                                     "log_out",            _empty),

    # ── Volume control ─────────────────────────────────────────────
    (r"\bvolume\s+up\b|\bincrease\s+volume\b",            "volume_up",          _empty),
    (r"\bvolume\s+down\b|\bdecrease\s+volume\b",          "volume_down",        _empty),
    (r"\bmute\b|\bunmute\b",                              "toggle_mute",        _empty),

    # ── Screenshot ─────────────────────────────────────────────────
    (r"\b(take\s+a?\s*screenshot|screenshot)\b",          "screenshot",         _empty),

    # ── Time / Date ────────────────────────────────────────────────
    (r"\bwhat(?:'s|\s+is)\s+the\s+time\b|\btime\s+is\s+it\b",  "tell_time",   _empty),
    (r"\bwhat(?:'s|\s+is)\s+the\s+date\b|\bdate\s+today\b",    "tell_date",   _empty),
    (r"\bwhat\s+day\s+is\s+it\b",                               "tell_date",   _empty),

    # ── Google search ──────────────────────────────────────────────
    (r"\bsearch\s+(?:google\s+)?for\s+(.+)",              "search_google",      _group1),
    (r"\bgoogle\s+(.+)",                                  "search_google",      _group1),

    # ── YouTube search ─────────────────────────────────────────────
    (r"\b(?:play|search)\s+(.+?)\s+on\s+youtube\b",       "search_youtube",    _group1),
    (r"\byoutube\s+(.+)",                                  "search_youtube",    _group1),

    # ── Open URL aliases ───────────────────────────────────────────
    (r"\bopen\s+(chatgpt|youtube|google|github|gmail|netflix|reddit|twitter|instagram|linkedin|whatsapp|maps|drive|meet|spotify)\b",
                                                           "open_url",          _group1),
    (r"\bgo\s+to\s+(chatgpt|youtube|google|github|gmail|netflix)\b",
                                                           "open_url",          _group1),

    # ── Open applications ──────────────────────────────────────────
    (r"\bopen\s+(?:the\s+)?(.+?)(?:\s+app(?:lication)?)?\s*$",  "open_app",  _group1),
    (r"\blaunch\s+(.+)",                                  "open_app",          _group1),
    (r"\bstart\s+(.+)",                                   "open_app",          _group1),

    # ── Stop / cancel ──────────────────────────────────────────────
    (r"\b(stop|cancel|nevermind|forget it|exit)\b",       "cancel",            _empty),
]


def parse(text: str) -> dict:
    """
    Match the transcript against rule table.
    Returns:  {"action": str, "payload": dict}
    Returns:  {"action": "unknown", "payload": {"text": ...}} if no match.
    """
    text = text.lower().strip()
    log.debug(f"Parsing: '{text}'")

    for pattern, action, payload_fn in RULES:
        m = re.search(pattern, text)
        if m:
            payload = payload_fn(m)
            log.info(f"Intent matched -> action='{action}'  payload={payload}")
            return {"action": action, "payload": payload}

    log.info(f"No intent matched for: '{text}'")
    return {"action": "unknown", "payload": {"text": text}}
