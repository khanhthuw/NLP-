"""
Shared Groq API utilities — rate-limit handling.
"""
import re
import time


def parse_retry_after(error_message: str) -> float:
    """
    Parse 'Please try again in Xs' / 'in XmYs' from a Groq 429 error message.
    Returns seconds to wait (+ 2s buffer). Defaults to 30s if not parseable.
    """
    # Match patterns like: "14.13s", "1m30s", "17m40.127999999s"
    m = re.search(r'try again in\s+((?:\d+m)?[\d.]+s)', error_message)
    if not m:
        return 30.0
    raw = m.group(1)
    seconds = 0.0
    mins = re.search(r'(\d+)m', raw)
    secs = re.search(r'([\d.]+)s', raw)
    if mins:
        seconds += int(mins.group(1)) * 60
    if secs:
        seconds += float(secs.group(1))
    return seconds + 2.0  # small buffer


def handle_429(e: Exception, context: str = "") -> float:
    """
    Log and return the number of seconds to sleep for a 429 error.
    """
    msg = str(e)
    wait = parse_retry_after(msg)
    label = f"[{context}] " if context else ""
    print(f"{label}Rate limit 429 — sleeping {wait:.1f}s…")
    return wait
