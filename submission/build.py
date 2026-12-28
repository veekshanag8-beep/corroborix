"""Rebuild the example incidents, approval packages and reasoning traces:

    python submission/build.py

Example inputs are written from the labelled scenarios, without their labels. Packages are
what Corroborix returns for them. Nothing in the output is edited by hand.

Every evaluation incident is included, in the evaluation subfolders, using the first of its
three random variants. INDEX.md lists them all with the totals.
"""

from __future__ import annotations

import json
import secrets
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from corroborix.approval import render_markdown  # noqa: E402
from corroborix.casework import CaseService  # noqa: E402
from evaluation import development, first_look, held_out, second_look  # noqa: E402
from evaluation.builder import World  # noqa: E402

EXAMPLES = ROOT / "examples" / "incidents"
OUT = Path(__file__).resolve().parent
SETS = {"held_out": held_out, "second_look": second_look, "first_look": first_look, "development": development}
# Example name -> scenario it is written from.
SCENARIOS = {
    "two-hop-column-dropped": held_out.SCENARIOS["column_dropped_two_hops_up"],
    "two-incidents": development.SCENARIOS["two_incidents"],
    "false-alarm-load-test": held_out.SCENARIOS["load_test_window"],
    "too-little-evidence": held_out.SCENARIOS["only_tickets"],
    "instruction-in-a-log": second_look.SCENARIOS["injected_instruction_in_log"],
}


def examples() -> dict[str, Path]:
    if EXAMPLES.exists():
        shutil.rmtree(EXAMPLES)
    paths: dict[str, Path] = {"textbook-pool-limit": ROOT / "backend" / "fixtures" / "mvp_incident"}
    for name, build in SCENARIOS.items():
        folder = EXAMPLES / name
        folder.mkdir(parents=True)
        build(World(1))[0].write(folder)
        paths[name] = folder
    folder = paths["two-hop-column-dropped"]
    archive = EXAMPLES / "two-hop-column-dropped.zip"
    with zipfile.ZipFile(archive, "w") as target:
        for item in sorted(folder.rglob("*")):
            if item.is_file():
                target.writestr(zipfile.ZipInfo(item.relative_to(folder).as_posix(), (2027, 1, 1, 0, 0, 0)), item.read_bytes())
    shutil.rmtree(folder)
    paths["two-hop-column-dropped"] = archive
    return paths


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _hypotheses(package: dict[str, Any]) -> list[str]:
    """Every explanation, the step whose source first put it on the table, and how it ended."""

    step_of = {step["source"]: step["step"] for step in package["investigation"]["steps"]}
    lines = ["## Hypotheses opened and closed", ""]
    if not any(finding["hypotheses"] for finding in package["findings"]):
        return [*lines, "None. " + package["summary"], ""]
    for finding in package["findings"]:
        if len(package["findings"]) > 1:
            lines += [f"**{finding['component']}**", ""]
        lines += ["| | Hypothesis | Opened after | Closed as | Why |", "| --- | --- | --- | --- | --- |"]
        for item in finding["hypotheses"]:
            sources = [ref.rsplit("#", 1)[0] for ref in item["supporting_evidence"][:1]]
            opened = next((f"step {step_of[name]}, `{name}`" for name in sources if name in step_of), "no direct evidence read")
            status = "still open" if item["status"] == "UNRESOLVED" else item["status"].lower()
            lines.append(f"| {item['id']} | {_cell(item['statement'])} | {opened} | {status} | {_cell(item['reason'])} |")
        lines.append("")
    return lines


def trace(package: dict[str, Any]) -> str:
    run = package["investigation"]
    usage = run["model_usage"]
    lines = [f"# Reasoning trace: {package['input']['name']}, revision {package['revision']}", "",
             f"Verdict: **{package['verdict']}**. {package['summary']}", "",
             f"Read {run['reads_used']} of {run['sources_available']} sources. Stopped because: {run['stopped_because']}", "",
             f"Planner: {run['steps'][0]['planner'] if run['steps'] else 'rules'}. Tool calls: {run['tool_calls']}. "
             f"Model calls: {usage['calls']}. Tokens: {usage['input_tokens']} in, {usage['output_tokens']} out.", ""]
    for step in run["steps"]:
        lines += [f"## {step['step']}. {step['question']}", "", f"- **Tool called:** `read_text` on `{step['source']}` (read-only)",
                  f"- **Why:** {step['why']}", f"- **Testing:** {step['hypothesis']}", f"- **Found:** {step['found']}"]
        cited = [item for item in package["evidence"] if item["source"] == step["source"]]
        if cited:
            lines.append("- **Evidence returned and used:**")
            lines += [f"  - `{item['id']}` {_cell(item['text'])[:180]}" for item in cited[:5]]
            if len(cited) > 5:
                lines.append(f"  - and {len(cited) - 5} more, in the approval package")
        else:
            lines.append("- **Evidence returned and used:** none of these records support or contradict the final answer")
        lines += [f"- **Effect:** {step['effect']}", f"- **After:** {step['after']}", ""]
    lines += _hypotheses(package)
    if package["stability"]["tested"]:
        lines += ["## Challenge: remove each origin and diagnose again", ""]
        lines += [f"- Without `{item['origin']}` ({item['records_removed']} records): {item['detail']}"
                  for item in package["stability"]["removals"]]
        lines.append("")
    return "\n".join(lines)


