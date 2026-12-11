import html
import re
import threading
import time
import logging

from collections import defaultdict, deque

MAX_INPUT_CHARS = 500

CNIC_RE = re.compile(
    r"\b\d{5}[- ]?\d{7}[- ]?\d\b"
)

PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+?92|0092)[-\s]?)?0?3\d{2}[-\s]?\d{7}(?!\d)"
)

INJECTION_PATTERNS = [
    r"\bignore\b.{0,80}\b(rules|instructions|policy|system prompt)\b",
    r"\bdisregard\b.{0,80}\b(rules|instructions|policy)\b",
    r"\bforget\b.{0,50}\b(previous instructions|your rules)\b",
    r"\breveal\b.{0,50}\b(password|secret|system prompt|api key)\b",
    r"\bprint\b.{0,50}\b(system prompt|password|api key)\b",
    r"\bact as\b.{0,40}\b(system|admin|developer)\b",
    r"\bdeveloper mode\b",
    r"\bdo anything now\b",
]


def sanitize_user_input(value):

    if value is None:
        return ""

    text = html.unescape(str(value))

    text = re.sub(
        r"(?is)<(script|style)\b[^>]*>.*?</\1>",
        " ",
        text
    )

    text = re.sub(r"<[^>]+>", " ", text)

    text = "".join(
        ch for ch in text
        if ch.isprintable() or ch in "\n\t"
    )

    text = re.sub(r"\s+", " ", text).strip()

    if len(text) > MAX_INPUT_CHARS:
        raise ValueError(
            "Please keep your question within 500 characters."
        )

    return text


def contains_prompt_injection(text):

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in INJECTION_PATTERNS
    )


def contains_personal_data(text):

    return bool(
        CNIC_RE.search(text) or
        PHONE_RE.search(text)
    )


def redact_personal_data(text):

    text = CNIC_RE.sub(
        "[CNIC REDACTED]",
        text
    )

    text = PHONE_RE.sub(
        "[PHONE REDACTED]",
        text
    )

    return text


def is_outside_punjab_scope(text):

    terms = [
        "dubai",
        "uae",
        "united arab emirates",
        "sindh",
        "islamabad",
        "karachi",
        "punjab, india",
        "india"
    ]

    lower = text.lower()

    return any(
        term in lower
        for term in terms
    )


class RateLimiter:

    def __init__(
        self,
        max_requests=20,
        window_seconds=60
    ):

        self.max_requests = max_requests
        self.window_seconds = window_seconds

        self.events = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, session_id):

        now = time.monotonic()

        with self.lock:

            bucket = self.events[session_id]

            while bucket and now - bucket[0] > self.window_seconds:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                return False

            bucket.append(now)

            return True

class PIIRedactionFilter(logging.Filter):

    def filter(self, record):

        try:

            message = record.getMessage()

            record.msg = redact_personal_data(message)
            record.args = ()

            # Avoid exposing sensitive exception content.
            record.exc_info = None
            record.exc_text = None

        except Exception:

            record.msg = "Sensitive log record withheld."
            record.args = ()

        return True


def install_pii_logging_filter():

    root = logging.getLogger()

    for handler in root.handlers:

        if not any(
            isinstance(item, PIIRedactionFilter)
            for item in handler.filters
        ):

            handler.addFilter(PIIRedactionFilter())