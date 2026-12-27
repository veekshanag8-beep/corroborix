"""Score the engine on labelled incidents.

    python -m evaluation.run            # from the repository root
    python -m evaluation.run --check    # also fail when a quality floor is missed (CI)

Inputs are written to a temporary folder under a meaningless name. The engine receives
only that path; labels stay in this process and are compared afterwards.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from corroborix.agent import investigate  # noqa: E402
from corroborix.approval import build_package  # noqa: E402
from corroborix.intake import open_bundle  # noqa: E402
from corroborix.intake.model import norm  # noqa: E402
from evaluation import development, first_look, held_out, second_look  # noqa: E402
from evaluation.builder import Label, World  # noqa: E402

GRADES = ("HIGH", "MEDIUM", "LOW", "NONE")


def evaluate(name: str, build: Callable[..., Any], seed: int, *, independent: bool = True) -> dict[str, Any]:
    bundle, label = build(World(seed))
    with tempfile.TemporaryDirectory(prefix="case-") as folder, open_bundle(bundle.write(Path(folder))) as evidence:
        started = time.perf_counter()
        run = investigate(evidence, independent=independent)
        elapsed = time.perf_counter() - started
        package = build_package(run, case_id="case")
    return _compare(name, seed, label, run, package, elapsed)


def _compare(name: str, seed: int, label: Label, run: Any, package: dict[str, Any], elapsed: float) -> dict[str, Any]:
    finding = package["findings"][0] if package["findings"] else None
    claimed = bool(finding and finding["root_cause_status"] == "IDENTIFIED")
    trigger = next((link for link in finding["causal_chain"] if link["role"] == "trigger"), None) if finding else None
    trigger_text = (trigger["statement"] if trigger else "").lower()
    if label.abstain or label.verdict != "CONFIRMED_INCIDENT":
        cause_ok = not claimed
    else:
        cause_ok = claimed and (label.cause or "").lower() in trigger_text and norm(finding["component"]) == norm(label.component)
    known = {item["id"] for item in package["evidence"]}
    links = finding["causal_chain"] if finding else []
    cited = [item for link in links for item in link["evidence"]]
    roles = [link["role"] for link in links]
    chain_ok = None
    if claimed:
        reached = " ".join(link["statement"] for link in links if link["role"] == "impact")
        chain_ok = cause_ok and roles[:1] == ["trigger"] and "mechanism" in roles and all(item in reached for item in label.impact)
    return {
        "scenario": name, "seed": seed, "expected": label.verdict, "verdict": package["verdict"], "verdict_ok": package["verdict"] == label.verdict,
        "domain_expected": label.domain, "domain": finding["failure_domain"] if finding else None,
        "domain_ok": None if label.domain is None else bool(finding) and finding["failure_domain"] == label.domain,
        "should_abstain": label.abstain or label.verdict != "CONFIRMED_INCIDENT", "claimed": claimed, "cause_ok": cause_ok, "chain_ok": chain_ok,
        "grade": finding["confidence"]["grade"] if finding else "NONE", "score": finding["confidence"]["score"] if finding else 0.0,
        "citations": len(cited), "citations_valid": sum(1 for item in cited if item in known),
        "incidents_ok": package["verdict"] != "CONFIRMED_INCIDENT" or len(package["findings"]) == label.incidents,
        "reads": len(run.steps), "sources": len([s for s in run.sources if s.status != "missing"]), "seconds": round(elapsed, 3),
        "cause": finding["root_cause"][:200] if finding else ""}


def _share(rows: list[dict[str, Any]], key: str) -> str:
    known = [row for row in rows if row[key] is not None]
    good = sum(1 for row in known if row[key])
    return f"{good}/{len(known)} ({good / len(known):.0%})" if known else "n/a"


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    real = [r for r in rows if r["expected"] == "CONFIRMED_INCIDENT"]
    other = [r for r in rows if r["expected"] != "CONFIRMED_INCIDENT"]
    tp = sum(1 for r in real if r["verdict"] == "CONFIRMED_INCIDENT")
    fp = sum(1 for r in other if r["verdict"] == "CONFIRMED_INCIDENT")
    precision, recall = tp / max(tp + fp, 1), tp / max(len(real), 1)
    claims = [r for r in rows if r["claimed"]]
    nameable = [r for r in rows if not r["should_abstain"]]
    right = sum(1 for r in claims if r["cause_ok"])
    by_grade = {grade: {"claims": sum(1 for r in claims if r["grade"] == grade),
                        "correct": sum(1 for r in claims if r["grade"] == grade and r["cause_ok"])} for grade in GRADES}
    return {
        "cases": len(rows), "verdict_accuracy": _share(rows, "verdict_ok"),
        "detection_precision": round(precision, 3), "detection_recall": round(recall, 3),
        "detection_f1": round(2 * precision * recall / max(precision + recall, 1e-9), 3),
        "false_positive_rate": f"{fp}/{len(other)}", "false_negative_rate": f"{len(real) - tp}/{len(real)}",
        "root_cause_correct": f"{sum(1 for r in nameable if r['cause_ok'])}/{len(nameable)}",
        "root_cause_precision": f"{right}/{len(claims)}", "wrong_cause_claimed": len(claims) - right,
        "correct_abstention": _share([r for r in rows if r["should_abstain"]], "cause_ok"),
        "domain_accuracy": _share(rows, "domain_ok"), "causal_chain_correct": _share(claims, "chain_ok"),
        "incident_count_correct": _share(rows, "incidents_ok"),
        "citations_resolving": f"{sum(r['citations_valid'] for r in rows)}/{sum(r['citations'] for r in rows)}",
        "claims_by_grade": by_grade, "mean_reads": round(sum(r["reads"] for r in rows) / len(rows), 1),
        "mean_sources": round(sum(r["sources"] for r in rows) / len(rows), 1),
        "slowest_seconds": max(r["seconds"] for r in rows)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=3, help="random variants of each scenario")
    parser.add_argument("--check", action="store_true", help="exit with an error when a floor is missed")
    parser.add_argument("--only", choices=["development", "first_look", "second_look", "held_out"])
    parser.add_argument("--output", type=Path, help="write all results as JSON")
    args = parser.parse_args()
    sets = {"development": development.SCENARIOS, "first_look": first_look.SCENARIOS, "second_look": second_look.SCENARIOS, "held_out": held_out.SCENARIOS}
    report: dict[str, Any] = {}
    failures: list[str] = []
    for label, scenarios in sets.items():
        if args.only and label != args.only:
            continue
        rows = [evaluate(name, build, seed) for name, build in scenarios.items() for seed in range(1, args.seeds + 1)]
        plain = [evaluate(name, build, seed, independent=False) for name, build in scenarios.items() for seed in range(1, args.seeds + 1)]
        report[label] = {"summary": summarise(rows), "without_independence": _ablation(rows, plain), "rows": rows}
        print(f"\n== {label} ==")
        for key, value in report[label]["summary"].items():
            print(f"{key:24} {value}")
        print("without independence     ", report[label]["without_independence"])
        wrong = defaultdict(list)
        for row in rows:
            if not (row["verdict_ok"] and row["cause_ok"] and row["domain_ok"] is not False and row["incidents_ok"] and row["chain_ok"] is not False):
                wrong[row["scenario"]].append(row)
        for name, items in wrong.items():
            r = items[0]
            print(f"  x {name} x{len(items)}: {r['verdict']} {r['domain']} (want {r['expected']} {r['domain_expected']}) claimed={r['claimed']} "
                  f"cause_ok={r['cause_ok']} chain_ok={r['chain_ok']} n_ok={r['incidents_ok']} {r['grade']} | {r['cause'][:150]}")
        summary = report[label]["summary"]
        if label == "held_out":
            continue  # reported, never a target
        if summary["wrong_cause_claimed"] > 0.02 * len(rows):
            failures.append(f"{label}: {summary['wrong_cause_claimed']} wrong causes claimed")
        if sum(1 for r in rows if r["cause_ok"]) < 0.85 * len(rows):
            failures.append(f"{label}: root-cause results below 85%")
        if sum(r["citations_valid"] for r in rows) != sum(r["citations"] for r in rows):
            failures.append(f"{label}: a citation does not resolve")
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in failures:
        print("FLOOR MISSED:", item)
    return 1 if args.check and failures else 0


def _ablation(rows: list[dict[str, Any]], plain: list[dict[str, Any]]) -> dict[str, Any]:
    """The same engine, counting every record as its own witness."""

    raised = [(a, b) for a, b in zip(rows, plain) if GRADES.index(b["grade"]) < GRADES.index(a["grade"])]
    counts = Counter(b["scenario"] for _, b in raised)
    return {"cases_graded_higher": len(raised), "of": len(rows), "single_witness_cases_graded_higher": dict(counts),
            "high_with": sum(1 for r in rows if r["grade"] == "HIGH"), "high_without": sum(1 for r in plain if r["grade"] == "HIGH")}


if __name__ == "__main__":
    raise SystemExit(main())
