"""Read-only access to a recorded incident: a folder, a ZIP or a single JSON file.

Reading goes through the existing ``FileBundleGateway`` so containment, the closed
read-only operation list and SHA-256 provenance apply to every file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from collections.abc import Collection, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

from corroborix.gateway import FileBundleGateway
from corroborix.gateway.gateway import GatewayError
from corroborix.security import SanitizeReport

from .index import MAX_SCANNED, NameIndex
from .model import Observation, Source
from .parse import kind_hints, parse_source

MAX_FILES = 500
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 200 * 1024 * 1024
MAX_RATIO = 200
_TEXT = {".json", ".jsonl", ".ndjson", ".yaml", ".yml", ".csv", ".tsv", ".log", ".txt", ".md", ".rst",
         ".sql", ".py", ".diff", ".patch", ".java", ".scala", ".sh", ".tf", ".conf", ".cfg", ".ini",
         ".toml", ".properties", ".out", ".err", ""}


# Evaluation data that must stay sealed. It is named as not opened, and never listed, read, hashed or indexed.
_SEALED = re.compile(r"(?i)held[_\- ]?out(?![a-z])")


class IntakeError(ValueError):
    """The bundle is unsafe or unusable. The message never contains file contents."""


def _extract(archive: Path, target: Path) -> list[str]:
    """Unpack, and return the sealed entries that were left packed."""

    sealed: set[str] = set()
    try:
        with zipfile.ZipFile(archive) as bundle:
            entries = [item for item in bundle.infolist() if not item.is_dir()]
            if len(entries) > MAX_FILES:
                raise IntakeError(f"the ZIP holds more than {MAX_FILES} files")
            if sum(item.file_size for item in entries) > MAX_TOTAL_BYTES:
                raise IntakeError("the ZIP is too large when unpacked")
            for item in entries:
                name = item.filename.replace("\\", "/")
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or re.match(r"[A-Za-z]:", name) or "\x00" in name:
                    raise IntakeError("the ZIP contains an unsafe path")
                if stat.S_ISLNK(item.external_attr >> 16):
                    raise IntakeError("the ZIP contains a symbolic link")
                if item.flag_bits & 0x1:
                    raise IntakeError("the ZIP is password-protected")
                if item.file_size > MAX_FILE_BYTES or item.file_size > MAX_RATIO * max(item.compress_size, 1024):
                    raise IntakeError("the ZIP contains an oversized or suspiciously compressed file")
                if path.parts[0] == "__MACOSX" or path.name == ".DS_Store":
                    continue
                if (cut := next((index for index, part in enumerate(path.parts) if _SEALED.match(part)), None)) is not None:
                    sealed.add("/".join(path.parts[:cut + 1]))
                    continue
                destination = target.joinpath(*path.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(item) as source, destination.open("wb") as sink:
                    data = source.read(MAX_FILE_BYTES + 1)
                    if len(data) > MAX_FILE_BYTES:
                        raise IntakeError("the ZIP contains an oversized file")
                    sink.write(data)
    except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError) as exc:
        raise IntakeError("the file is not a readable ZIP archive") from exc
    return sorted(sealed)


class BundleEvidence:
    """Lists every source up front and parses one only when the investigation asks."""

    mode = "BUNDLE"

    def __init__(self, root: Path, name: str, only: str | None = None, sealed: Sequence[str] = ()) -> None:
        self.name = name
        self._gateway = FileBundleGateway(root, manifest_name="\x20no-manifest")
        self._root = root.resolve()
        self._report = SanitizeReport()
        self._sources: dict[str, Source] = {}
        self._sections: dict[str, tuple[str, Any, str]] = {}
        self._index = NameIndex()
        for locator in sealed:
            self._refuse(locator, "sealed evaluation data: not opened")
        self._catalogue(only)

    # -- catalogue -------------------------------------------------------------
    def _catalogue(self, only: str | None) -> None:
        paths = [self._root / only] if only else self._walk()
        if len(paths) > MAX_FILES:
            raise IntakeError(f"the bundle holds more than {MAX_FILES} files")
        if not paths and not self._sources:
            raise IntakeError("the bundle contains no files")
        if only and paths[0].suffix.lower() == ".json":
            # Nothing else is in this case, so an unreadable file must not turn into a verdict.
            try:
                json.loads(paths[0].read_text(encoding="utf-8-sig"))
            except json.JSONDecodeError:
                raise IntakeError("the file is not valid JSON") from None
            except ValueError:
                raise IntakeError("the file is not UTF-8 text") from None
            except RecursionError:
                raise IntakeError("the JSON is nested too deeply") from None
        declared: dict[str, dict[str, Any]] = {}
        for path in paths:
            relative = path.relative_to(self._root).as_posix()
            if path.name.lower() in ("manifest.json", "incident.json", "bundle.json", "case.json") or only:
                declared.update(self._declared(relative, relative.rpartition("/")[0]))
        for path in paths:
            self._register(path, declared)
        self._look_up_names()
        present = {source.locator for source in self._sources.values()}
        for locator, entry in declared.items():
            if locator not in present and not any(item.startswith(locator + "/") for item in present):
                self._add(Source(id=locator, locator=locator, status="missing",
                                 kinds=kind_hints(f"{entry.get('kind') or ''} {entry.get('key') or ''} {locator}"),
                                 detail="named in the manifest but not in the bundle"))

    def _refuse(self, locator: str, why: str) -> None:
        self._add(Source(id=locator, locator=locator, status="unsupported", detail=why))

    def _walk(self) -> list[Path]:
        """Every file that may be opened. Sealed data and links that leave the folder are named, and not followed."""

        found: list[Path] = []
        for folder, folders, files in os.walk(self._root, followlinks=False):
            here = Path(folder)
            for name in [item for item in folders if _SEALED.match(item)]:
                self._refuse((here / name).relative_to(self._root).as_posix(), "sealed evaluation data: not opened")
            folders[:] = [item for item in folders if not item.startswith(".") and not _SEALED.match(item)]
            for name in files:
                path = here / name
                if name.startswith("."):
                    continue
                if _SEALED.match(name):
                    self._refuse(path.relative_to(self._root).as_posix(), "sealed evaluation data: not opened")
                elif path.is_symlink() and (not (target := path.resolve()).is_relative_to(self._root) or any(map(_SEALED.match, target.relative_to(self._root).parts))):
                    self._refuse(path.relative_to(self._root).as_posix(), "a link to something that may not be opened")
                elif path.is_file():
                    found.append(path)
        return sorted(found)

    def _declared(self, locator: str, folder: str) -> dict[str, dict[str, Any]]:
        """Optional manifest: names, emitters and lineages. Never treated as proof."""

        try:
            payload = json.loads(self._gateway.call("read_text", locator, purpose="TRIAGE").content or "")
        except (GatewayError, ValueError, RecursionError):
            return {}
        entries = payload.get("sources") or payload.get("files") if isinstance(payload, dict) else None
        found: dict[str, dict[str, Any]] = {}
        if isinstance(entries, dict):
            entries = [{"key": key, "locator": value} for key, value in entries.items() if isinstance(value, str)]
        for entry in entries if isinstance(entries, list) else []:
            entry = {"locator": entry} if isinstance(entry, str) else entry
            name = entry.get("locator") or entry.get("path") or entry.get("file") if isinstance(entry, dict) else None
            if isinstance(name, str) and ".." not in name and re.search(r"\.\w+$", name):
                found[f"{folder}/{name}" if folder else name] = entry
        return found

    def _add(self, source: Source) -> None:
        self._sources[source.id] = source

    def _register(self, path: Path, declared: dict[str, dict[str, Any]]) -> None:
        relative = path.relative_to(self._root).as_posix()
        entry = declared.get(relative, {})
        label = f"{entry.get('kind') or ''} {entry.get('key') or ''} {relative}"
        source = Source(id=relative, locator=relative, size=path.stat().st_size, kinds=kind_hints(label),
                        emitter=entry.get("emitter_id") or entry.get("emitter"),
                        lineage=entry.get("lineage_id") or entry.get("lineage"))
        if source.size > MAX_FILE_BYTES:
            source.status, source.detail = "unsupported", "larger than the per-file limit"
            self._add(source)
            return
        if path.suffix.lower() not in _TEXT:
            source.status, source.detail = "unsupported", f"no reader for {path.suffix} files"
            source.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            self._add(source)
            return
        try:
            result = self._gateway.call("read_text", relative, purpose="TRIAGE")
        except GatewayError:
            source.status, source.detail = "unreadable", "not readable as UTF-8 text"
            source.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            self._add(source)
            return
        source.sha256 = result.provenance.raw_sha256
        self._index.learn(relative, result.content or "", source.kinds)
        if not (result.content or "").strip():
            source.status, source.detail = "empty", "the file has no content"
        elif path.suffix.lower() == ".json" and self._split(source, result.content or ""):
            return
        elif path.name.lower() in ("manifest.json", "manifest.yaml", "bundle.json") and not re.search(
                r'"(?:signal|alert|logs|metrics|changes)s?"\s*:', result.content or ""):
            source.status, source.detail = "read", "bundle manifest: used for source names only"
        self._add(source)

    def _split(self, source: Source, content: str) -> bool:
        """Expose the sections of an all-in-one JSON file as separate sources."""

        try:
            payload = json.loads(content)
        except (ValueError, RecursionError):
            return False
        if isinstance(payload, dict) and len(payload) == 1 and isinstance(next(iter(payload.values())), dict):
            payload = next(iter(payload.values()))
        if not isinstance(payload, dict):
            return False
        groups = [payload] + [payload[key] for key in ("evidence", "sources", "data", "telemetry", "observability")
                              if isinstance(payload.get(key), dict)
                              and any(isinstance(v, (list, dict)) for v in payload[key].values())]
        sections = {key: value for group in groups for key, value in group.items()
                    if isinstance(value, (list, dict)) and (value or value == []) and kind_hints(key)}
        kinds = {kind_hints(key)[0] for key in sections}
        if len(kinds) < 2 or "resultType" in payload:
            return False
        rest = {key: value for key, value in payload.items()
                if key not in sections and key not in ("evidence", "sources", "data", "telemetry", "observability")}
        component = next((str(payload[key]) for key in ("component", "service", "pipeline")
                          if isinstance(payload.get(key), str)), "")
        if not component and isinstance(payload.get("context"), dict):
            component = str(payload["context"].get("component") or payload["context"].get("service") or "")
        if rest:
            sections = {"incident": rest, **sections}
        for key, value in sections.items():
            identifier = f"{source.id}/{key}"
            hints = kind_hints(key)
            self._add(Source(id=identifier, locator=source.locator, sha256=source.sha256,
                             size=len(json.dumps(value, default=str)), kinds=hints,
                             emitter=source.emitter, lineage=source.lineage))
            self._sections[identifier] = (key, value, component)
            self._index.learn(identifier, self._section_text(identifier), hints)
        return True

    # -- index -----------------------------------------------------------------
    def _section_text(self, identifier: str) -> str:
        key, value, component = self._sections[identifier]
        return json.dumps({key: value, "component": component}, default=str)

    def _look_up_names(self) -> None:
        """Second pass, once every declared name is known. It parses nothing and keeps no text."""

        for source in self._sources.values():
            if source.status != "unread":
                continue
            if source.id in self._sections:
                self._index.find(source.id, self._section_text(source.id))
                continue
            try:
                result = self._gateway.call("read_text", source.locator, purpose="TRIAGE")
            except GatewayError:
                continue
            if result.provenance.raw_sha256 == source.sha256:
                self._index.find(source.id, result.content or "")

    def closeness(self, source_id: str, components: Collection[str]) -> int:
        return self._index.closeness(source_id, components)

    def alike(self, components: Collection[str]) -> set[str]:
        return self._index.alike(components)

    def holds(self, source_id: str, words: Collection[str]) -> bool:
        """Does the source contain one of these names? This may order the reads. Nothing of the text is kept or returned."""

        source = self._sources[source_id]
        if source.status != "unread" or not words:
            return False
        if source_id in self._sections:
            text = self._section_text(source_id)
        else:
            try:
                result = self._gateway.call("read_text", source.locator, purpose="TRIAGE")
            except GatewayError:
                return False
            text = (result.content or "") if result.provenance.raw_sha256 == source.sha256 else ""
        text = text[:MAX_SCANNED].lower()
        return any(re.search(rf"(?<![\w\-]){re.escape(word)}(?![\w\-])", text) for word in words)

    def kinds_inside(self, source_id: str) -> tuple[str, ...]:
        return self._index.kinds_inside(source_id)

    # -- EvidenceStore ---------------------------------------------------------
    def sources(self) -> list[Source]:
        return list(self._sources.values())

    def read(self, source_id: str) -> list[Observation]:
        source = self._sources[source_id]
        if source.status not in ("unread", "read") or source.detail.startswith("bundle manifest"):
            return []
        section = self._sections.get(source_id)
        try:
            result = self._gateway.call("read_text", source.locator, purpose="DISCOVER")
            if result.provenance.raw_sha256 != source.sha256:
                source.status, source.detail = "unreadable", "the file changed after intake"
                return []
            source.retrieved_at = result.provenance.retrieved_at
            if section:
                key, value, component = section
                parser = parse_source(source_id, f"{key}.json", json.dumps(value), emitter=source.emitter,
                                      hint=source.kinds[0] if source.kinds else "signal",
                                      component=component or None)
            else:
                parser = parse_source(source_id, source.locator, result.content or "", emitter=source.emitter,
                                      hint=source.kinds[0] if source.kinds else None)
        except (GatewayError, ValueError, RecursionError) as exc:
            source.status = "unreadable"
            source.detail = str(exc) if str(exc).startswith("not valid") else type(exc).__name__
            return []
        source.status = "read" if parser.items else "empty"
        source.records = len(parser.items)
        source.masked = dict(parser.report.masked)
        source.injections = parser.report.injections
        source.detail = "; ".join([*parser.warnings, *([f"{parser.repeated} repeated record(s) counted once"] if parser.repeated else []),
                                   *([f"{parser.unzoned} time(s) name no time zone and were read as UTC"] if parser.unzoned else [])])
        self._report.merge(parser.report)
        return parser.items

    def sanitize_report(self) -> SanitizeReport:
        return self._report


class _Opened:
    """Context manager that removes unpacked ZIP copies when the case is done."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).expanduser()
        self._temporary: Path | None = None

    def __enter__(self) -> BundleEvidence:
        path = self._path
        if any(map(_SEALED.match, path.absolute().parts)) or any(map(_SEALED.match, path.resolve().parts)):
            raise IntakeError("sealed evaluation data may not be opened")
        if not path.exists():
            raise IntakeError(f"no such file or folder: {path}")
        if path.is_dir():
            return BundleEvidence(path, path.resolve().name)
        if path.stat().st_size > MAX_TOTAL_BYTES:
            raise IntakeError("the file is too large")
        if zipfile.is_zipfile(path):
            self._temporary = Path(tempfile.mkdtemp(prefix="corroborix-"))
            try:
                sealed = _extract(path, self._temporary)
                root = self._temporary
                children = list(root.iterdir())
                if len(children) == 1 and children[0].is_dir():
                    root = children[0]
                return BundleEvidence(root, path.stem, sealed=sealed)
            except BaseException:
                self.__exit__()
                raise
        if path.suffix.lower() == ".zip":
            raise IntakeError("the file is not a readable ZIP archive")
        if path.suffix.lower() not in (".json", ".jsonl", ".ndjson", ".yaml", ".yml", ".log", ".txt"):
            raise IntakeError(f"unsupported incident file type: {path.suffix or 'none'}")
        return BundleEvidence(path.resolve().parent, path.stem, only=path.name)

    def __exit__(self, *_: object) -> None:
        if self._temporary:
            shutil.rmtree(self._temporary, ignore_errors=True)
            self._temporary = None


def open_bundle(path: str | Path) -> _Opened:
    """Open an incident for reading. The original is never modified."""

    return _Opened(path)
