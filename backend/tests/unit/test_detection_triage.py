"""Is something wrong? Every case goes from evidence files, or live polls, to the verdict a person reads.

All evidence is SIMULATED. Values, names and limits vary on purpose: detection must follow what a metric
means, never a particular number.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.casework import CaseService
from corroborix.intake.live import LiveSources
from corroborix.live import monitor as live
from corroborix.live.monitor import LiveMonitor

START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
CALMEST_FIRST = ("FALSE_ALARM", "INSUFFICIENT_EVIDENCE", "CONFIRMED_INCIDENT")


def at(minutes: float) -> str:
    return (START + timedelta(minutes=minutes)).isoformat()


def metric(name: str, values: list[Any], component: str = "api", **extra: Any) -> dict[str, Any]:
    return {"name": name, "component": component, **extra, "samples": [{"timestamp": at(i), "value": value} for i, value in enumerate(values)]}


def alert(name: str, minute: float, component: str | None = "api", **extra: Any) -> dict[str, Any]:
    return {"alert": {"name": name, "timestamp": at(minute), "severity": "high", **({"component": component} if component else {}), **extra}}


def log(minute: float, level: str, message: str, component: str = "api") -> dict[str, Any]:
    return {"timestamp": at(minute), "level": level, "service": component, "message": message}


def runs(results: str, job: str = "api") -> dict[str, Any]:
    return {"runs": [{"run_id": f"{job}-{i}", "job": job, "started_at": at(i), "ended_at": at(i + 0.2),
                      "status": "SUCCESS" if code == "S" else "FAILED"} for i, code in enumerate(results)]}


@pytest.fixture
def case(tmp_path: Path) -> Any:
    service, count = CaseService(tmp_path / "work"), iter(range(1000))

    def investigate(**files: Any) -> dict[str, Any]:
        folder = tmp_path / f"incident-{next(count)}"
        folder.mkdir()
        for name, body in files.items():
            (folder / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
        return service.investigate_path(folder)
    return investigate


@pytest.fixture
def watch(case: Any) -> Any:
    """An alert on one metric, raised at its last reading. Without ``working`` there is nothing else to go on."""

    def look(name: str, values: list[Any], series: dict[str, Any] | None = None, working: bool = False, **stated: Any) -> dict[str, Any]:
        return case(alert=alert(name, len(values) - 1, **stated), metrics={"series": [metric(name, values, **(series or {}))]},
                    **({"runs": runs("S" * len(values))} if working else {}))
    return look


def signal(package: dict[str, Any], name: str) -> dict[str, Any]:
    return next(item for item in package["anomalies"] if item["signal"] == name)


def calm(package: dict[str, Any]) -> bool:
    return package["verdict"] == "FALSE_ALARM"


# -- availability and success (B1) ---------------------------------------------------------
@pytest.mark.parametrize("name, normal, now", [
    ("availability_percent", 99.9, 51), ("availability_percent", 99.9, 95), ("availability_ratio", 0.999, 0.51), ("availability", 0.999, 0.95),
    ("availability", 99.9, 95), ("success_rate", 0.998, 0.6), ("success_rate_percent", 99.5, 90), ("uptime_percent", 100, 97),
    ("checkout_success_ratio", 0.99, 0.93)])
def test_a_lasting_fall_in_availability_is_an_incident(watch: Any, name: str, normal: float, now: float) -> None:
    package = watch(name, [normal] * 6 + [now] * 8)
    found = signal(package, name)
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert found["harmful"] and found["direction"] == "down" and found["persistence"] == "PERSISTENT"
    assert found["observed"] < found["threshold"] < found["baseline"] and found["first_deviation"] == "2026-12-01T10:06:00Z"


@pytest.mark.parametrize("name, values", [
    ("availability_percent", [99.9, 99.92, 99.88, 99.9, 99.91, 99.87, 99.9, 99.93, 99.89, 99.9, 99.86, 99.91]),
    ("success_rate", [0.999, 0.998, 0.9992, 0.9985, 0.999, 0.9988, 0.9991, 0.9983, 0.999, 0.9989])])
def test_small_movements_near_one_hundred_percent_are_normal(watch: Any, name: str, values: list[float]) -> None:
    assert calm(watch(name, values))


def test_a_brief_dip_in_availability_that_recovered_is_not_an_incident(watch: Any) -> None:
    package = watch("availability_percent", [99.9] * 6 + [96] + [99.9] * 7)
    assert calm(package) and signal(package, "availability_percent")["persistence"] == "TRANSIENT"


# -- error rates (B2) ----------------------------------------------------------------------
@pytest.mark.parametrize("name, normal, now", [
    ("error_rate_percent", 0.1, 5), ("error_rate_percent", 0.1, 2), ("error_rate_percent", 0.1, 1), ("error_rate", 0.001, 0.05), ("error_rate", 0.001, 0.02),
    ("error_rate", 0.001, 0.01), ("http_5xx_ratio", 0.002, 0.03), ("failed_request_share", 0.0, 0.02)])
def test_a_lasting_rise_from_a_small_error_rate_is_an_incident(watch: Any, name: str, normal: float, now: float) -> None:
    package = watch(name, [normal] * 6 + [now] * 8)
    assert package["verdict"] == "CONFIRMED_INCIDENT" and signal(package, name)["persistence"] == "PERSISTENT"


@pytest.mark.parametrize("name, values", [
    ("error_rate_percent", [0.1, 0.12, 0.08, 0.11, 0.15, 0.09, 0.1, 0.13, 0.1, 0.07, 0.12, 0.1]),
    ("error_rate", [0.001, 0.0012, 0.0008, 0.0015, 0.001, 0.0011, 0.0009, 0.0014, 0.001])])
def test_small_movements_of_a_low_error_rate_are_normal(watch: Any, name: str, values: list[float]) -> None:
    assert calm(watch(name, values))


def test_a_shift_too_small_to_call_an_incident_is_not_called_a_false_alarm(watch: Any) -> None:
    for name, values in (("request_latency_ms", [200.0] * 6 + [285] * 8), ("memory_usage_percent", [60.0] * 6 + [85] * 8), ("error_rate_percent", [0.1] * 6 + [0.4] * 8)):
        package = watch(name, values)
        assert package["verdict"] == "INSUFFICIENT_EVIDENCE", name
        assert name in package["summary"]


# -- a worse value never gives a calmer verdict (B3) -----------------------------------------
SWEEPS = {
    "error_rate_percent": (0.1, [0.1, 0.2, 0.4, 0.7, 1, 1.4, 1.6, 2, 3, 4, 5, 6, 10, 40, 100]),
    "error_rate_ratio": (0.001, [0.001, 0.002, 0.004, 0.007, 0.01, 0.02, 0.05, 0.06, 0.4, 1]),
    "error_rate": (0.1, [0.1, 0.2, 0.7, 1, 1.4, 1.6, 2, 5, 6, 40]),  # no unit is stated, and the values cannot settle it
    "availability_percent": (99.9, [99.9, 99.8, 99.5, 99, 95, 90, 70, 51, 49, 10, 1, 0]),
    "success_rate": (0.999, [0.999, 0.998, 0.99, 0.95, 0.8, 0.51, 0.49, 0.1, 0]),
    "p95_latency_ms": (200, [200, 210, 240, 280, 300, 310, 400, 5000]),
    "memory_usage_percent": (60, [60, 65, 70, 80, 89, 91, 100]),
    "cpu_utilization": (0.4, [0.4, 0.45, 0.55, 0.7, 0.9, 1.0]),
    "null_rate_percent": (0.2, [0.2, 1, 1.4, 1.6, 3, 5, 6, 30]),
    "null_rate": (0.002, [0.002, 0.01, 0.04, 0.06, 0.5, 1]),
}


@pytest.mark.parametrize("name", SWEEPS)
@pytest.mark.parametrize("stated", [{}, {"threshold": True}], ids=["learned", "stated limit"])
def test_a_worse_value_never_gives_a_calmer_verdict(watch: Any, name: str, stated: dict[str, Any]) -> None:
    normal, values = SWEEPS[name]
    limit = {"threshold": values[len(values) // 2]} if stated else {}
    verdicts = [watch(name, [normal] * 6 + [value] * 8, working=True, **limit)["verdict"] for value in values]
    ranks = [CALMEST_FIRST.index(verdict) for verdict in verdicts]
    assert ranks == sorted(ranks), list(zip(values, verdicts))
    # 0.1 without a unit is 0.1% or 10% of all work. The first is healthy and the second is not, so it is not called calm.
    assert ranks[0] == (1 if name == "error_rate" else 0) and ranks[-1] == 2


def test_a_ratio_and_a_percentage_of_the_same_thing_get_the_same_verdict(watch: Any) -> None:
    for share in (0.001, 0.003, 0.01, 0.03, 0.2, 0.9):
        ratio = watch("error_ratio", [0.001] * 6 + [share] * 8)["verdict"]
        percent = watch("error_percent", [0.1] * 6 + [share * 100] * 8)["verdict"]
        labelled = watch("error_rate", [0.1] * 6 + [share * 100] * 8, series={"unit": "percent"})["verdict"]
        assert ratio == percent == labelled, share


def test_the_stated_unit_wins_over_the_usual_one(watch: Any) -> None:
    """0.1% to 0.3% is a small step. Read as ratios, the same numbers would be a third of all requests."""

    values = [0.1] * 6 + [0.3] * 8
    assert watch("error_rate", values, series={"unit": "%"})["verdict"] != "CONFIRMED_INCIDENT"
    assert watch("error_rate", values, series={"unit": "ratio"})["verdict"] == "CONFIRMED_INCIDENT"


# -- limits stated by the alert (B4) ---------------------------------------------------------
def test_a_breach_of_the_alerts_own_limit_is_an_incident(watch: Any) -> None:
    package = watch("error_rate", [0.001] * 6 + [0.04] * 8, value=0.04, threshold=0.01)
    found = signal(package, "error_rate")
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert found["threshold"] == 0.01 and found["threshold_source"] == "stated in the evidence"


@pytest.mark.parametrize("name, values, limit", [
    ("request_latency_ms", [100.0] * 6 + [130] * 8, 120), ("error_rate_percent", [0.1] * 6 + [0.4] * 8, 0.3),
    ("availability_percent", [99.95] * 6 + [99.6] * 8, 99.9), ("disk_usage_percent", [80.0] * 6 + [92] * 8, 90)])
def test_a_lasting_breach_counts_even_if_the_step_is_small(watch: Any, name: str, values: list[float], limit: float) -> None:
    package = watch(name, values, value=values[-1], threshold=limit)
    assert package["verdict"] == "CONFIRMED_INCIDENT" and signal(package, name)["threshold"] == limit


def test_a_limit_already_breached_when_the_window_opens(watch: Any) -> None:
    assert watch("request_latency_ms", [900.0] * 10, value=900, threshold=500)["verdict"] == "CONFIRMED_INCIDENT"


def test_a_value_below_the_stated_limit_is_calm(watch: Any) -> None:
    assert calm(watch("error_rate", [0.002] * 14, value=0.002, threshold=0.01))
    assert calm(watch("consumer_lag", [40, 42, 39, 41, 40, 43, 41, 40], value=40, threshold=1000))


def test_a_brief_breach_that_recovered_is_a_false_alarm(watch: Any) -> None:
    package = watch("error_rate", [0.001] * 6 + [0.04] + [0.001] * 7, value=0.04, threshold=0.01)
    assert calm(package) and signal(package, "error_rate")["persistence"] == "TRANSIENT"


def test_a_breach_with_no_later_reading_is_not_a_false_alarm(case: Any) -> None:
    """The readings end before the alert, so nothing shows that the breach is over, however well the runs went."""

    package = case(alert=alert("error_rate", 30, value=0.04, threshold=0.01), metrics={"series": [metric("error_rate", [0.001] * 8)]}, runs=runs("S" * 8))
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE"
    package = case(alert=alert("error_rate", 8, value=0.04, threshold=0.01), runs=runs("S" * 8))
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_no_limit_is_invented(watch: Any) -> None:
    for stated in ({}, {"threshold": None}, {"threshold": "high"}, {"threshold": ""}):
        assert calm(watch("error_rate", [0.002] * 14, **stated))
        found = signal(watch("error_rate", [0.002] * 6 + [0.05] * 8, **stated), "error_rate")
        assert found["threshold_source"] == "learned from its own earlier readings"


def test_a_limit_in_another_scale_is_not_applied_silently(watch: Any) -> None:
    """The alert says 0.4 where the metric reads 0.004: a percentage beside a ratio, or another metric altogether."""

    package = watch("error_rate", [0.004] * 14, value=0.4, threshold=0.1)
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE" and "scale" in package["summary"]


def test_a_limit_with_its_unit_is_converted(watch: Any) -> None:
    for stated in ({"value": 4, "threshold": 1, "unit": "percent"}, {"value": "4%", "threshold": "1%"}):
        found = signal(watch("error_ratio", [0.001] * 6 + [0.04] * 8, **stated), "error_ratio")
        assert found["threshold"] == pytest.approx(0.01) and found["threshold_source"] == "stated in the evidence"


def test_a_limit_that_fits_two_services_belongs_to_neither(case: Any) -> None:
    series = {"series": [metric("request_latency_ms", [100.0] * 10, "web"), metric("request_latency_ms", [300.0] * 10, "batch")]}
    unclear = case(alert=alert("request_latency_ms", 9, component=None, value=300, threshold=200), metrics=series)
    assert unclear["verdict"] == "INSUFFICIENT_EVIDENCE"
    named = case(alert=alert("request_latency_ms", 9, component="web", value=100, threshold=200), metrics=series)
    assert calm(named)


def test_a_metric_that_only_brushes_a_tight_limit_is_calm(case: Any) -> None:
    values = [29, 31, 30, 32, 30, 31, 29, 31]
    assert calm(case(alert=alert("cpu_percent", 7, value=31, threshold=30), metrics={"series": [metric("cpu_percent", values)]}, runs=runs("S" * 8)))


# -- error logs (W3) -------------------------------------------------------------------------
def cited(package: dict[str, Any]) -> str:
    return " ".join(item["text"] for item in package["evidence"])


def test_one_isolated_error_line_is_kept_but_confirms_nothing(case: Any) -> None:
    package = case(logs=[log(5, "ERROR", "cache refresh hit an unexpected state"), log(6, "INFO", "listening on port 80")])
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert "cache refresh hit an unexpected state" in cited(package)
    assert package["missing_evidence"]


def test_one_error_exported_twice_is_still_one_error(case: Any) -> None:
    line = log(5, "ERROR", "cache refresh hit an unexpected state")
    assert case(logs=[line, line])["verdict"] == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("files", [
    {"logs": [log(5, "ERROR", "could not write batch"), log(6, "ERROR", "could not write batch"), log(8, "ERROR", "could not write batch")]},
    {"logs": [log(5, "ERROR", "could not write batch")], "runs": runs("SSSSF")},
    {"logs": [log(7, "ERROR", "could not write batch")], "metrics": {"series": [metric("error_rate", [0.001] * 6 + [0.2] * 6)]}},
    {"logs": [log(5, "ERROR", "could not write batch"), log(5.1, "ERROR", "no answer from api", "web")]},
    {"logs": [log(5, "ERROR", "could not write batch")], "alert": alert("batch failures", 6)},
], ids=["repeated", "failed run", "abnormal metric", "two services", "alert"])
def test_a_corroborated_error_is_an_incident(case: Any, files: dict[str, Any]) -> None:
    package = case(**files)
    assert package["verdict"] == "CONFIRMED_INCIDENT" and "could not write batch" in cited(package)


def test_an_alert_that_its_own_metric_disproves_does_not_back_up_an_error(case: Any) -> None:
    package = case(alert=alert("request_latency_ms", 11), logs=[log(7, "ERROR", "client closed the page early")],
                   metrics={"series": [metric("request_latency_ms", [100, 101, 99, 100, 102, 98, 100, 101, 99, 100, 100, 101])]})
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE"


# -- baselines (W4) --------------------------------------------------------------------------
def test_a_healthy_start_is_still_learned_as_before(watch: Any) -> None:
    found = signal(watch("request_latency_ms", [100, 104, 98, 101, 99, 100] + [400] * 6), "request_latency_ms")
    assert found["baseline"] == pytest.approx(101, abs=3) and found["first_deviation"] == "2026-12-01T10:06:00Z"
    assert found["threshold_source"] == "learned from its own earlier readings"


@pytest.mark.parametrize("name, values", [
    ("error_rate", [0.3, 0.31] * 5), ("availability_percent", [52.0, 51] * 5), ("success_rate", [0.6] * 10), ("error_rate_percent", [30.0] * 10),
    ("request_latency_ms", [900.0] * 6 + [100] * 8)], ids=["errors", "availability", "success", "percent", "already recovering"])
def test_a_window_that_opens_during_the_incident_has_no_normal(watch: Any, name: str, values: list[float]) -> None:
    package = watch(name, values)
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE" and "normal" in package["summary"]


def test_a_level_that_never_changed_is_normal_only_if_something_shows_it(watch: Any) -> None:
    """900 ms may be this service on a good day, or an incident that began before the readings."""

    assert watch("request_latency_ms", [900.0] * 10)["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert calm(watch("request_latency_ms", [900.0] * 10, working=True)) and calm(watch("request_latency_ms", [900.0] * 10, threshold=1500))


def test_an_unhealthy_start_that_gets_worse_is_still_an_incident(watch: Any) -> None:
    assert watch("error_rate", [0.2] * 6 + [0.7] * 8)["verdict"] == "CONFIRMED_INCIDENT"


@pytest.mark.parametrize("values", [[0.05], [0.001, 0.05], [0.001, 0.05, 0.05]])
def test_one_or_two_readings_do_not_show_what_is_normal(watch: Any, values: list[float]) -> None:
    assert watch("error_rate", values)["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_a_spike_does_not_become_part_of_normal(watch: Any) -> None:
    assert calm(watch("error_rate", [0.001, 0.001, 0.3, 0.001, 0.001, 0.001, 0.001, 0.001, 0.001, 0.001, 0.001, 0.001]))
    found = signal(watch("error_rate", [0.001, 0.001, 0.3, 0.001, 0.001] + [0.001] * 4 + [0.05] * 8), "error_rate")
    assert found["baseline"] == 0.001 and found["harmful"] and found["first_deviation"] == "2026-12-01T10:09:00Z"


def test_unusable_readings_are_skipped_safely(watch: Any) -> None:
    package = watch("error_rate", [0.001, None, "n/a", 0.001, 0.001, 0.001, 0.001, 0.001] + [0.05, None, 0.05, 0.05, 0.05])
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert calm(watch("error_rate", [0.0] * 12)) and calm(watch("request_latency_ms", [0.0] * 12, working=True))


# -- the live monitor uses the same rules ------------------------------------------------------
@pytest.fixture
def poll(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    def once(name: str, values: list[float]) -> bool:
        class Cases:
            root = tmp_path / name

            def investigate_capture(self, folder: Path) -> dict[str, Any]:
                return {"case_id": "case"}
        sources = LiveSources("t", {"api": "http://127.0.0.1:1"}, {"runs": "/runs", "metrics": "/metrics"})
        monkeypatch.setattr(sources, "get", lambda service, kind: (
            {"runs": [{"status": "SUCCESS"}]} if kind == "runs" else {"series": [metric(name, values)]}, {}))
        monkeypatch.setattr(live, "capture", lambda *_, **__: None)
        return LiveMonitor(sources, Cases()).check() is not None  # type: ignore[arg-type]
    return once


@pytest.mark.parametrize("name, normal, bad", [("availability_percent", 99.9, 95.0), ("error_rate", 0.001, 0.02), ("error_rate_percent", 0.1, 3.0)])
def test_the_monitor_opens_a_case_for_a_lasting_shift_only(poll: Any, name: str, normal: float, bad: float) -> None:
    assert poll(name, [normal] * 16 + [bad] * 3)
    assert not poll(name, [normal] * 16 + [bad] * 2)
    assert not poll(name, [normal] * 16 + [bad] + [normal] * 3)
    assert not poll(name, [normal] * 19)
    assert not poll(name, [normal] * 10 + [bad] * 3)  # too early to know what chance does to so small a step


@pytest.mark.parametrize("name, normal, bad", [("availability_percent", 99.9, 60.0), ("error_rate", 0.001, 0.3)])
def test_the_monitor_does_not_wait_longer_for_a_large_shift(poll: Any, name: str, normal: float, bad: float) -> None:
    assert poll(name, [normal] * 10 + [bad] * 3)


def test_a_service_with_few_requests_is_not_an_incident(poll: Any) -> None:
    """One failure in a hundred requests is a full point. Seeded chance, at a steady half percent."""

    opened = 0
    for seed in range(20):
        chance = random.Random(seed)
        values = [sum(chance.random() < 0.005 for _ in range(100)) / 100 for _ in range(60)]
        opened += any(poll("error_rate", values[:count]) for count in range(9, 61, 3))
    assert opened <= 2
