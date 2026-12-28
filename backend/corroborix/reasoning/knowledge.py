"""Failure-class playbooks. Add a YAML file to teach the engine a new class."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"


@dataclass(frozen=True)
class Mechanism:
    id: str
    domain: str
    domain_title: str
    title: str
    evidence: re.Pattern[str]
    specificity: int
    triggers: re.Pattern[str]
    any_trigger: bool
    trigger_kinds: re.Pattern[str] | None
    relation: str
    resource: re.Pattern[str] | None
    trigger_required: bool
    saturation: tuple[re.Pattern[str], float] | None
    metrics: tuple[tuple[re.Pattern[str], str, float], ...]
    quality_check: re.Pattern[str] | None
    schema_diff: bool
    self_rooted: str
    self_when: str
    demand_root: bool
    remedy: str
    metric_after: str
    checks: tuple[str, ...]
    if_unresolved: str
    plain: tuple[tuple[re.Pattern[str], ...], ...] = ()  # everyday wording, see wording.py
    plain_weight: int = 0
    effects: dict[str, re.Pattern[str]] = field(default_factory=dict)  # what must become less, more or be replaced to cause it, and what is enough when gone; see effects.py
    shared_resource: bool = False  # others use it as well, so its total does not say who used it up
    accumulates: bool = False  # it fills up, so what was added can be compared with what filled it
    access: bool = False  # something was refused, so it matters what the access that changed was for
    credentials: bool = False  # access that a credential gives, so it matters which one was replaced
    acts: tuple[str, ...] = ()  # what a described act may have altered to cause it: how rows are written, where values are read, what a name defines; see acts.py
    owned: bool = False  # what is missing belongs to one table, so it matters which; see identity.py
    flow: bool = False  # a queue: what arrived and what was processed decide; see flow.py
    slow_call: re.Pattern[str] | None = None  # operations whose own time shows this mechanism


# "403 ms" and "512 KB" are measurements, not HTTP statuses or counters.
UNIT = r"\s*(?:[kmgt]i?b|bytes?|ms|s|secs?|seconds?|mins?|minutes?|rows?)\b"


def _with_statuses(text: str) -> str:
    """In evidence patterns ``<403>`` means the HTTP status 403 as a number of its own."""

    return re.sub(r"<([45]\d\d)>", lambda match: rf"(?<![\w-]){match.group(1)}(?![\w-]|{UNIT})", text)


def _compile(text: str) -> re.Pattern[str]:
    return re.compile(text, re.I | re.S)


@lru_cache(maxsize=4)
def load_mechanisms(folder: str = str(KNOWLEDGE_DIR)) -> tuple[Mechanism, ...]:
    found: list[Mechanism] = []
    for path in sorted(Path(folder).glob("*.yaml")):
        payload: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        for item in payload["mechanisms"]:
            trigger = item["triggers"]
            saturation = item.get("saturation")
            found.append(Mechanism(
                id=item["id"], domain=payload["domain"], domain_title=payload["title"], title=item["title"],
                evidence=_compile("|".join(f"(?:{_with_statuses(pattern)})" for pattern in item["evidence"])),
                specificity=int(item.get("specificity", 3)),
                triggers=_compile("|".join(trigger["terms"])),
                any_trigger=trigger["terms"] == ["."],
                trigger_kinds=_compile("|".join(trigger["kinds"])) if trigger.get("kinds") else None,
                relation=trigger["relation"],
                resource=_compile(trigger["resource"]) if trigger.get("resource") else None,
                trigger_required=bool(trigger.get("required")),
                saturation=(_compile(saturation["name"]), float(saturation["threshold"])) if saturation else None,
                metrics=tuple((_compile(m["name"]), m["change"], float(m["factor"])) for m in item.get("metrics", [])),
                quality_check=_compile(item["quality_check"]) if item.get("quality_check") else None,
                schema_diff=bool(item.get("schema_diff")),
                self_rooted=item.get("self_rooted", ""), self_when=item.get("self_when", ""),
                demand_root=bool(item.get("demand_root")), remedy=item["remedy"],
                metric_after=item["metric_after"], checks=tuple(item["checks"]),
                if_unresolved=item["if_unresolved"],
                plain=tuple(tuple(_compile(group) for group in rule) for rule in item.get("plain", [])),
                plain_weight=int(item.get("plain_weight", 1)),
                shared_resource=bool(item.get("shared_resource")), credentials=bool(item.get("credentials")),
                accumulates=bool(item.get("accumulates")), access=bool(item.get("access")),
                effects={step: _compile(terms) for step, terms in item.get("effects", {}).items()},
                acts=tuple(item.get("acts", ())), flow=bool(item.get("flow")), owned=bool(item.get("owned")),
                slow_call=_compile(item["slow_call"]) if item.get("slow_call") else None))
    if len({item.id for item in found}) != len(found):
        raise ValueError("mechanism ids must be unique")
    return tuple(found)


# Used to test changes against a failure that no playbook recognises.
UNEXPLAINED = Mechanism(
    id="unexplained_failure", domain="unknown", domain_title="Unknown", title="failed", evidence=_compile("$^"), specificity=0,
    triggers=_compile("deploy|release|version|config|code|update|upgrade|migrat|rolled out|schema|sql|merge"), any_trigger=False,
    trigger_kinds=None, relation="identifier", resource=None, trigger_required=False, saturation=None, metrics=(), quality_check=None,
    schema_diff=False, self_rooted="", self_when="", demand_root=False, remedy="revert_change", metric_after="failures", checks=(),
    if_unresolved="The failure may continue.")
