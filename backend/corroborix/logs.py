"""One line of JSON per operational event, for whoever runs Corroborix.

Lines carry identifiers and counts, never evidence, passwords or session tokens.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone

FIELDS = ("event", "case_id", "revision", "package_id", "verdict", "decision", "actor", "sources", "seconds", "error")


class JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {"at": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"), "level": record.levelname,
                "logger": record.name, "message": record.getMessage()}
        line.update({name: getattr(record, name) for name in FIELDS if getattr(record, name, None) is not None})
        return json.dumps(line, ensure_ascii=False, default=str)


def configure() -> None:
    """``CORROBORIX_LOG=json`` writes structured lines to stderr. Otherwise only warnings appear, as plain text."""

    log = logging.getLogger("corroborix")
    if os.environ.get("CORROBORIX_LOG", "").lower() != "json" or any(isinstance(item.formatter, JsonLines) for item in log.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonLines())
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False
