"""Tests for evidence-safe SQLite access (ode.evidence)."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sqlite3
import struct

import pytest

from conftest import build_database, build_hot_journal_database, build_wal_database, snapshot
from ode import evidence
from ode.evidence import (
    EvidenceError,
    EvidenceIntegrityError,
    EvidenceLedger,
    EvidenceMissingError,
    open_sqlite_evidence,
    set_work_root,
    sha256_file,
    wal_info,
)

ROWS = [
    "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)",
    "INSERT INTO items (name) VALUES ('Quarterly plan.docx')",
    "INSERT INTO items (name) VALUES ('Holiday budget.xlsx')",
]


@pytest.fixture
def ledger():
    return EvidenceLedger()


@pytest.mark.parametrize("keep_shm", [True, False], ids=["with-shm", "without-shm"])
def test_wal_database_is_read_without_touching_evidence(tmp_path, ledger, keep_shm):
    evidence_dir = tmp_path / "evidence"
    db = build_wal_database(evidence_dir / "Synthetic.db", ROWS, keep_shm=keep_shm,
                            work=tmp_path / "build")
    before = snapshot(evidence_dir)
    work_root = tmp_path / "work"
    work_root.mkdir()

    with open_sqlite_evidence(db, ledger=ledger, temp_root=work_root) as handle:
        names = [row[0] for row in handle.connection.execute("SELECT name FROM items ORDER BY id")]
        assert handle.wal_present
        assert handle.sha256 == hashlib.sha256(db.read_bytes()).hexdigest()

    # Rows that exist only in the WAL are visible ...
    assert names == ["Quarterly plan.docx", "Holiday budget.xlsx"]
    # ... and the evidence folder is byte-for-byte and timestamp unchanged,
    # with no -shm or other file created in it.
    assert snapshot(evidence_dir) == before
    # The working copy is removed afterwards.
    assert list(work_root.iterdir()) == []

    records = {record.role: record for record in ledger.records()}
    expected_roles = {"database", "wal", "shm"} if keep_shm else {"database", "wal"}
    assert set(records) == expected_roles
    assert all(record.status == "verified" for record in records.values())
    assert records["wal"].wal_header_valid is True
    assert records["wal"].wal_frames > 0
    for record in records.values():
        assert record.sha256 == hashlib.sha256(open(record.path, "rb").read()).hexdigest()
    assert ledger.failures() == []


def test_path_with_spaces_and_uri_characters(tmp_path, ledger):
    evidence_dir = tmp_path / "Case 7 #1 100% copy"
    db = build_database(evidence_dir / "Synthetic.db", ROWS)
    before = snapshot(evidence_dir)

    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path) as handle:
        count = handle.connection.execute("SELECT count(*) FROM items").fetchone()[0]

    assert count == 2
    assert snapshot(evidence_dir) == before


def test_connection_is_read_only(tmp_path, ledger):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path) as handle:
        with pytest.raises(sqlite3.OperationalError):
            handle.connection.execute("DELETE FROM items")


def test_missing_database_is_recorded_but_not_a_failure(tmp_path, ledger):
    with pytest.raises(EvidenceMissingError):
        open_sqlite_evidence(tmp_path / "absent.db", ledger=ledger, temp_root=tmp_path)

    [record] = ledger.records()
    assert record.status == "missing"
    assert ledger.failures() == []


def test_not_a_database_is_an_open_failure(tmp_path, ledger):
    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    bogus = evidence_dir / "Synthetic.db"
    bogus.write_bytes(b"this is not a sqlite database" * 100)
    work_root = tmp_path / "work"
    work_root.mkdir()

    with pytest.raises(sqlite3.DatabaseError):
        open_sqlite_evidence(bogus, ledger=ledger, temp_root=work_root)

    statuses = [record.status for record in ledger.records()]
    assert "open_error" in statuses
    assert ledger.failures()
    assert list(work_root.iterdir()) == []


def test_source_changing_during_copy_is_reported(tmp_path, ledger, monkeypatch):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    real_copy = shutil.copyfile

    def copy_then_change_source(src, dst):
        result = real_copy(src, dst)
        with open(src, "ab") as handle:  # synthetic file: simulate a live writer
            handle.write(b"\0" * 16)
        return result

    monkeypatch.setattr(evidence.shutil, "copyfile", copy_then_change_source)

    with pytest.raises(EvidenceIntegrityError):
        open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path)

    [record] = ledger.failures()
    assert record.status == "source_changed"


def test_bad_working_copy_is_reported(tmp_path, ledger, monkeypatch):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)

    def corrupt_copy(src, dst):
        with open(dst, "wb") as handle:
            handle.write(b"corrupted")
        return dst

    monkeypatch.setattr(evidence.shutil, "copyfile", corrupt_copy)

    with pytest.raises(EvidenceIntegrityError):
        open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path)

    [record] = ledger.failures()
    assert record.status == "copy_mismatch"


def test_refuses_working_copy_inside_evidence_folder(tmp_path, ledger):
    evidence_dir = tmp_path / "evidence"
    db = build_database(evidence_dir / "Synthetic.db", ROWS)
    before = snapshot(evidence_dir)
    entries_before = sorted(p.name for p in evidence_dir.iterdir())

    with pytest.raises(EvidenceError):
        open_sqlite_evidence(db, ledger=ledger, temp_root=evidence_dir)

    # Nothing is created in the evidence folder, not even briefly.
    assert snapshot(evidence_dir) == before
    assert sorted(p.name for p in evidence_dir.iterdir()) == entries_before
    [failure] = ledger.failures()
    assert failure.status == "open_error" and "--work-dir" in failure.detail


def test_work_root_setting_is_used(tmp_path, ledger):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    work_root = tmp_path / "chosen-work-dir"
    work_root.mkdir()
    set_work_root(work_root)
    try:
        with open_sqlite_evidence(db, ledger=ledger) as handle:
            assert handle.workdir.parent == work_root
    finally:
        set_work_root(None)


def test_relative_path_is_recorded_as_absolute(tmp_path, ledger, monkeypatch):
    build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    monkeypatch.chdir(tmp_path)

    with open_sqlite_evidence("evidence/Synthetic.db", ledger=ledger, temp_root=tmp_path):
        pass

    [record] = ledger.records()
    assert record.path == str(tmp_path / "evidence" / "Synthetic.db")


def test_hot_rollback_journal_is_recovered_on_the_copy(tmp_path, ledger):
    evidence_dir = tmp_path / "evidence"
    db = build_hot_journal_database(evidence_dir / "Synthetic.db", work=tmp_path / "build")
    before = snapshot(evidence_dir)

    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path) as handle:
        total, uncommitted = handle.connection.execute(
            "SELECT count(*), sum(name LIKE 'UNCOMMITTED%') FROM items").fetchone()
        # The connection stays read-only for the parsers.
        with pytest.raises(sqlite3.OperationalError):
            handle.connection.execute("DELETE FROM items")

    # Only the committed state is visible, and the evidence is unchanged.
    assert (total, uncommitted) == (50, 0)
    assert snapshot(evidence_dir) == before
    roles = {record.role: record for record in ledger.records()}
    assert set(roles) == {"database", "journal"}
    assert "Rollback journal present" in roles["database"].detail
    assert ledger.failures() == []


def test_sha256_file_matches_hashlib(tmp_path):
    data = bytes(range(256)) * 9000
    path = tmp_path / "blob.bin"
    path.write_bytes(data)
    assert sha256_file(path) == (hashlib.sha256(data).hexdigest(), len(data))


def test_sha256_file_raises_instead_of_returning_empty(tmp_path):
    with pytest.raises(OSError):
        sha256_file(tmp_path / "absent.bin")


def _wal_header(page_size_field):
    return struct.pack(">IIII", 0x377F0682, 3007000, page_size_field, 0) + b"\0" * 16


def test_wal_info_counts_frames(tmp_path):
    path = tmp_path / "x.db-wal"
    path.write_bytes(_wal_header(4096) + b"\0" * (3 * (4096 + 24)))
    assert wal_info(path) == {"wal_header_valid": True, "wal_page_size": 4096, "wal_frames": 3}


def test_wal_info_page_size_one_means_65536(tmp_path):
    path = tmp_path / "x.db-wal"
    path.write_bytes(_wal_header(1) + b"\0" * (65536 + 24))
    assert wal_info(path)["wal_page_size"] == 65536
    assert wal_info(path)["wal_frames"] == 1


def test_wal_info_empty_wal_is_not_invalid(tmp_path):
    # A 0-byte WAL is what SQLite leaves after a checkpoint; it has no header.
    path = tmp_path / "x.db-wal"
    path.write_bytes(b"")
    assert wal_info(path) == {"wal_header_valid": None, "wal_page_size": None, "wal_frames": 0}


def test_wal_info_truncated_header_is_invalid(tmp_path):
    path = tmp_path / "x.db-wal"
    path.write_bytes(_wal_header(4096)[:10])
    assert wal_info(path)["wal_header_valid"] is False


def test_wal_info_rejects_bad_header(tmp_path):
    path = tmp_path / "x.db-wal"
    path.write_bytes(b"\xff" * 64)
    assert wal_info(path)["wal_header_valid"] is False


def test_manifest_lists_records_and_failures(tmp_path, ledger):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path):
        pass
    ledger.record_failure(db, "parse_error", "synthetic failure")

    json_path, csv_path = ledger.write_manifest(tmp_path / "out", tool_version="test")

    document = json.loads(json_path.read_text(encoding="utf-8"))
    assert document["tool_version"] == "test"
    assert document["hash_algorithm"] == "SHA-256"
    assert document["failure_count"] == 1
    assert [r["status"] for r in document["records"]] == ["verified", "parse_error"]
    assert document["records"][0]["sha256"] == hashlib.sha256(db.read_bytes()).hexdigest()

    with open(csv_path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["status"] for row in rows] == ["verified", "parse_error"]


def test_record_failure_rejects_unknown_status(ledger):
    with pytest.raises(ValueError):
        ledger.record_failure("x", "fine", "not a failure status")


def test_journal_appearing_during_copy_is_reported(tmp_path, ledger, monkeypatch):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    real_copy = shutil.copyfile

    def copy_then_writer_starts(src, dst):
        result = real_copy(src, dst)
        # Synthetic file: a writer begins a transaction after the check for
        # companion files but without changing the database bytes yet.
        (tmp_path / "evidence" / "Synthetic.db-journal").write_bytes(b"\0" * 512)
        return result

    monkeypatch.setattr(evidence.shutil, "copyfile", copy_then_writer_starts)

    with pytest.raises(EvidenceIntegrityError):
        open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path)

    [record] = ledger.failures()
    assert record.status == "source_changed" and record.role == "database"
    assert "appeared: Synthetic.db-journal" in record.detail


def test_working_folder_that_cannot_be_created_is_recorded(tmp_path, ledger):
    db = build_database(tmp_path / "evidence" / "Synthetic.db", ROWS)
    missing_root = tmp_path / "no-such-folder"

    with pytest.raises(EvidenceError):
        open_sqlite_evidence(db, ledger=ledger, temp_root=missing_root)

    [record] = ledger.failures()
    assert record.status == "open_error"
    assert "Could not create a working copy folder" in record.detail
