"""Save the full log of a backup in _indexes/log.jsonl, whatever is shown on screen."""

from __future__ import annotations

import base64
import contextlib
import datetime
import json
import logging
import re
import sys
from pathlib import Path
from typing import Iterator

import writers

_PATTERNS = (
    (re.compile(r"\b(Basic|Bearer)\s+[A-Za-z0-9+/=._~-]{8,}", re.I), r"\1 ***"),
    (re.compile(r"([?&](?:sig|token|access_token|code)=)[^&\s\"']+", re.I), r"\1***"),
    (re.compile(r"(https?://[^/\s:@]+:)[^@\s/]+@", re.I), r"\1***@"),
)


def scrub(text: str, pat: str) -> str:
    """Remove the token, its encoded forms, and common kinds of secret."""
    if pat:
        for form in (pat, *(base64.b64encode(f"{user}:{pat}".encode()).decode() for user in ("", "x-token"))):
            text = text.replace(form, "***")
    for pattern, new in _PATTERNS:
        text = pattern.sub(new, text)
    return text


class RunLogHandler(logging.Handler):
    """Write one JSON line for each message.

    The file is opened for each write, because compression moves its folder.
    Lines are held while the folder is away, then written.
    """

    def __init__(self, path: Path, pat: str) -> None:
        super().__init__(logging.DEBUG)
        self.path = path
        self.pat = pat
        self.waiting: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
            if record.exc_info:
                message += "\n" + logging.Formatter().formatException(record.exc_info)
            when = datetime.datetime.fromtimestamp(record.created, datetime.timezone.utc)
            self.waiting.append(json.dumps({
                "timestamp": when.isoformat(timespec="milliseconds"), "level": record.levelname,
                "source": record.name, "message": scrub(message, self.pat)}) + "\n")
        except Exception:
            self.handleError(record)
            return
        self._write()

    def _write(self) -> bool:
        try:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write("".join(self.waiting))
            self.waiting.clear()
            return True
        except OSError:
            return False

    def close(self) -> None:
        if self.waiting and not self._write():
            # Logging must never stop a backup, but a lost log must not be silent.
            print(f"WARNING: {len(self.waiting)} log lines could not be saved to {self.path}", file=sys.stderr)
        self.waiting.clear()
        super().close()


@contextlib.contextmanager
def saved_log(path: Path, pat: str) -> Iterator[None]:
    """Save every message at full detail. What the screen shows does not change."""
    root = logging.getLogger()
    level = root.level
    screen = [h for h in root.handlers if h.level == logging.NOTSET]
    try:
        writers._secure_mkdir(path.parent)
    except OSError as exc:
        logging.getLogger(__name__).warning("The log cannot be saved: %s", exc)
    handler = RunLogHandler(path, pat)
    for other in screen:
        other.setLevel(level)
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    try:
        yield
    finally:
        root.removeHandler(handler)
        handler.close()
        root.setLevel(level)
        for other in screen:
            other.setLevel(logging.NOTSET)
