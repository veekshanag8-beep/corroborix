"""The example incidents in the repository give the results that their published packages show.

A missing evidence file changes a verdict, so this also proves that every example is complete.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from corroborix.casework import CaseService

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = sorted((ROOT / "examples" / "incidents").iterdir())


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda path: path.name)
def test_example_matches_its_published_package(path: Path, tmp_path: Path) -> None:
    published = json.loads((ROOT / "submission" / "approval_packages" / f"{path.stem}.json").read_text(encoding="utf-8"))
    package = CaseService(tmp_path).investigate_path(path)
    assert package["verdict"] == published["verdict"]
    assert package["summary"] == published["summary"]
    assert {(s["locator"], s["sha256"]) for s in package["sources"]} == {(s["locator"], s["sha256"]) for s in published["sources"]}


def test_every_published_example_has_its_input() -> None:
    assert {path.stem for path in EXAMPLES} == {"false-alarm-load-test", "instruction-in-a-log", "too-little-evidence", "two-hop-column-dropped", "two-incidents"}