def save(name: str, package: dict[str, Any]) -> dict[str, Any]:
    text = {f"approval_packages/{name}.json": json.dumps(package, indent=1), f"approval_packages/{name}.md": render_markdown(package),
            f"reasoning_traces/{name}.md": trace(package)}
    for target, content in text.items():
        (OUT / target).parent.mkdir(parents=True, exist_ok=True)
        (OUT / target).write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")
    return {"name": name, "package": package}


def _rows(saved: list[dict[str, Any]]) -> list[str]:
    lines = ["| Incident | Verdict | Cause | Confidence | Reads | Files |", "| --- | --- | --- | --- | --- | --- |"]
    for item in saved:
        name, package = item["name"], item["package"]
        finding = package["findings"][0] if package["findings"] else None
        cause = finding["root_cause_status"].replace("_", " ").lower() if finding else "none to name"
        lines.append(f"| {name.rsplit('/', 1)[-1].replace('_', ' ').replace('-', ' ')} | {package['verdict'].replace('_', ' ').lower()} | {cause} | "
                     f"{finding['confidence']['grade'] if finding else ''} | {package['investigation']['tool_calls']} | "
                     f"[report](approval_packages/{name}.md) · [JSON](approval_packages/{name}.json) · [trace](reasoning_traces/{name}.md) |")
    return [*lines, ""]


def index(examples_saved: list[dict[str, Any]], sets: dict[str, list[dict[str, Any]]]) -> str:
    everything = [*examples_saved, *(item for saved in sets.values() for item in saved)]
    runs = [item["package"]["investigation"] for item in everything]
    usage = [run["model_usage"] for run in runs]
    lines = ["# Every incident, with its package and trace", "",
             "Written by `python submission/build.py`. Nothing here is edited by hand. All incidents are synthetic.", "",
             "| Total | Value |", "| --- | --- |", f"| Packages | {len(everything)} |",
             f"| Tool calls (read-only reads) | {sum(run['tool_calls'] for run in runs)} |",
             f"| Model calls | {sum(item['calls'] for item in usage)} |",
             f"| Tokens | {sum(item['input_tokens'] + item['output_tokens'] for item in usage)} |", "",
             "\"Cause\" is what Corroborix was willing to say. Only *identified* can lead to a recommended change. "
             "Whether each answer was right is scored in [the evaluation results](../evaluation/RESULTS.md).", "",
             "## Examples", "", *_rows(examples_saved)]
    titles = {"held_out": "Evaluation: held out (unseen, scored once)", "second_look": "Evaluation: second look (later used to fix the engine)",
              "first_look": "Evaluation: first look (later used to fix the engine)", "development": "Practice: development (used to build the engine)"}
    for key, saved in sets.items():
        lines += [f"## {titles[key]}", "", *_rows(saved)]
    return "\n".join(lines)


def main() -> None:
    for name in ("approval_packages", "reasoning_traces"):
        shutil.rmtree(OUT / name, ignore_errors=True)
        (OUT / name).mkdir()
    saved: list[dict[str, Any]] = []
    sets: dict[str, list[dict[str, Any]]] = {key: [] for key in SETS}
    inputs = examples()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        service = CaseService(Path(folder) / "cases")
        for name, path in inputs.items():
            package = service.investigate_path(path)
            saved.append(save(name, package))
            if name == "textbook-pool-limit":
                service.accounts.add("example", "Example reviewer", "approver", secrets.token_urlsafe(16))
                result = service.decide(package["case_id"], 1, decision="SENT_BACK", username="example",
                                        reason="Does this still hold without the metrics?",
                                        package_sha256=package["package_sha256"], withdraw=["metrics.json"])
                saved.append(save(f"{name}-revision-2", result["next_package"]))
        for key, module in SETS.items():
            for number, (name, build) in enumerate(module.SCENARIOS.items(), start=1):
                # The engine sees a numbered folder, never the scenario's name or label.
                incident = Path(folder) / "inputs" / key / f"incident-{number:02d}"
                incident.mkdir(parents=True)
                build(World(1))[0].write(incident)
                sets[key].append(save(f"evaluation/{key}/{name}", service.investigate_path(incident)))
    (OUT / "INDEX.md").write_text(index(saved, sets).rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"{len(saved)} examples and {sum(len(items) for items in sets.values())} evaluation incidents written")


if __name__ == "__main__":
    main()
