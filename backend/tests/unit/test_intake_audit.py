"""The index at intake says where to look. It may not open sealed data, keep secrets, support a claim or stretch the budget.

All evidence is SIMULATED. The "sealed" folders here are made up by the tests.
"""

from __future__ import annotations

import inspect
import json
import pickle
import random
import sys
import time
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import POOL_ERROR, noisy, pool_incident, write
from test_scenarios import alert, at, change, runs

from corroborix.agent import investigate
from corroborix.agent.planner import Question, RulePlanner
from corroborix.approval.render import render_markdown
from corroborix.casework import CaseService
from corroborix.intake import IntakeError, open_bundle
from corroborix.intake.bundle import _extract
from corroborix.intake.index import MAX_NAMES, MAX_SCANNED, NameIndex
from corroborix.intake.model import MENTIONED, OTHER, OWN, UNKNOWN, UNSIGNED, norm
from corroborix.reasoning.assess import assess
from corroborix.reasoning.stability import stability

_touched: list[str] = []
_armed = False


def _hook(event: str, args: tuple[Any, ...]) -> None:
    if _armed and event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, bytes, Path)):
        _touched.append(str(args[0]))


sys.addaudithook(_hook)


def _watch(act: Callable[[], Any]) -> list[str]:
    """Every path that is opened or listed while ``act`` runs, as the interpreter itself reports it."""

    global _armed
    _touched.clear()
    _armed = True
    try:
        act()
    finally:
        _armed = False
    return list(_touched)


# -- sealed data ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["held_out", "held-out", "HELD_OUT", "held_out.py", "held_out_v2"])
def test_sealed_data_is_never_listed_opened_or_indexed(tmp_path: Path, name: str) -> None:
    root = write(tmp_path / "case", pool_incident())
    sealed = root / "evaluation" / name
    if "." in name:
        sealed.parent.mkdir()
        sealed.write_text("canary = 'pricing'")
    else:
        sealed.mkdir(parents=True)
        (sealed / "canary.json").write_text('{"component": "canary-service"}')
    (root / "link.json").symlink_to(sealed if "." in name else sealed / "canary.json")
    package: dict[str, Any] = {}
    paths = _watch(lambda: package.update(CaseService(tmp_path / "work").investigate_path(root)))
    assert paths and not [path for path in paths if name in path]
    assert "canary" not in json.dumps(package)
    listed = {item["source_id"]: item for item in package["sources"]}
    assert listed[f"evaluation/{name}"]["status"] == "unsupported" and not listed[f"evaluation/{name}"]["sha256"]


def test_sealed_data_in_an_archive_stays_packed_and_cannot_be_opened_directly(tmp_path: Path) -> None:
    archive = tmp_path / "case.zip"
    with zipfile.ZipFile(archive, "w") as made:
        for name, value in pool_incident().items():
            made.writestr(name, json.dumps(value))
        made.writestr("held_out/canary.json", '{"component": "canary"}')
    with open_bundle(archive) as evidence:
        found = {source.id: source for source in evidence.sources()}
        assert found["held_out"].status == "unsupported" and "held_out/canary.json" not in found
    unpacked = tmp_path / "unpacked"
    assert _extract(archive, unpacked) == ["held_out"] and not (unpacked / "held_out").exists()
    folder = write(tmp_path / "held_out", pool_incident())
    for path in (folder, folder / "alert.json"):
        with pytest.raises(IntakeError, match="sealed"), open_bundle(path):
            pass


