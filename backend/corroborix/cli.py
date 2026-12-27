"""Command-line interface for Corroborix.

Usage examples:
    corroborix investigate path/to/incident.zip
    corroborix cases
    python -m corroborix.cli health
    python -m corroborix.cli start-demo --config examples/live.yaml
    python -m corroborix.cli fault-trigger --config examples/live.yaml --scenario pool_exhaustion
    python -m corroborix.cli run --config examples/live.yaml
    python -m corroborix.cli report-export --config examples/live.yaml
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from corroborix.api.app import health
from corroborix.approval import package_hash
from corroborix.casework import CaseService

DEFAULT_LIVE_CONFIG = "examples/live.yaml"


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, default=str))


def _command_health(_: argparse.Namespace) -> int:
    print(json.dumps(health(), sort_keys=True))
    return 0


def _command_start_demo(args: argparse.Namespace) -> int:
    import uvicorn

    from corroborix.config import load_config
    from corroborix.live.demo_app import create_demo_app
    from corroborix.live.runner import require_live_config

    config = load_config(args.config)
    require_live_config(config)
    assert config.live is not None
    parsed = urlsplit(config.live.demo.base_url)
    host = args.host or parsed.hostname or "127.0.0.1"
    port = args.port if args.port is not None else (parsed.port or 8100)
    app = create_demo_app(config.live.demo)
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


def _command_fault_trigger(args: argparse.Namespace) -> int:
    from corroborix.config import load_config
    from corroborix.live.control import trigger_demo_fault
    from corroborix.live.runner import require_live_config

    config = load_config(args.config)
    require_live_config(config)
    assert config.live is not None
    base_url = args.base_url or config.live.demo.base_url
    payload = trigger_demo_fault(
        base_url,
        args.scenario,
        enabled=not args.disable,
        timeout_s=args.timeout_s,
    )
    _print_json(payload)
    return 0


def _command_poll(args: argparse.Namespace) -> int:
    from corroborix.live.runner import poll_live

    results = poll_live(
        args.config,
        polls=args.polls,
        interval_s=args.interval,
        state_path=args.state_file,
    )
    _print_json(
        {
            "run_mode": "LIVE",
            "input_kind": "live_telemetry_http",
            "poll_count": len(results),
            "polls": [item.model_dump(mode="json") for item in results],
        }
    )
    return 0


def _command_run(args: argparse.Namespace) -> int:
    from corroborix.config import load_config
    from corroborix.live.runner import (
        require_live_config,
        resolve_output_path,
        run_live,
    )

    artifact = run_live(
        args.config,
        polls=args.polls,
        interval_s=args.interval,
        state_path=args.state_file,
        output_dir=args.output_dir,
    )
    if args.output_dir is not None:
        directory = resolve_output_path(args.output_dir)
    else:
        config = load_config(args.config)
        require_live_config(config)
        assert config.live is not None
        directory = resolve_output_path(config.live.output_dir)
    artifact_path = directory / f"{artifact.run_id}.json"
    _print_json(
        {
            "run_mode": artifact.run_mode,
            "input_kind": artifact.input_kind,
            "live_integration": artifact.live_integration,
            "run_id": artifact.run_id,
            "incident_id": artifact.incident_id,
            "outcome": artifact.outcome,
            "poll_count": artifact.poll_count,
            "diagnosis_status": (
                artifact.diagnosis.status if artifact.diagnosis is not None else None
            ),
            "confidence_grade": (
                artifact.diagnosis.confidence_grade
                if artifact.diagnosis is not None
                else None
            ),
            "removal_stability_status": (
                artifact.fragility.result.removal_stability.status
                if artifact.fragility is not None and artifact.fragility.result is not None
                else None
            ),
            "artifact_path": str(artifact_path),
        }
    )
    return 0


def _load_live_artifact(path: Path) -> Any:
    from corroborix.live.models import LiveRunArtifact

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"live run artifact could not be read: {path}") from exc
    try:
        return LiveRunArtifact.model_validate_json(raw)
    except Exception as exc:
        raise ValueError(f"live run artifact is invalid: {path}") from exc


def _command_report_export(args: argparse.Namespace) -> int:
    from corroborix.config import load_config
    from corroborix.live.report import build_live_report, write_live_report
    from corroborix.live.runner import require_live_config, resolve_output_path

    config = load_config(args.config)
    require_live_config(config)
    assert config.live is not None
    source_dir = resolve_output_path(config.live.output_dir)
    if args.artifact:
        artifact_path = Path(args.artifact)
    elif args.run_id:
        artifact_path = source_dir / f"{args.run_id}.json"
    else:
        artifact_path = source_dir / "latest.json"
    artifact = _load_live_artifact(artifact_path)
    report = build_live_report(artifact)
    destination = (
        resolve_output_path(args.output_dir)
        if args.output_dir
        else source_dir / "reports"
    )
    stem = f"{artifact.run_id}.report" if args.run_id else None
    written = write_live_report(
        report,
        destination,
        stem=stem,
        formats=args.format,
    )
    _print_json(
        {
            "report_mode": report["report_mode"],
            "run_id": report["run_id"],
            "incident_id": report["incident_id"],
            "artifact_path": str(artifact_path),
            "written": {key: str(value) for key, value in written.items()},
        }
    )
    return 0


def _case_service(args: argparse.Namespace) -> CaseService:
    return CaseService(args.cases_dir)


def _command_investigate(args: argparse.Namespace) -> int:
    service = _case_service(args)
    package = service.investigate_path(args.path, budget=args.budget)
    if args.json:
        _print_json(package)
        return 0
    first = package["findings"][0] if package["findings"] else None
    print(f"\nVerdict     {package['verdict']}")
    if first:
        print(f"Confidence  {first['confidence']['grade']} ({first['confidence']['score']:.2f})   Severity {first['severity']}")
        print(f"Domain      {first['failure_domain_title']}")
    print(f"\n{package['summary']}\n")
    for step in package["investigation"]["steps"]:
        print(f"  {step['step']:>2}. {step['question']}\n      read {step['source']}: {step['found']} {step['effect']}")
    print(f"      {package['investigation']['stopped_because']}")
    for finding in package["findings"]:
        advice = finding["recommendation"]
        print(f"\nNext step for {finding['component']}: "
              + (advice["action"]["summary"] if advice["action"] else "no change recommended. " + advice["reason"]))
        reach = advice["impact"]
        print(f"  Risk {advice['risk']['level']}, " + (f"{reach['blast_radius']} component(s) downstream"
              if reach["dependency_map"] == "available" else "downstream reach unknown (no dependency map)"))
    for item in package["missing_evidence"]:
        print(f"  Missing: {item}")
    for source in package["sources"]:
        if source["status"] in ("missing", "unreadable", "unsupported", "empty"):
            print(f"  Not usable: {source['locator']} ({source['status']}: {source['detail']})")
    folder = service.folder(package["case_id"], package["revision"])
    print(f"\nNothing was changed. Package waiting for a decision:\n  {folder}")
    print(f"  case {package['case_id']}  revision {package['revision']}  sha256 {package['package_sha256']}")
    return 0


def _password(prompt: str) -> str:
    """Asked for, never an argument: arguments end up in shell history and process lists."""

    return os.environ.get("CORROBORIX_PASSWORD") or getpass.getpass(prompt)


def _command_account(args: argparse.Namespace) -> int:
    accounts = _case_service(args).accounts
    if args.action == "disable":
        accounts.disable(args.username)
        print(f"{args.username} can no longer sign in.")
        return 0
    added = accounts.add(args.username, args.name or args.username, args.role, _password("New password (at least 12 characters): "))
    print(f"Added {added['username']} as {added['role']}.")
    return 0


def _command_verify(args: argparse.Namespace) -> int:
    """Check a package file before someone acts on it. Exit code 0 only if its approval holds."""

    package = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if not isinstance(package, dict) or "package_sha256" not in package:
        raise ValueError("this file is not an approval package")
    if package_hash(package) != package["package_sha256"]:
        print("NOT VALID. The file was changed after it was sealed.")
        return 2
    found = _case_service(args).store.approval(package["case_id"], package["revision"], package["package_sha256"])
    print(("VALID. " if found["valid"] else "NOT VALID. ") + found["reason"])
    return 0 if found["valid"] else 2


def _command_decide(args: argparse.Namespace) -> int:
    service = _case_service(args)
    account = service.accounts.check(args.user, _password(f"Password for {args.user}: "))
    outcome = service.decide(args.case, args.revision, decision=args.decision.upper().replace("-", "_"), username=account["username"],
                             reason=args.reason, package_sha256=args.sha256, withdraw=args.withdraw or [])
    record = outcome["decision"]
    print(f"{record['decision']} by {record['reviewer']} recorded at {record['decided_at']}. Nothing was executed.")
    if outcome["next_package"]:
        package = outcome["next_package"]
        print(f"New round: revision {package['revision']}, sha256 {package['package_sha256']}\n"
              f"Answer: {package['reviewer_question']['answer']}\n{package['summary']}")
    elif outcome["next_error"]:
        print(outcome["next_error"])
    return 0


def _command_cases(args: argparse.Namespace) -> int:
    _print_json(_case_service(args).store.list_cases())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="corroborix")
    sub = parser.add_subparsers(dest="command", required=True)

    health_parser = sub.add_parser("health", help="Print the API health payload")
    health_parser.set_defaults(handler=_command_health)

    start_parser = sub.add_parser(
        "start-demo", help="Run the local demo telemetry service"
    )
    start_parser.add_argument("--config", default=DEFAULT_LIVE_CONFIG)
    start_parser.add_argument("--host", default=None)
    start_parser.add_argument("--port", type=int, default=None)
    start_parser.set_defaults(handler=_command_start_demo)

    fault_parser = sub.add_parser(
        "fault-trigger", help="Toggle a demo-only fault scenario on the demo app"
    )
    fault_parser.add_argument("--config", default=DEFAULT_LIVE_CONFIG)
    fault_parser.add_argument("--scenario", required=True)
    fault_parser.add_argument("--base-url", default=None)
    fault_parser.add_argument(
        "--disable",
        action="store_true",
        help="Disable the scenario instead of enabling it",
    )
    fault_parser.add_argument("--timeout-s", type=float, default=3.0)
    fault_parser.set_defaults(handler=_command_fault_trigger)

    poll_parser = sub.add_parser(
        "poll", help="Poll live telemetry and run T3 detection only"
    )
    poll_parser.add_argument("--config", default=DEFAULT_LIVE_CONFIG)
    poll_parser.add_argument("--polls", type=int, default=1)
    poll_parser.add_argument("--interval", type=float, default=None)
    poll_parser.add_argument("--state-file", default=None)
    poll_parser.set_defaults(handler=_command_poll)

    run_parser = sub.add_parser(
        "run",
        help="Poll live telemetry and investigate/diagnose the first new incident",
    )
    run_parser.add_argument("--config", default=DEFAULT_LIVE_CONFIG)
    run_parser.add_argument("--polls", type=int, default=1)
    run_parser.add_argument("--interval", type=float, default=None)
    run_parser.add_argument("--state-file", default=None)
    run_parser.add_argument("--output-dir", default=None)
    run_parser.set_defaults(handler=_command_run)

    export_parser = sub.add_parser(
        "report-export", help="Export a JSON and/or Markdown live report"
    )
    export_parser.add_argument("--config", default=DEFAULT_LIVE_CONFIG)
    export_parser.add_argument("--artifact", default=None)
    export_parser.add_argument("--run-id", default=None)
    export_parser.add_argument("--output-dir", default=None)
    export_parser.add_argument(
        "--format", choices=["json", "md", "both"], default="both"
    )
    export_parser.set_defaults(handler=_command_report_export)

    investigate_parser = sub.add_parser(
        "investigate", help="Investigate an incident folder, ZIP or JSON file and prepare an approval package"
    )
    investigate_parser.add_argument("path")
    investigate_parser.add_argument("--budget", type=int, default=None, help="Most sources to read (default 20)")
    investigate_parser.add_argument("--json", action="store_true", help="Print the whole package as JSON")
    investigate_parser.set_defaults(handler=_command_investigate)

    decide_parser = sub.add_parser("decide", help="Approve, reject or send back a package. Records only.")
    decide_parser.add_argument("case")
    decide_parser.add_argument("revision", type=int)
    decide_parser.add_argument("decision", choices=["approved", "rejected", "sent-back"])
    decide_parser.add_argument("--user", required=True, help="Your account. The password is asked for.")
    decide_parser.add_argument("--reason", required=True)
    decide_parser.add_argument("--sha256", required=True, help="Hash of the package you reviewed")
    decide_parser.add_argument("--withdraw", action="append", help="Source to leave out of the next round")
    decide_parser.set_defaults(handler=_command_decide)

    cases_parser = sub.add_parser("cases", help="List cases and their decisions")
    cases_parser.set_defaults(handler=_command_cases)
    account_parser = sub.add_parser("account", help="Add or disable the people who may sign in")
    account_parser.add_argument("action", choices=["add", "disable"])
    account_parser.add_argument("username")
    account_parser.add_argument("--name", default="", help="The person's name, as shown on decisions")
    account_parser.add_argument("--role", choices=["approver", "viewer"], default="viewer")
    account_parser.set_defaults(handler=_command_account)

    verify_parser = sub.add_parser("verify", help="Check that a package file is unchanged and its approval still holds")
    verify_parser.add_argument("file")
    verify_parser.set_defaults(handler=_command_verify)
    for item in (investigate_parser, decide_parser, cases_parser, account_parser, verify_parser):
        item.add_argument("--cases-dir", default=os.environ.get("CORROBORIX_CASES_DIR", "runs/casework"))
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
