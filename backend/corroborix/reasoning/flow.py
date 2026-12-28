"""Did a queue grow because less was processed, or because more arrived?

A queue grows by what arrives minus what is processed. Its growth alone fits both, so a change that took workers away
stays a suspect until one of the two rates was measured as well. Then the other one follows, and can be compared.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from corroborix.topology import same_component

from .facts import Series

_QUEUE = re.compile(r"(?i)lag|backlog|undelivered|unacked|unprocessed|queue|pending|depth")
_OLDEST = re.compile(r"(?i)oldest|(?:^|_)age(?:_|$)|second|minute|_ms$|time|wait")
_OUT = re.compile(r"(?i)process|consum|acked|acknowledg|complet|handled|finished|drain")
_IN = re.compile(r"(?i)publish|arriv|incoming|enqueued|produced|received|inflow|submitted")
_PER = re.compile(r"(?i)_?per_?(second|sec|s|minute|min|hour|h)$")
_LENGTH = {"s": 1.0, "sec": 1.0, "second": 1.0, "min": 60.0, "minute": 60.0, "h": 3600.0, "hour": 3600.0}
STEADY, MOST_OF_IT, READINGS = 1.25, 0.7, 3  # review policy, not measured


def _split(line: Series, at: datetime) -> tuple[list[tuple[float, float, str]], list[tuple[float, float, str]]]:
    points = [((item.ts - at).total_seconds(), value, item.id) for item, value in zip(line.points, line.values) if item.ts]
    return [point for point in points if point[0] <= 0], [point for point in points if point[0] > 0]


def _pace(points: Sequence[tuple[float, float, str]]) -> float:
    return statistics.median((b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(points, points[1:]) if b[0] > a[0])


def queue_balance(component: str | None, at: datetime, old: float, new: float, series: Sequence[Series]) -> tuple[bool, str, list[str], dict[str, Any] | None]:
    """Whether the cut explains the growth, a sentence, its evidence and the calculation."""

    here = [line for line in series if same_component(line.component, component) and len(line.points) >= 2 * READINGS]
    lines = [line for line in here if _QUEUE.search(line.name) and not _OLDEST.search(line.name) and not _PER.search(line.name)]
    rates = [(line, _LENGTH[found.group(1).lower()], bool(_OUT.search(line.name))) for line in here
             if (found := _PER.search(line.name)) and not _QUEUE.search(line.name) and bool(_OUT.search(line.name)) != bool(_IN.search(line.name))]
    unknown = "The records show neither how much arrived nor how much was processed."
    told = ""
    for queue in lines:
        queued, grown = _split(queue, at)
        if len(queued) < READINGS or len(grown) < READINGS:
            continue
        for line, length, out in sorted(rates, key=lambda item: not item[2]):
            first, second = _split(line, at)
            if len(first) < READINGS or len(second) < READINGS:
                continue
            was, now = (statistics.median(point[1] for point in part) / length for part in (first, second))
            calm, pace = _pace(queued), _pace(grown)
            arrived = (was + calm, now + pace) if out else (was, now)
            processed = (was, now) if out else (was - calm, now - pace)
            cited = [queued[-1][2], grown[-1][2], first[-1][2], second[-1][2]]
            rounded = [round(value * 60, 1) for value in (*arrived, *processed)]
            shown = f"About {rounded[0]:g} a minute arrived before and {rounded[1]:g} after, {rounded[2]:g} and {rounded[3]:g} were processed"
            if processed[1] < -0.1 * arrived[1] or min(arrived[0], processed[0]) <= 0 or pace <= 0:
                told = told or f"{queue.name} and {line.name} do not fit together, so nothing follows from them."
            elif arrived[1] > STEADY * arrived[0]:
                told = told or f"{shown}: more arrived as well, so nothing shows that the old number would have been enough."
            elif processed[1] / new < MOST_OF_IT * processed[0] / old:
                told = told or f"{shown}: each worker did less, so something else slowed the work."
            elif processed[1] < 0.9 * processed[0]:
                return True, f"{shown}. {old:g} kept up with that, {new:g} do not.", cited, {
                    "parameter_old": old, "parameter_new": new, "arrived_per_minute": rounded[:2], "processed_per_minute": rounded[2:],
                    "demand_method": f"{queue.name} and {line.name} before and after the change"}
    return False, told or (unknown if lines or rates else ""), [], None


__all__ = ["queue_balance"]