def test_a_link_that_leaves_the_folder_is_not_followed_not_even_for_a_hash(tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text('{"component": "canary"}')
    root = write(tmp_path / "case", pool_incident())
    (root / "link.json").symlink_to(outside)

    def act() -> None:
        with open_bundle(root) as evidence:
            source = next(item for item in evidence.sources() if item.id == "link.json")
            assert source.status == "unsupported" and not source.sha256
    assert not [path for path in _watch(act) if "outside" in path]


# -- secrets --------------------------------------------------------------------------------------------------
SECRETS = ("AKIAIOSFODNN7EXAMPLE", "ghp_16C7e42F292c6912E7710c838347Ae178B4a", "hunter2-Sup3rS3cret", "jane.roe@example.com")


def test_no_secret_reaches_the_index_the_name_cache_or_a_report(tmp_path: Path) -> None:
    files = noisy(pool_incident(), 25)
    files["leak.log"] = "".join(f"{at(3)} INFO billing: key {SECRETS[0]} token={SECRETS[1]} password={SECRETS[2]} from {SECRETS[3]}\n" for _ in range(3))
    files["leak.json"] = {"logs": [{"timestamp": at(3), "level": "INFO", "service": secret, "message": f"x {secret}"} for secret in (*SECRETS[:2], SECRETS[3])]}
    files["words.log"] = "".join(f"{at(3)} INFO billing: word{number}q\n" for number in range(400))
    root = write(tmp_path / "case", files)
    norm.cache_clear()
    with open_bundle(root) as evidence:
        kept = pickle.dumps(evidence._index).decode("latin-1").lower()
        assert norm.cache_info().currsize < 100  # words of the evidence are not left in a cache of the process
    package = CaseService(tmp_path / "work").investigate_path(root)
    shown = (json.dumps(package) + render_markdown(package)).lower()
    for secret in SECRETS:
        assert secret.lower() not in kept and norm(secret) not in kept and secret.lower() not in shown


def test_the_index_keeps_names_and_nothing_that_was_said(tmp_path: Path) -> None:
    files = {**pool_incident(), "note.log": f"{at(3)} ERROR pricing: marmalade 48151623 refused\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        kept = pickle.dumps(evidence._index).decode("latin-1").lower()
    assert "pricing" in kept and not [word for word in ("marmalade", "48151623", "refused", at(3).lower()) if word in kept]


# -- the budget and the reasoning -----------------------------------------------------------------------------
@pytest.mark.parametrize("budget", [1, 2, 5, 20])
def test_only_what_a_counted_read_returned_reaches_the_reasoning(tmp_path: Path, budget: int) -> None:
    with open_bundle(write(tmp_path, noisy(pool_incident(), 40))) as evidence:
        asked: list[str] = []
        real = evidence.read
        evidence.read = lambda source_id: (asked.append(source_id), real(source_id))[1]  # type: ignore[method-assign]
        run = investigate(evidence, budget=budget)
    counted = [step.source for step in run.steps]
    assert asked == counted and len(counted) == len(set(counted)) <= budget
    assert {item.source_id for item in run.observations} <= set(counted)
    cited = {i for finding in run.assessment.findings for i in finding.cited()}
    assert cited <= {item.id for item in run.observations}


@pytest.mark.parametrize("seed", range(12))
def test_an_index_that_lies_can_cost_an_answer_but_never_make_one(tmp_path: Path, seed: int) -> None:
    chance = random.Random(seed)
    files = noisy(pool_incident(), 30)
    files["checks.log"] = f"{at(8)} ERROR orders: unique check failed: 37 duplicate rows for key order_id\n"
    with open_bundle(write(tmp_path, files)) as evidence:
        evidence.closeness = lambda *_: chance.choice((OWN, UNSIGNED, MENTIONED, UNKNOWN, OTHER))  # type: ignore[method-assign]
        evidence.kinds_inside = lambda *_: (chance.choice(("log", "change", "edge", "metric")),)  # type: ignore[method-assign]
        run = investigate(evidence)
    alone = assess(run.observations)  # the same records, without any index
    claims = {(item.key, item.grade) for item in alone.findings if item.root_status == "IDENTIFIED"}
    assert {(item.key, item.grade) for item in run.assessment.findings if item.root_status == "IDENTIFIED"} <= claims
    assert run.assessment.triage == alone.triage and len(run.steps) <= 20


# -- broken and huge files --------------------------------------------------------------------------------------
def test_broken_files_do_not_stop_intake_or_count_as_evidence(tmp_path: Path) -> None:
    root = write(tmp_path, pool_incident())
    broken = {"cut.json": b'{"logs": [{"service": "pricing", "mess', "latin.log": b"\xff\xfe\xfa pricing", "zero.json": b"", "nul.log": b"pricing\x00\x00",
              "deep.json": b"[" * 100_000, "bom.json": b"\xef\xbb\xbf{\"changes\": []}", "list.json": b"[1, null, \"x\"]", "image.png": b"\x89PNG"}
    for name, raw in broken.items():
        (root / name).write_bytes(raw)
    with open_bundle(root) as evidence:
        for source in evidence.sources():
            assert evidence.closeness(source.id, {"pricing"}) in range(5)
        run = investigate(evidence)
    assert run.assessment.triage == "CONFIRMED_INCIDENT" and not {item.source_id for item in run.observations} & {"latin.log", "zero.json", "deep.json", "image.png"}


def test_a_file_over_the_limit_is_not_opened(tmp_path: Path) -> None:
    root = write(tmp_path, pool_incident())
    (root / "huge.log").write_bytes(b"x" * (20 * 1024 * 1024 + 1))

    def act() -> None:
        with open_bundle(root) as evidence:
            assert next(item for item in evidence.sources() if item.id == "huge.log").status == "unsupported"
    assert not [path for path in _watch(act) if "huge" in path]


def test_what_was_not_scanned_to_the_end_is_unknown_and_not_somebody_elses() -> None:
    index = NameIndex()
    text = '{"service": "billing"}' + " " * MAX_SCANNED + '{"service": "pricing"}'
    for source_id, content in (("alert.json", '{"service": "pricing"}'), ("long.json", text), ("short.json", '{"service": "billing"}')):
        index.learn(source_id, content)
    for source_id, content in (("long.json", text), ("short.json", '{"service": "billing"}')):
        index.find(source_id, content)
    assert index.closeness("long.json", {"pricing"}) == UNKNOWN and index.closeness("short.json", {"pricing"}) == OTHER


def test_the_number_of_names_is_bounded() -> None:
    index = NameIndex()
    index.learn("a.json", "".join(f'{{"service": "svc-{number}"}}\n' for number in range(MAX_NAMES + 500)))
    assert len(index._names) <= MAX_NAMES and index.closeness("b.json", {f"svc-{MAX_NAMES + 400}"}) == UNKNOWN


@pytest.mark.parametrize("text", ["a" * MAX_SCANNED, '"' * MAX_SCANNED, "service=" * 250_000, '"service" ' * 200_000, "ERROR " * 300_000, "a." * 1_000_000,
                                  '"component"' + " " * 1_900_000, "from " * 400_000, "ERROR :::: [" * 160_000], ids=lambda text: text[:12].strip())
def test_hostile_text_does_not_slow_the_index_down(text: str) -> None:
    index, began = NameIndex(), time.perf_counter()
    index.learn("a.log", text, ("edge",))
    index.find("a.log", text)
    assert time.perf_counter() - began < 10


# -- whose is it ------------------------------------------------------------------------------------------------
def _place(files: dict[str, Any], folder: Path, name: str = "pricing") -> dict[str, int]:
    with open_bundle(write(folder, {"alert.json": alert(name, "run failures", 10), **files})) as evidence:
        return {source.id: evidence.closeness(source.id, {norm(name)}) for source in evidence.sources()}


def test_ownership_comes_from_what_is_declared(tmp_path: Path) -> None:
    def line(service: str, message: str = "ok") -> dict[str, Any]:
        return {"timestamp": at(1), "level": "INFO", "service": service, "message": message}
    found = _place({
        "billing.json": {"logs": [line("pricing")]},                              # a misleading name
        "pricing-notes.json": {"logs": [line("billing")]},                        # and the reverse
        "both.json": {"logs": [line("billing"), line("pricing")]},
        "mention.json": {"logs": [line("billing", "call to pricing ok")]},
        "logfmt.log": f"{at(1)} level=info service=billing msg=\"call to pricing\"\n",
        "plain.log": f"{at(1)} INFO billing: call to pricing\n", "own.log": f"{at(1)} INFO pricing: started\n",
        "table.csv": f"timestamp,service,value\n{at(1)},pricing,3\n", "map.json": {"edges": [{"from": "pricing", "to": "web"}]},
        "free.txt": "the call to pricing was slow\n", "nobody/data.txt": "restarted by hand\n", "logs/7.txt": "restarted by hand\n"}, tmp_path)
    assert {name for name, how in found.items() if how == OWN} == {"alert.json", "billing.json", "both.json", "own.log", "table.csv", "map.json"}
    assert {name for name, how in found.items() if how == MENTIONED} == {"mention.json", "logfmt.log", "plain.log"}
    assert (found["free.txt"], found["nobody/data.txt"], found["logs/7.txt"], found["pricing-notes.json"]) == (UNSIGNED, UNKNOWN, UNKNOWN, OTHER)


def test_a_name_with_spaces_is_one_name(tmp_path: Path) -> None:
    files = {"alert.json": alert("hub_builder", "run failures", 10), "runs.json": {"runs": runs("hub builder", "SSSSSSFFFF", POOL_ERROR)},
             "a.log": f"{at(6)} level=error service=hub builder msg=\"{POOL_ERROR}\"\n", "b.log": f"{at(7)} ERROR hub builder: {POOL_ERROR}\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        assert evidence.closeness("a.log", {"hub-builder"}) < MENTIONED
        items = [item for source in evidence.sources() for item in evidence.read(source.id)]
    result = assess(items)
    assert {norm(item.component) for item in result.findings} == {"hub-builder"}


def test_a_line_that_spells_the_name_with_other_separators_is_about_it(tmp_path: Path) -> None:
    files = {"alert.json": alert("hub_builder", "run failures", 10), "client.log": f"{at(7)} ERROR hub builder: {POOL_ERROR}\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        items = [item for source in evidence.sources() for item in evidence.read(source.id)]
    assert {item.component for item in assess(items).findings} == {"hub_builder"}


def test_the_type_of_a_file_without_a_telling_name_is_read_from_its_fields(tmp_path: Path) -> None:
    files = {"1.json": {"series": [{"name": "cpu", "component": "a", "samples": [{"timestamp": at(1), "value": 1}]}]}, "2.json": [{"change_id": "c", "component": "a"}],
             "3.json": [{"from": "a", "to": "b"}], "4.json": [{"level": "INFO", "message": "ok"}], "5.txt": f"{at(1)} ERROR billing: no\n", "6.txt": "a letter\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        assert [evidence.kinds_inside(name) for name in files] == [("metric",), ("change",), ("edge",), ("log",), ("log",), ()]


def test_the_failing_components_own_change_comes_before_changes_that_mention_it(tmp_path: Path) -> None:
    files: dict[str, Any] = {**pool_incident(), "zz-deployments.json": {"deployments": [{"deployment_id": "rel-8", "service": "pricing", "deployed_at": at(5), "summary": "New pool. " + "Reviewed. " * 40}]}}
    for number in range(40):
        files[f"changes/{number:03d}.json"] = {"changes": [{**change(f"o{number}", f"other{number}", 4, "a.b", 1, 2), "summary": "Asked for by pricing"}]}
    with open_bundle(write(tmp_path, files)) as evidence:
        asked = Question("refute", "Could a rival cause lie elsewhere?", ("change",), None)
        state = {"about": evidence.closeness, "related": {"pricing"}, "rivals": {"pricing"}}
        picked = RulePlanner().choose([asked], [item for item in evidence.sources() if "change" in item.kinds and item.id != "changes.json"], state)
    assert picked and picked.source.id == "zz-deployments.json"


def test_a_short_name_is_not_stretched_to_a_longer_one(tmp_path: Path) -> None:
    files = {"alert.json": alert("hub", "run failures", 10), "runs.json": {"runs": runs("hub builder", "SSSS")},
             "a.log": f"{at(6)} level=error service=hub msg=\"hub builder answered: {POOL_ERROR}\"\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        items = [item for source in evidence.sources() for item in evidence.read(source.id)]
    assert {item.component for item in assess(items).findings} == {"hub"}


# -- the two changes to the reasoning ---------------------------------------------------------------------------
def test_the_new_parameter_is_optional_named_and_off() -> None:
    for function in (assess, stability):
        found = inspect.signature(function).parameters["incomplete"]
        assert found.default == () and found.kind is inspect.Parameter.KEYWORD_ONLY


def test_an_incomplete_record_can_only_lower_a_conclusion(tmp_path: Path) -> None:
    order = ["NONE", "LOW", "MEDIUM", "HIGH"]
    data = {"alert.json": alert("orders", "duplicate rows", 10), "checks.log": f"{at(8)} ERROR orders: unique check failed: 37 duplicate rows for key order_id\n",
            "changes.json": {"changes": [change("chg-1", "billing", 4, "log.retention_days", 7, 14)]}}
    for number, files in enumerate((data, pool_incident(), {"alert.json": alert("web", "slow", 5)})):
        with open_bundle(write(tmp_path / str(number), files)) as evidence:
            items = [item for source in evidence.sources() for item in evidence.read(source.id)]
        whole, partial = assess(items), assess(items, incomplete=("change",))
        assert repr(assess(items, incomplete=())) == repr(whole) and partial.triage == whole.triage
        claims = {item.key: item.grade for item in whole.findings if item.root_status == "IDENTIFIED"}
        for item in partial.findings:
            if item.root_status == "IDENTIFIED":
                assert item.key in claims and order.index(item.grade) <= order.index(claims[item.key])
