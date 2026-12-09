# OneDriveExplorer
# Copyright (C) 2025
#
# This file is part of OneDriveExplorer
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#

"""Evidence-safe access to OneDrive client SQLite databases.

Opening a SQLite database in place, even with ``mode=ro``, can create or
modify the ``-shm`` file next to a WAL-mode database, which changes the
evidence folder.  :func:`open_sqlite_evidence` never opens the original:

1. The database and any ``-wal``, ``-shm`` and ``-journal`` sidecar files are
   hashed (SHA-256) from their bytes on disk.
2. Each file is copied into a private working folder in the system temp
   directory, and the copy is hashed and compared with the original.
3. The originals are hashed again after copying, so a file that changed while
   it was being copied (for example on a live system) is reported.
4. Only the verified copy is opened, read-only.  The working folder is
   removed when the database is closed.

Every file touched, and every failure, is recorded in an
:class:`EvidenceLedger`, which can be written next to the exports as a
manifest so each result can be traced to the file, hash and verification it
came from.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import platform
import shutil
import sqlite3
import struct
import tempfile
import threading
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


log = logging.getLogger(__name__)

SIDECAR_SUFFIXES = (("-wal", "wal"), ("-shm", "shm"), ("-journal", "journal"))
WAL_MAGIC = (0x377F0682, 0x377F0683)
WAL_HEADER_SIZE = 32
WAL_FRAME_HEADER_SIZE = 24
CHUNK_SIZE = 1024 * 1024

# Statuses that mean a result may be incomplete or unreliable.  They are
# reported in the manifest and make the command-line run exit non-zero.
FAILURE_STATUSES = frozenset({
    "read_error",
    "copy_mismatch",
    "source_changed",
    "open_error",
    "parse_error",
})

MANIFEST_BASENAME = "OneDriveExplorer_evidence_manifest"


class EvidenceError(Exception):
    """An evidence file could not be read or verified."""


class EvidenceMissingError(EvidenceError, FileNotFoundError):
    """An evidence file does not exist."""


class EvidenceIntegrityError(EvidenceError):
    """A working copy does not match its source, or the source changed."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: os.PathLike | str) -> tuple[str, int]:
    """Return ``(sha256 hex digest, size in bytes)`` read from disk.

    Raises :class:`OSError` if the file cannot be read; never returns an empty
    hash on failure.
    """
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK_SIZE)
            if not block:
                break
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def wal_info(path: os.PathLike | str) -> dict:
    """Describe a SQLite WAL file from its header and size.

    ``frames`` is the number of complete frames the file can hold.  It counts
    every frame in the file, including frames from earlier transactions that
    SQLite no longer uses, so it is an upper bound on what the database view
    reflects, not the number of rows recovered.

    An empty WAL file is normal (SQLite truncates the WAL after a checkpoint)
    and has no header to check, so ``wal_header_valid`` is ``None`` for it.
    """
    size = os.path.getsize(path)
    if size == 0:
        return {"wal_header_valid": None, "wal_page_size": None, "wal_frames": 0}
    info = {"wal_header_valid": False, "wal_page_size": None, "wal_frames": 0}
    if size < WAL_HEADER_SIZE:
        return info

    with open(path, "rb") as handle:
        header = handle.read(WAL_HEADER_SIZE)

    magic, _version, page_size = struct.unpack(">III", header[:12])
    if magic not in WAL_MAGIC:
        return info
    if page_size == 1:
        # SQLite stores a 65536-byte page size as 1.
        page_size = 65536
    if page_size < 512 or page_size > 65536 or page_size & (page_size - 1):
        return info

    info["wal_header_valid"] = True
    info["wal_page_size"] = page_size
    info["wal_frames"] = (size - WAL_HEADER_SIZE) // (page_size + WAL_FRAME_HEADER_SIZE)
    return info


@dataclass
class EvidenceRecord:
    """One input file and what happened to it."""

    path: str
    role: str
    status: str
    size: int | None = None
    sha256: str | None = None
    modified_utc: str | None = None
    hashed_utc: str | None = None
    wal_header_valid: bool | None = None
    wal_page_size: int | None = None
    wal_frames: int | None = None
    detail: str = ""

    @property
    def failed(self) -> bool:
        return self.status in FAILURE_STATUSES


