"""Rebuild the example incidents, approval packages and reasoning traces:

    python submission/build.py

Example inputs are written from the labelled scenarios, without their labels. Packages are
what Corroborix returns for them. Nothing in the output is edited by hand.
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
from evaluation import development, held_out, second_look  # noqa: E402
from evaluation.builder import World  # noqa: E402

EXAMPLES = ROOT / "examples" / "incidents"
OUT = Path(__file__).resolve().parent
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


def trace(package: dict[str, Any]) -> str:
    run = package["investigation"]
    usage = run["model_usage"]
    lines = [f"# Reasoning trace: {package['input']['name']}, revision {package['revision']}", "",
             f"Verdict: **{package['verdict']}**. {package['summary']}", "",
             f"Read {run['reads_used']} of {run['sources_available']} sources. Stopped because: {run['stopped_because']}", "",
             f"Planner: {run['steps'][0]['planner'] if run['steps'] else 'rules'}. Model calls: {usage['calls']}. "
             f"Tokens: {usage['input_tokens']} in, {usage['output_tokens']} out.", ""]
    for step in run["steps"]:
        lines += [f"## {step['step']}. {step['question']}", "", f"- **Read:** `{step['source']}`", f"- **Why:** {step['why']}",
                  f"- **Testing:** {step['hypothesis']}", f"- **Found:** {step['found']}", f"- **Effect:** {step['effect']}",
                  f"- **After:** {step['after']}", ""]
    if package["stability"]["tested"]:
        lines += ["## Challenge: remove each origin and diagnose again", ""]
        lines += [f"- Without `{item['origin']}` ({item['records_removed']} records): {item['detail']}"
                  for item in package["stability"]["removals"]]
        lines.append("")
    return "\n".join(lines)


def save(name: str, package: dict[str, Any]) -> None:
    text = {f"approval_packages/{name}.json": json.dumps(package, indent=1), f"approval_packages/{name}.md": render_markdown(package),
            f"reasoning_traces/{name}.md": trace(package)}
    for target, content in text.items():
        (OUT / target).write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")
    finding = package["findings"][0] if package["findings"] else None
    print(f"{name}: {package['verdict']} {finding['root_cause'] if finding else package['summary']}")


def main() -> None:
    for name in ("approval_packages", "reasoning_traces"):
        shutil.rmtree(OUT / name, ignore_errors=True)
        (OUT / name).mkdir()
    inputs = examples()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        service = CaseService(Path(folder))
        for name, path in inputs.items():
            package = service.investigate_path(path)
            save(name, package)
            if name == "textbook-pool-limit":
                service.accounts.add("example", "Example reviewer", "approver", secrets.token_urlsafe(16))
                result = service.decide(package["case_id"], 1, decision="SENT_BACK", username="example",
                                        reason="Does this still hold without the metrics?",
                                        package_sha256=package["package_sha256"], withdraw=["metrics.json"])
                save(f"{name}-revision-2", result["next_package"])


if __name__ == "__main__":
    main()
