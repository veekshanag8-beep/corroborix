"""Plain-language messages: does the engine name the failure type, and leave harmless ones alone?

    python -m evaluation.wording            # from the repository root
    python -m evaluation.wording --check    # also fail below the floor (CI)

This is development data, not a blind test. The sentences were written before the
plain-language rules, but by the same author, who had them in view while writing the rules.
Some of their words are in the patterns, so the score shows coverage, not generalisation.
Each case holds one message and an alert. There is no log level and no metric.
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from corroborix.agent import investigate  # noqa: E402
from corroborix.intake import open_bundle  # noqa: E402

FAILURES: dict[str, tuple[str, ...]] = {
    "data_pipeline": (
        "This morning's load began before the supplier had delivered its file",
        "Messages are piling up faster than we can work through them",
        "The four o'clock job never kicked off",
        "Two copies of the nightly job ran on top of each other",
        "We are still waiting for yesterday's extract to land",
    ),
    "data_quality": (
        "A third of the parcels came through with no weight filled in",
        "The same invoices were loaded twice",
        "Delivery dates in the feed are set in the year 1900",
        "We only got half the usual number of scans from the Pune hub",
        "Country codes in the file are gibberish",
    ),
    "schema_contract": (
        "The supplier dropped the postcode column from their file without telling us",
        "The amount field used to be a number and now arrives as text",
        "The feed now calls the field shipper_ref instead of sender_ref, and our loader cannot find it",
        "The partner added a nested object where we expect a plain value, so parsing stops",
        "Customer id is no longer part of the message and the consumer gives up",
    ),
    "sql_transformation": (
        "The revenue query blew up on a divide by zero",
        "Our merge statement refers to a table alias that is not defined",
        "The query could not turn the text 'N/A' into a number",
        "The new join multiplies every order line by four",
        "The reporting view is broken because of a typo in the select statement",
    ),
    "api_dependency": (
        "The courier's API is not answering",
        "The maps provider says we are calling them too often",
        "The payment gateway is having an outage and our requests bounce",
        "The address lookup service switched off version 1 of its API",
        "Every call to the tax service comes back with a server error",
    ),
    "application_defect": (
        "The app fell over because of a null pointer in the pricing function",
        "The worker crashes whenever an order has no lines",
        "After the library upgrade the service will not start",
        "The parser goes into an endless loop on empty input",
        "A bug in the rounding code makes the job quit halfway",
    ),
    "infrastructure_config": (
        "The server's hard drive filled up overnight",
        "The machine did not have enough RAM for the job",
        "All database connections are taken and new requests have to queue",
        "The processor is pinned at one hundred percent and everything crawls",
        "Someone pointed the service at a folder that does not exist",
    ),
    "auth_connectivity": (
        "Our login to the warehouse stopped working after the password was changed",
        "The job is not allowed to write to the reports bucket any more",
        "The TLS certificate ran out last night and clients cannot connect",
        "The app server cannot reach the database over the network",
        "The host name of the queue no longer resolves",
    ),
    "gcp_service": (
        "BigQuery is down in the Mumbai region",
        "We used up our daily BigQuery allowance",
        "Pub/Sub is having problems and messages are not going out",
        "Cloud Storage keeps giving us internal errors",
        "The Dataflow API is switched off for this project",
    ),
}

HARMLESS: tuple[str, ...] = (
    "The error budget report for November is ready",
    "Moved the timeout discussion to next week's sync",
    "Wrote a test for the missing column case",
    "Renamed the failed-deliveries dashboard",
    "If the vendor goes down we will switch to the backup",
    "Practice run: pretended the database was unreachable",
    "The certificate will expire in 40 days, renewal is booked",
    "Raised the memory limit so the job is not killed",
    "Last week's outage is over and everything works again",
    "The old server was shut down as planned",
    "Documented what to do when the disk is full",
    "Closed the ticket about rejected logins",
    "No rows were rejected",
    "The retry handled the rate limit and the load finished",
    "Asked the partner whether they ever had an outage",
    "Removed the unused column after the consumers agreed",
    "The invalid test records were deleted from staging on purpose",
    "The empty file is expected on Sundays",
    "Added an alert for denied requests",
    "Training on access denied errors starts at ten",
    "Turned on duplicate detection",
    "The job did not fail today",
    "Example message for the wiki: connection refused",
    "The quota was increased before the sale",
    "Reviewed the crash reports from last year",
    "The exception list for customs codes was updated",
    "Planned failover drill completed",
    "The killed process was a leftover from the migration and has been cleaned up",
    "Lowered the error log retention to 14 days",
    "Finance signed off the invalid invoice policy",
)


def bundle(message: str) -> dict[str, Any]:
    return {"incident": {"id": "case", "name": "check requested", "component": "parcel-job", "detected_at": "2027-02-03T10:10:00Z"},
            "logs": [{"timestamp": "2027-02-03T10:05:00Z", "component": "parcel-job", "message": message}]}


def ask(messages: Iterable[str]) -> list[tuple[str, str]]:
    answers = []
    with tempfile.TemporaryDirectory(prefix="wording-") as folder:
        for number, message in enumerate(messages):
            path = Path(folder) / f"{number}.json"
            path.write_text(json.dumps(bundle(message)), encoding="utf-8")
            with open_bundle(path) as evidence:
                result = investigate(evidence).assessment
            answers.append((result.triage, result.primary.domain if result.primary else "none"))
    return answers


def score() -> dict[str, Any]:
    cases = [(domain, message) for domain, messages in FAILURES.items() for message in messages]
    answers = ask(message for _, message in cases)
    right = [verdict == "CONFIRMED_INCIDENT" and named == domain for (domain, _), (verdict, named) in zip(cases, answers, strict=True)]
    wrong = [(domain, named, message) for (domain, message), (verdict, named) in zip(cases, answers, strict=True)
             if verdict == "CONFIRMED_INCIDENT" and named not in (domain, "unknown", "none")]
    quiet = ask(HARMLESS)
    return {
        "failures": len(cases), "failure_type_named": sum(right),
        "failure_noticed": sum(verdict == "CONFIRMED_INCIDENT" for verdict, _ in answers),
        "wrong_type_named": len(wrong), "harmless": len(HARMLESS),
        "harmless_called_incident": sum(verdict == "CONFIRMED_INCIDENT" for verdict, _ in quiet),
        "missed": [f"{domain}: {message} -> {verdict}, {named}" for ok, (domain, message), (verdict, named)
                   in zip(right, cases, answers, strict=True) if not ok],
        "false_incidents": [m for m, (verdict, _) in zip(HARMLESS, quiet, strict=True) if verdict == "CONFIRMED_INCIDENT"],
    }


def main() -> int:
    result = score()
    for key, value in result.items():
        print(f"{key}: {value}" if not isinstance(value, list) else "\n".join([f"{key}:", *[f"  {line}" for line in value]]))
    failed = result["failure_type_named"] < 36 or result["wrong_type_named"] > 3 or result["harmless_called_incident"] > 3
    return int("--check" in sys.argv and failed)


if __name__ == "__main__":
    sys.exit(main())
