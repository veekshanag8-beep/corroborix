"""Failure-class playbooks. Add a YAML file to teach the engine a new class."""

from __future__ import annotations

import re
from dataclasses import dataclass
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
    slow_call: re.Pattern[str] | None = None  # operations whose own time shows this mechanism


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
                evidence=_compile("|".join(f"(?:{pattern})" for pattern in item["evidence"])),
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