class EvidenceLedger:
    """Thread-safe record of every evidence file read and every failure."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[EvidenceRecord] = []

    def add(self, record: EvidenceRecord) -> EvidenceRecord:
        with self._lock:
            self._records.append(record)
        return record

    def record_failure(self, path: os.PathLike | str, status: str, detail: str,
                       role: str = "database") -> EvidenceRecord:
        if status not in FAILURE_STATUSES:
            raise ValueError(f"Unknown failure status: {status}")
        return self.add(EvidenceRecord(
            path=str(path), role=role, status=status, detail=detail,
            hashed_utc=_utc_now(),
        ))

    def records(self) -> list[EvidenceRecord]:
        with self._lock:
            return list(self._records)

    def failures(self) -> list[EvidenceRecord]:
        return [record for record in self.records() if record.failed]

    def reset(self) -> None:
        with self._lock:
            self._records.clear()

    def write_manifest(self, output_dir: os.PathLike | str, *,
                       tool_version: str = "") -> tuple[Path, Path]:
        """Write the ledger as JSON and CSV into ``output_dir``.

        Returns the paths written.  Existing manifests are replaced, so the
        manifest always reflects everything this process has read.
        """
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        records = self.records()

        json_path = output / f"{MANIFEST_BASENAME}.json"
        csv_path = output / f"{MANIFEST_BASENAME}.csv"

        document = {
            "tool": "OneDriveExplorer",
            "tool_version": tool_version,
            "generated_utc": _utc_now(),
            "python_version": platform.python_version(),
            "sqlite_version": sqlite3.sqlite_version,
            "scope": "Every evidence file this OneDriveExplorer process opened, "
                     "in the order it was opened.",
            "coverage": "SQLite databases (SyncEngineDatabase, SafeDelete, ListSync, "
                        "FilesOnDemand, FileUsageSync, ListSync.Thumbnails) and their "
                        "-wal/-shm/-journal files. DAT settings, ODL logs, keystores, "
                        "NTUSER.DAT and $Recycle.Bin inputs are not yet listed here.",
            "hash_algorithm": "SHA-256",
            "failure_count": sum(1 for record in records if record.failed),
            "records": [asdict(record) for record in records],
        }
        with open(json_path, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2)

        names = [field.name for field in fields(EvidenceRecord)]
        with open(csv_path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=names)
            writer.writeheader()
            for record in records:
                writer.writerow(asdict(record))

        return json_path, csv_path


_default_ledger = EvidenceLedger()
_work_root: Path | None = None


def set_work_root(path: os.PathLike | str | None) -> None:
    """Choose where working copies are made (default: the system temp folder)."""
    global _work_root
    _work_root = Path(path) if path else None


def get_work_root() -> Path:
    return _work_root if _work_root is not None else Path(tempfile.gettempdir())


def get_ledger() -> EvidenceLedger:
    """Return the process-wide ledger used by the parsers."""
    return _default_ledger


def _modified_utc(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


class SQLiteEvidence:
    """A verified working copy of an evidence database, opened read-only."""

    def __init__(self, source: Path, workdir: Path, connection: sqlite3.Connection,
                 records: list[EvidenceRecord]):
        self.source = source
        self.workdir = workdir
        self.connection = connection
        self.records = records
        self._closed = False

    @property
    def sha256(self) -> str | None:
        """SHA-256 of the main database file."""
        for record in self.records:
            if record.role == "database":
                return record.sha256
        return None

    @property
    def wal_present(self) -> bool:
        return any(record.role == "wal" for record in self.records)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.connection.close()
        finally:
            _remove_workdir(self.workdir)

    def __enter__(self) -> "SQLiteEvidence":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def _remove_workdir(workdir: Path) -> None:
    try:
        shutil.rmtree(workdir)
    except OSError as exc:
        # The working folder holds copies only, never the evidence itself.
        log.warning("Could not remove working copy folder %s: %s", workdir, exc)


def _add_all(ledger: EvidenceLedger, records: Iterable[EvidenceRecord]) -> None:
    for record in records:
        ledger.add(record)


def _source_files(source: Path) -> list[tuple[str, Path]]:
    files = [("database", source)]
    for suffix, role in SIDECAR_SUFFIXES:
        sidecar = source.with_name(source.name + suffix)
        if sidecar.is_file():
            files.append((role, sidecar))
    return files


def open_sqlite_evidence(path: os.PathLike | str, *,
                         ledger: EvidenceLedger | None = None,
                         temp_root: os.PathLike | str | None = None) -> SQLiteEvidence:
    """Hash, copy, verify and open an evidence SQLite database read-only.

    The returned object must be closed (or used as a context manager); closing
    it removes the working copy.  Raises :class:`EvidenceMissingError` if the
    database does not exist, :class:`EvidenceError` if a file cannot be read or
    verified, and :class:`sqlite3.Error` if the verified copy cannot be opened.
    Every outcome is recorded in ``ledger``.
    """
    ledger = ledger or get_ledger()
    # Record absolute paths so the manifest stays traceable whatever the
    # working directory was.  abspath, not resolve: keep the drive letter the
    # examiner used instead of expanding mapped drives or links.
    source = Path(os.path.abspath(path))

    if not source.is_file():
        ledger.add(EvidenceRecord(path=str(source), role="database", status="missing",
                                  detail="File not found", hashed_utc=_utc_now()))
        raise EvidenceMissingError(f"{source} does not exist")

    # Check before creating anything: the working folder must not be made
    # inside the folder that holds the evidence, not even briefly.
    work_root = Path(os.path.abspath(temp_root if temp_root is not None else get_work_root()))
    if _is_within(work_root.resolve(), source.parent.resolve()):
        detail = (f"Working copy folder {work_root} is inside the evidence folder {source.parent}; "
                  "choose another location with --work-dir")
        ledger.record_failure(source, "open_error", detail)
        raise EvidenceError(detail)
    try:
        workdir = Path(tempfile.mkdtemp(prefix="ode-sqlite-", dir=work_root))
    except OSError as exc:
        detail = f"Could not create a working copy folder in {work_root}: {exc}"
        ledger.record_failure(source, "open_error", detail)
        raise EvidenceError(detail) from exc

    records: list[EvidenceRecord] = []
    try:
        copies: list[tuple[EvidenceRecord, Path, Path]] = []
        sources = _source_files(source)
        for role, original in sources:
            try:
                modified = _modified_utc(original)
                before, size = sha256_file(original)
                copy = workdir / original.name
                shutil.copyfile(original, copy)
                copied, _ = sha256_file(copy)
            except OSError as exc:
                _add_all(ledger, (item[0] for item in copies))
                ledger.record_failure(original, "read_error", str(exc), role=role)
                raise EvidenceError(f"Unable to read {original}: {exc}") from exc

            record = EvidenceRecord(
                path=str(original), role=role, status="verified", size=size,
                sha256=before, modified_utc=modified, hashed_utc=_utc_now(),
            )
            if copied != before:
                record.status = "copy_mismatch"
                record.detail = f"Working copy SHA-256 {copied} does not match source"
                _add_all(ledger, [*(item[0] for item in copies), record])
                raise EvidenceIntegrityError(f"Working copy of {original} does not match the source")
            if role == "wal":
                for key, value in wal_info(copy).items():
                    setattr(record, key, value)
            copies.append((record, original, copy))

        # Hash the originals again: a file that changed during copying means
        # the database and its WAL may not belong to the same moment.
        for record, original, _copy in copies:
            try:
                after, _ = sha256_file(original)
            except OSError as exc:
                record.status = "read_error"
                record.detail = f"Could not re-read after copying: {exc}"
            else:
                if after != record.sha256:
                    record.status = "source_changed"
                    record.detail = f"Source changed while copying; SHA-256 afterwards was {after}"
            records.append(record)

        # A -wal or -journal that appeared or disappeared while copying means
        # the copied set is not one consistent state, even if every file
        # copied hashes the same before and after.
        before_names = {path.name for _role, path in sources}
        after_names = {path.name for _role, path in _source_files(source)}
        if before_names != after_names:
            appeared = sorted(after_names - before_names)
            gone = sorted(before_names - after_names)
            database = records[0]
            database.status = "source_changed"
            database.detail = ("Companion files changed while copying"
                               + (f"; appeared: {', '.join(appeared)}" if appeared else "")
                               + (f"; disappeared: {', '.join(gone)}" if gone else ""))

        _add_all(ledger, records)
        changed = [record for record in records if record.failed]
        if changed:
            raise EvidenceIntegrityError(
                "; ".join(f"{record.path}: {record.detail}" for record in changed))

        working_db = workdir / source.name
        has_journal = any(record.role == "journal" for record in records)
        connection = None
        try:
            if has_journal:
                # A hot rollback journal can only be applied by a writable
                # connection.  This writes to the working copy, never to the
                # evidence; afterwards the connection is made query-only.
                connection = sqlite3.connect(f"{working_db.as_uri()}?mode=rw", uri=True)
            else:
                connection = sqlite3.connect(f"{working_db.as_uri()}?mode=ro", uri=True)
            # Fail now, not mid-parse, if the copy is not a readable database.
            connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
            if has_journal:
                connection.execute("PRAGMA query_only = ON")
                for record in records:
                    if record.role == "database":
                        # SQLite does not report whether it rolled anything
                        # back, so say what was done, not what happened.
                        record.detail = ("Rollback journal present: the working copy was opened "
                                         "writable so SQLite could roll back an interrupted "
                                         "transaction. Results reflect the database as SQLite "
                                         "recovers it, not the raw file.")
        except sqlite3.Error as exc:
            if connection is not None:
                connection.close()
            ledger.record_failure(source, "open_error", str(exc))
            raise

        return SQLiteEvidence(source, workdir, connection, records)

    except BaseException:
        _remove_workdir(workdir)
        raise


def summarise_failures(records: Iterable[EvidenceRecord]) -> list[str]:
    """Human-readable one-line descriptions of failed records."""
    return [f"{record.status}: {record.path} ({record.detail})" for record in records if record.failed]
