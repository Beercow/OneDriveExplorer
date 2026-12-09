"""Parsers read OneDrive client databases through ode.evidence.

The databases are small synthetic stand-ins with only the tables and columns
each parser queries.  They test that the evidence folder is left unchanged,
that rows held only in the WAL are read, and that failures are recorded.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from conftest import APP_DIR, build_database, build_wal_database, snapshot
from ode.evidence import get_ledger
from ode.parsers.Nucleus import fileusagesync, thumbnails
from ode.parsers.sqlite_db import SQLiteParser

SAFE_DELETE = [
    "CREATE TABLE items_moved_to_recycle_bin (parentResourceId TEXT, resourceId TEXT, "
    "itemName TEXT, volumeId INTEGER, fileId INTEGER, notificationTime INTEGER)",
    "CREATE TABLE filter_delete_info (path TEXT, volumeId INTEGER, fileId INTEGER, "
    "notificationTime INTEGER, process TEXT)",
    "INSERT INTO items_moved_to_recycle_bin VALUES ('AAAA0000!1', 'AAAA0000!2', "
    "'Draft notes.txt', 305419896, 42, 1700000000)",
    "INSERT INTO filter_delete_info VALUES ('C:\\Users\\Example\\OneDrive\\Old report.pdf', "
    "305419896, 43, 1700000100, 'explorer.exe')",
]


def _statuses():
    return [(Path(r.path).name, r.role, r.status) for r in get_ledger().records()]


def test_safe_delete_rows_in_wal_are_read_and_evidence_unchanged(tmp_path):
    evidence_dir = tmp_path / "evidence" / "Business1"
    db = build_wal_database(evidence_dir / "SafeDelete.db", SAFE_DELETE, work=tmp_path / "build")
    before = snapshot(evidence_dir)

    result = SQLiteParser().parse_sql(sddb=str(db))

    assert sorted(result.rbin_df["Name"]) == ["Draft notes.txt", "Old report.pdf"]
    assert snapshot(evidence_dir) == before
    assert _statuses() == [
        ("SafeDelete.db", "database", "verified"),
        ("SafeDelete.db-wal", "wal", "verified"),
        ("SafeDelete.db-shm", "shm", "verified"),
    ]


def test_safe_delete_missing_table_is_a_recorded_failure(tmp_path):
    db = build_database(tmp_path / "evidence" / "Business1" / "SafeDelete.db", SAFE_DELETE[:1])

    result = SQLiteParser().parse_sql(sddb=str(db))

    assert result.rbin_df.empty
    [failure] = get_ledger().failures()
    assert failure.status == "parse_error"
    assert "filter_delete_info" in failure.detail


def test_sync_engine_unreadable_schema_is_a_failure_not_missing(tmp_path):
    # Previously any OperationalError was logged as "does not exist".
    db = build_database(tmp_path / "evidence" / "Personal" / "SyncEngineDatabase.db",
                        ["CREATE TABLE unrelated (x)"])

    result = SQLiteParser().parse_sql(sedb=str(db))

    assert result.df.empty
    [failure] = get_ledger().failures()
    assert failure.status == "parse_error"
    assert "__oddbm_schema" in failure.detail


def test_profile_without_databases_records_missing_only(tmp_path):
    settings = tmp_path / "evidence" / "settings" / "Personal"
    settings.mkdir(parents=True)

    SQLiteParser().parse_sql(sql_dir=str(settings))

    assert {status for _name, _role, status in _statuses()} == {"missing"}
    assert get_ledger().failures() == []


def test_file_usage_undecodable_rows_are_reported(tmp_path):
    folder = tmp_path / "evidence" / "ListSync" / "Business1" / "settings"
    good = json.dumps({"file": {"Name": "Team roster.xlsx"}})
    build_database(folder / "Microsoft.FileUsageSync.db", [
        "CREATE TABLE recent_files_formatted_spo (FormattedValue TEXT)",
        f"INSERT INTO recent_files_formatted_spo VALUES ('{good}')",
        "INSERT INTO recent_files_formatted_spo VALUES ('{not json')",
    ])
    before = snapshot(folder)

    exporter = fileusagesync.SQLiteTableExporter(str(folder))
    exporter.get_recent_files_formatted_spo()

    assert list(exporter.df_data["file.Name"]) == ["Team roster.xlsx"]
    assert snapshot(folder) == before
    [failure] = get_ledger().failures()
    assert failure.status == "parse_error"
    assert "1 of 2 rows" in failure.detail


def test_thumbnails_hash_comes_from_the_database_file(tmp_path):
    folder = tmp_path / "evidence" / "ListSync" / "Business1" / "settings"
    build_database(folder / "Microsoft.ListSync.Thumbnails.db", [
        "CREATE TABLE drive_identities (id INTEGER PRIMARY KEY, driveId TEXT)",
        "CREATE TABLE mime_types (id INTEGER PRIMARY KEY, mimeType TEXT)",
        "CREATE TABLE thumbnail_metadata (id INTEGER PRIMARY KEY, driveIdentityRef INTEGER, "
        "mimeTypeRef INTEGER, accountCid TEXT, driveItemId TEXT, listItemUniqueId TEXT, "
        "fileSystemId TEXT, cTag TEXT, localId TEXT, boxSize INTEGER, isLargestSize INTEGER, "
        "isFullFidelity INTEGER, imageModTime INTEGER, insertTime INTEGER, RemovedTime INTEGER, "
        "isLocal INTEGER)",
        "CREATE TABLE thumbnails (thumbnailMetadataRef INTEGER, thumbnail BLOB)",
        "INSERT INTO drive_identities VALUES (1, 'b!synthetic')",
        "INSERT INTO mime_types VALUES (1, 'image/png')",
        "INSERT INTO thumbnail_metadata VALUES (1, 1, 1, 'cid', 'item', 'unique', 'fs', 'ctag', "
        "'local', 96, 1, 0, 0, 0, NULL, 1)",
        "INSERT INTO thumbnails VALUES (1, x'89504E47')",
    ])

    exporter = thumbnails.SQLiteTableExporter(str(folder))
    result = exporter.get_thumbnails()

    assert len(result.df) == 1
    # Previously this hashed the folder, failed, and silently stored ''.
    [record] = get_ledger().records()
    assert exporter.hash == record.sha256 and len(record.sha256) == 64
    assert exporter.filename == "Microsoft.ListSync.Thumbnails.db"


# ---- Command line ------------------------------------------------------------

def _run_cli(*args, cwd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(APP_DIR / "OneDriveExplorer.py"), *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=300,
    )


def test_cli_writes_manifest_and_exits_zero(tmp_path):
    db = build_database(tmp_path / "evidence" / "Business1" / "SafeDelete.db", SAFE_DELETE)
    out = tmp_path / "out"

    proc = _run_cli("--SAFE_DEL", str(db), "--csv", "--output-dir", str(out), cwd=tmp_path)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    manifest = json.loads((out / "OneDriveExplorer_evidence_manifest.json").read_text(encoding="utf-8"))
    assert manifest["failure_count"] == 0
    assert manifest["records"][0]["path"] == str(db)


def test_cli_exits_non_zero_on_evidence_failure(tmp_path):
    db = tmp_path / "evidence" / "Business1" / "SafeDelete.db"
    db.parent.mkdir(parents=True)
    db.write_bytes(b"not a database" * 64)
    out = tmp_path / "out"

    proc = _run_cli("--SAFE_DEL", str(db), "--csv", "--output-dir", str(out), cwd=tmp_path)

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "evidence problem" in proc.stdout
    manifest = json.loads((out / "OneDriveExplorer_evidence_manifest.json").read_text(encoding="utf-8"))
    assert manifest["failure_count"] >= 1


def test_cli_rejects_missing_named_input(tmp_path):
    proc = _run_cli("--SAFE_DEL", str(tmp_path / "absent.db"), "--output-dir", str(tmp_path),
                    cwd=tmp_path)

    assert proc.returncode == 2
    assert "file not found" in proc.stderr


# ---- Review fixes ------------------------------------------------------------

def _file_usage_db(path, values):
    statements = ["CREATE TABLE recent_files_formatted_spo (FormattedValue TEXT)"]
    for value in values:
        statements.append("INSERT INTO recent_files_formatted_spo VALUES (NULL)" if value is None
                          else f"INSERT INTO recent_files_formatted_spo VALUES ('{value}')")
    return build_database(path, statements)


def test_file_usage_null_rows_are_not_failures(tmp_path):
    folder = tmp_path / "evidence" / "settings"
    _file_usage_db(folder / "Microsoft.FileUsageSync.db",
                   [json.dumps({"file": {"Name": "Budget.xlsx"}}), None, "null"])

    exporter = fileusagesync.SQLiteTableExporter(str(folder))
    exporter.get_recent_files_formatted_spo()

    assert list(exporter.df_data["file.Name"]) == ["Budget.xlsx"]
    assert get_ledger().failures() == []


def test_renamed_file_usage_database_is_read_as_given(tmp_path):
    from ode.services.parsing import OneDriveParsingService

    db = _file_usage_db(tmp_path / "export" / "FUS_copy.db",
                        [json.dumps({"file": {"Name": "Roadmap.pptx"}})])

    aux = OneDriveParsingService().parse_file_usage(str(db))

    assert list(aux.file_usage["file.Name"]) == ["Roadmap.pptx"]
    [record] = get_ledger().records()
    assert record.path == str(db) and record.status == "verified"


def test_sync_engine_without_schema_version_is_recorded_not_raised(tmp_path):
    db = build_database(tmp_path / "evidence" / "Personal" / "SyncEngineDatabase.db",
                        ["CREATE TABLE __oddbm_schema (name TEXT, value INTEGER)"])

    result = SQLiteParser().parse_sql(sedb=str(db))

    assert result.df.empty
    [failure] = get_ledger().failures()
    assert failure.status == "parse_error"
    assert "schema version unknown" in failure.detail


def test_cli_accepts_folder_for_file_usage(tmp_path):
    folder = tmp_path / "evidence" / "settings"
    _file_usage_db(folder / "Microsoft.FileUsageSync.db",
                   [json.dumps({"file": {"Name": "Agenda.docx"}})])

    proc = _run_cli("--FILE_USAGE_SYNC", str(folder), "--csv", "--output-dir",
                    str(tmp_path / "out"), cwd=tmp_path)

    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_cli_work_dir_inside_evidence_is_refused_and_reported(tmp_path):
    evidence_dir = tmp_path / "evidence" / "Business1"
    db = build_database(evidence_dir / "SafeDelete.db", SAFE_DELETE)
    work = evidence_dir / "work"
    work.mkdir()  # synthetic setup: an examiner's mistaken choice of folder
    before = snapshot(evidence_dir)
    out = tmp_path / "out"

    proc = _run_cli("--SAFE_DEL", str(db), "--work-dir", str(work),
                    "--csv", "--output-dir", str(out), cwd=tmp_path)

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert snapshot(evidence_dir) == before
    assert list(work.iterdir()) == []
    manifest = json.loads((out / "OneDriveExplorer_evidence_manifest.json").read_text(encoding="utf-8"))
    assert any("--work-dir" in r["detail"] for r in manifest["records"])


def test_cli_rejects_missing_work_dir(tmp_path):
    db = build_database(tmp_path / "evidence" / "Business1" / "SafeDelete.db", SAFE_DELETE)

    proc = _run_cli("--SAFE_DEL", str(db), "--work-dir", str(tmp_path / "absent"),
                    "--output-dir", str(tmp_path / "out"), cwd=tmp_path)

    assert proc.returncode == 2
    assert "folder not found" in proc.stderr
    assert not (tmp_path / "absent").exists()
