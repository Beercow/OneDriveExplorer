"""Recovery of rows from superseded WAL frames (ode.wal_recovery).

Every database here is synthetic.  Each test builds a WAL-mode database,
changes it, and copies the database and -wal while the writer still holds
them open, so nothing is checkpointed - the state an acquisition captures.
"""

from __future__ import annotations

import csv
import json
import shutil
import sqlite3
import struct
from pathlib import Path

import pytest

from conftest import snapshot
from ode.evidence import EvidenceLedger, open_sqlite_evidence, set_wal_recovery
from ode.wal_recovery import (
    WITHIN_TRANSACTION,
    WalFrame,
    COMMITTED_SUPERSEDED,
    MATCH_PAGE_AND_SHAPE,
    MATCH_PAGE_SHORTER,
    OUTSIDE_CHAIN,
    UNCOMMITTED,
    classify_frames,
    read_wal,
)


@pytest.fixture(autouse=True)
def recovery_on():
    set_wal_recovery(True)
    yield
    set_wal_recovery(False)


@pytest.fixture
def ledger():
    return EvidenceLedger()


class Writer:
    """A WAL-mode writer that never checkpoints, with a capture helper."""

    def __init__(self, folder: Path, name: str = "Synthetic.db", **pragmas):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / name
        self.db = sqlite3.connect(self.path, isolation_level=None)
        for key, value in pragmas.items():
            self.db.execute(f"PRAGMA {key}={value}")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA wal_autocheckpoint=0")

    def run(self, *statements):
        for statement in statements:
            self.db.execute(statement)

    def capture(self, target_dir: Path) -> Path:
        target_dir.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal"):
            shutil.copyfile(f"{self.path}{suffix}", target_dir / f"{self.path.name}{suffix}")
        return target_dir / self.path.name

    def close(self):
        self.db.close()


def _recover(db: Path, ledger, tmp_path):
    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path):
        pass
    [result] = ledger.recoveries()
    return result


def _by_rowid(result, table="files"):
    return {row.rowid: row for row in result.rows if row.table == table}


FILES = "CREATE TABLE files (id INTEGER PRIMARY KEY, name TEXT, size INTEGER)"


def test_changed_and_deleted_rows_are_recovered(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES)
    for i in range(1, 6):
        w.run(f"INSERT INTO files (name, size) VALUES ('Report {i}.docx', {i * 100})")
    w.run("UPDATE files SET name = 'Renamed.docx' WHERE id = 2",
          "DELETE FROM files WHERE id = 4")
    db = w.capture(tmp_path / "evidence")
    w.close()
    before = snapshot(tmp_path / "evidence")

    result = _recover(db, ledger, tmp_path)
    rows = _by_rowid(result)

    assert snapshot(tmp_path / "evidence") == before
    assert set(rows) == {2, 4}
    assert rows[2].row_state == "older_version"
    assert rows[2].values == {"id": 2, "name": "Report 2.docx", "size": 200}
    assert rows[4].row_state == "not_in_current"
    assert rows[4].values == {"id": 4, "name": "Report 4.docx", "size": 400}
    for row in rows.values():
        assert row.table_match == MATCH_PAGE_AND_SHAPE
        assert row.frame_states == COMMITTED_SUPERSEDED
        assert row.truncated is False
    # Rows identical to the current database are counted, not reported.
    assert result.summary.unique_rows_identical_to_current > 0
    assert result.database_sha256 and result.wal_sha256
    assert result.wal_path.endswith("Synthetic.db-wal")


def test_uncommitted_rows_are_labelled(tmp_path, ledger):
    # A large transaction spills pages into the WAL before it commits.
    w = Writer(tmp_path / "build", cache_size=1, page_size=1024)
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('Kept.txt', 1)")
    w.run("BEGIN")
    for i in range(200):
        w.run(f"INSERT INTO files (name, size) VALUES ('Draft {i}.txt {'x' * 50}', {i})")
    db = w.capture(tmp_path / "evidence")
    w.run("ROLLBACK")
    w.close()

    result = _recover(db, ledger, tmp_path)

    drafts = [r for r in result.rows if str(r.values.get("name", "")).startswith("Draft ")]
    assert drafts, "spilled rows from the open transaction were not recovered"
    assert all(UNCOMMITTED in r.frame_states for r in drafts)
    assert all(r.row_state == "not_in_current" for r in drafts)


def test_frames_from_an_earlier_wal_generation(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES)
    for i in range(1, 40):
        w.run(f"INSERT INTO files (name, size) VALUES ('Old {i}.txt', {i})")
    w.run("DELETE FROM files WHERE id = 7")
    # RESTART: the next write starts the WAL again from the top with new
    # salts, leaving older frames behind it.
    w.run("PRAGMA wal_checkpoint(RESTART)")
    w.run("UPDATE files SET size = 999 WHERE id = 1")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    stale = [r for r in result.rows if OUTSIDE_CHAIN in r.frame_states]
    assert stale, "nothing recovered from the earlier WAL generation"
    assert result.summary.valid_frames < result.summary.frames


def test_bad_checksum_ends_the_valid_chain(tmp_path):
    w = Writer(tmp_path / "build")
    w.run(FILES)
    for i in range(1, 4):
        w.run(f"INSERT INTO files (name, size) VALUES ('File {i}', {i})")
    db = w.capture(tmp_path / "copy")
    w.close()
    wal = Path(f"{db}-wal")

    page_size, frames = read_wal(wal)
    assert all(f.checksum_ok for f in frames)  # SQLite-written checksums verify

    data = bytearray(wal.read_bytes())
    data[32 + 24 + (page_size + 24) + 100] ^= 0xFF  # damage frame 1's page
    wal.write_bytes(bytes(data))

    _, frames = read_wal(wal)
    classify_frames(frames)
    assert frames[0].checksum_ok
    assert not any(f.checksum_ok for f in frames[1:])
    assert all(f.state == OUTSIDE_CHAIN for f in frames[1:])


def test_dropped_table_definition_is_recovered(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES, "CREATE TABLE shared_links (url TEXT)", "DROP TABLE shared_links")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    schema = [r for r in result.rows if r.table == "sqlite_master"]
    assert any(r.values.get("name") == "shared_links" and r.row_state == "not_in_current"
               for r in schema)


def test_overflowing_row_is_marked_truncated(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES)
    w.run(f"INSERT INTO files (name, size) VALUES ('{'L' * 9000}', 5)")
    w.run("DELETE FROM files WHERE id = 1")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    [row] = [r for r in result.rows if r.table == "files"]
    assert row.truncated is True
    assert row.values["id"] == 1


def test_unreadable_wal_is_a_recorded_failure_and_parse_continues(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('Only.txt', 1)")
    w.run("PRAGMA wal_checkpoint(TRUNCATE)")
    db = w.capture(tmp_path / "evidence")
    w.close()
    # A WAL with an invalid header: SQLite ignores it, recovery cannot read it.
    Path(f"{db}-wal").write_bytes(b"\x00" * 200)

    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path) as handle:
        assert handle.connection.execute("SELECT name FROM files").fetchone() == ("Only.txt",)

    [failure] = ledger.failures()
    assert failure.role == "wal" and failure.status == "parse_error"
    assert "WAL recovery" in failure.detail
    assert ledger.recoveries() == []


def test_recovery_off_by_default(tmp_path, ledger):
    set_wal_recovery(False)
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('A', 1)", "DELETE FROM files")
    db = w.capture(tmp_path / "evidence")
    w.close()

    with open_sqlite_evidence(db, ledger=ledger, temp_root=tmp_path):
        pass

    assert ledger.recoveries() == []


def test_recovered_csv_and_manifest(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('Gone.pdf', 3)", "DELETE FROM files")
    db = w.capture(tmp_path / "evidence")
    w.close()
    _recover(db, ledger, tmp_path)

    out = tmp_path / "out"
    csv_path = ledger.write_recovered_rows(out)
    json_path, _ = ledger.write_manifest(out, tool_version="test")

    with open(csv_path, encoding="utf-8", newline="") as handle:
        [row] = [r for r in csv.DictReader(handle) if r["table"] == "files"]
    assert json.loads(row["values_json"]) == {"id": 1, "name": "Gone.pdf", "size": 3}
    assert row["database_sha256"] and row["wal_sha256"]
    assert row["row_state"] == "not_in_current"

    manifest = json.loads(json_path.read_text(encoding="utf-8"))
    assert manifest["wal_recovery_enabled"] is True
    [summary] = manifest["wal_recovery"]
    assert summary["rows_reported"] >= 1 and summary["wal_path"].endswith("-wal")
    assert "leads to verify" in manifest["wal_recovery_note"]


def test_wal_checksum_big_endian_variant(tmp_path):
    # SQLite on big-endian hosts writes magic 0x377f0683 and big-endian
    # checksums.  Build a one-frame WAL by hand and check it verifies.
    from ode.wal_recovery import _checksum

    page_size = 512
    header = struct.pack(">6I", 0x377F0683, 3007000, page_size, 0, 11, 22)
    h0, h1 = _checksum(header, 0, 0, True)
    page = bytes(range(256)) * 2
    frame_head = struct.pack(">2I", 1, 1)
    f0, f1 = _checksum(frame_head, h0, h1, True)
    f0, f1 = _checksum(page, f0, f1, True)
    wal = header + struct.pack(">2I", h0, h1) + frame_head + struct.pack(">4I", 11, 22, f0, f1) + page

    path = tmp_path / "be.db-wal"
    path.write_bytes(wal)
    _, frames = read_wal(path)
    assert len(frames) == 1 and frames[0].checksum_ok


# ---- Command line ------------------------------------------------------------

def _safe_delete_with_deleted_row(tmp_path):
    w = Writer(tmp_path / "evidence" / "Business1", name="SafeDelete.db")
    w.run("CREATE TABLE items_moved_to_recycle_bin (parentResourceId TEXT, resourceId TEXT, "
          "itemName TEXT, volumeId INTEGER, fileId INTEGER, notificationTime INTEGER)",
          "CREATE TABLE filter_delete_info (path TEXT, volumeId INTEGER, fileId INTEGER, "
          "notificationTime INTEGER, process TEXT)",
          "INSERT INTO items_moved_to_recycle_bin VALUES ('P!1', 'R!1', 'Minutes.docx', 1, 1, 1700000000)",
          "INSERT INTO items_moved_to_recycle_bin VALUES ('P!1', 'R!2', 'Purged.docx', 1, 2, 1700000001)",
          "DELETE FROM items_moved_to_recycle_bin WHERE itemName = 'Purged.docx'")
    # Copy into a separate evidence folder while the writer is open.
    db = w.capture(tmp_path / "case" / "Business1")
    w.close()
    return db


def test_cli_recover_wal_writes_recovered_rows(tmp_path):
    from test_parsers_evidence import _run_cli

    db = _safe_delete_with_deleted_row(tmp_path)
    before = snapshot(db.parent)
    out = tmp_path / "out"

    proc = _run_cli("--SAFE_DEL", str(db), "--recover-wal", "--csv", "--output-dir", str(out), cwd=tmp_path)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert snapshot(db.parent) == before
    with open(out / "OneDriveExplorer_wal_recovered.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    names = [json.loads(r["values_json"]).get("itemName") for r in rows
             if r["table"] == "items_moved_to_recycle_bin"]
    assert "Purged.docx" in names
    assert "row(s) recovered from superseded WAL frames" in proc.stdout


def test_cli_without_flag_writes_no_recovered_rows(tmp_path):
    from test_parsers_evidence import _run_cli

    db = _safe_delete_with_deleted_row(tmp_path)
    out = tmp_path / "out"

    proc = _run_cli("--SAFE_DEL", str(db), "--csv", "--output-dir", str(out), cwd=tmp_path)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not (out / "OneDriveExplorer_wal_recovered.csv").exists()
    manifest = json.loads((out / "OneDriveExplorer_evidence_manifest.json").read_text(encoding="utf-8"))
    assert manifest["wal_recovery_enabled"] is False


# ---- Review fixes ------------------------------------------------------------

def test_unchanged_overflowing_row_is_not_reported(tmp_path, ledger):
    # The big row's leaf page is rewritten when its neighbour changes; the big
    # row itself is unchanged and must not be reported as an older version.
    w = Writer(tmp_path / "build")
    w.run(FILES,
          f"INSERT INTO files (name, size) VALUES ('{'B' * 9000}', 1)",
          "INSERT INTO files (name, size) VALUES ('Small.txt', 2)",
          "UPDATE files SET size = 3 WHERE id = 2")
    db = w.capture(tmp_path / "evidence")
    w.close()

    rows = _by_rowid(_recover(db, ledger, tmp_path))

    assert 1 not in rows
    assert rows[2].row_state == "older_version" and rows[2].values["size"] == 2


def test_rows_from_a_reused_page_are_not_credited_to_the_new_table(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    # Five integer columns: also the shape of sqlite_master, which must not
    # be matched by shape.
    w.run("CREATE TABLE old_counts (a INTEGER, b INTEGER, c INTEGER, d INTEGER, e INTEGER)")
    for i in range(20):
        w.run(f"INSERT INTO old_counts VALUES ({i}, {i + 1}, {i + 2}, {i + 3}, {i + 4})")
    w.run("DROP TABLE old_counts",
          "CREATE TABLE notes (title TEXT, body TEXT, tag TEXT, owner TEXT, folder TEXT)")
    for i in range(20):
        w.run(f"INSERT INTO notes VALUES ('Note {i}', 'Body', 'tag', 'owner', 'folder')")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    old = [r for r in result.rows if r.table != "sqlite_master"
           and all(isinstance(v, int) for v in r.values.values())]
    assert old, "rows of the dropped table were not recovered at all"
    for row in old:
        assert row.table == "" and row.table_match == "unknown" and row.row_state == "unmatched"
    assert not [r for r in result.rows if r.table == "notes"]
    for row in result.rows:
        if row.table == "sqlite_master":
            assert row.table_match in (MATCH_PAGE_AND_SHAPE, MATCH_PAGE_SHORTER)


def test_invalid_text_is_kept_as_bytes_and_flagged(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES (CAST(x'41ff42' AS TEXT), 1)",
          "DELETE FROM files")
    db = w.capture(tmp_path / "evidence")
    w.close()

    [row] = _by_rowid(_recover(db, ledger, tmp_path)).values()

    assert row.undecodable_text is True
    assert row.values["name"] == "x'41ff42'"


def test_frames_are_not_held_in_memory(tmp_path):
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('A', 1)")
    db = w.capture(tmp_path / "copy")
    w.close()

    _, frames = read_wal(Path(f"{db}-wal"))

    assert frames and all(not hasattr(f, "data") for f in frames)


def test_identical_rows_are_counted_once_and_frames_by_state(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES, "INSERT INTO files (name, size) VALUES ('Stable.txt', 1)",
          "INSERT INTO files (name, size) VALUES ('Changing.txt', 0)")
    for size in (1, 2, 3, 4):
        w.run(f"UPDATE files SET size = {size} WHERE id = 2")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)
    summary = result.summary

    # 'Stable.txt' is unchanged on every older version of its page but is
    # one row; at most sqlite_master's unchanged row is counted besides it.
    assert 1 <= summary.unique_rows_identical_to_current <= 2
    assert summary.committed_superseded_frames >= 4
    non_current = (summary.committed_superseded_frames + summary.uncommitted_frames
                   + summary.outside_chain_frames)
    assert summary.committed_frames - summary.committed_superseded_frames + non_current == summary.frames
    assert [r.values["size"] for r in result.rows if r.table == "files"] == [0, 1, 2, 3]


# ---- Greptile review fixes --------------------------------------------------

def test_damaged_text_in_a_current_row_does_not_stop_recovery(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES,
          "INSERT INTO files (name, size) VALUES (CAST(x'41ff42' AS TEXT), 1)",
          "INSERT INTO files (name, size) VALUES ('Other.txt', 2)",
          "UPDATE files SET size = 3 WHERE id = 2")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)
    rows = _by_rowid(result)

    assert ledger.failures() == []
    assert rows[2].row_state == "older_version" and rows[2].values["size"] == 2
    assert 1 not in rows  # unchanged damaged row compares equal and is not reported
    assert result.summary.rows_not_compared == 0


def _frame(index, page_no, commit_size):
    return WalFrame(index, page_no, commit_size, True, True, 0)


def test_page_rewritten_inside_one_transaction_is_not_committed_history():
    frames = [
        _frame(0, 2, 0),   # transaction A writes page 2 ...
        _frame(1, 2, 0),   # ... then writes it again
        _frame(2, 3, 3),   # A commits
        _frame(3, 2, 3),   # transaction B rewrites page 2 and commits
    ]

    current = classify_frames(frames)

    assert [f.state for f in frames] == [
        WITHIN_TRANSACTION, COMMITTED_SUPERSEDED, "current", "current"]
    assert current[2] is frames[3]


def test_text_and_blob_versions_of_a_row_are_kept_apart(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run(FILES,
          "INSERT INTO files (name, size) VALUES ('x''4142''', 1)",
          "UPDATE files SET name = x'4142' WHERE id = 1",
          "DELETE FROM files WHERE id = 1")
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    names = sorted(r.values["name"] for r in result.rows if r.table == "files")
    assert names == ["x'4142'", "x'4142'"]  # two versions, not merged into one


def test_table_name_cannot_run_as_a_spreadsheet_formula(tmp_path, ledger):
    w = Writer(tmp_path / "build")
    w.run('CREATE TABLE "=1+1" (name TEXT)',
          """INSERT INTO "=1+1" VALUES ('Gone.txt')""",
          'DELETE FROM "=1+1"')
    db = w.capture(tmp_path / "evidence")
    w.close()
    _recover(db, ledger, tmp_path)

    csv_path = ledger.write_recovered_rows(tmp_path / "out")

    with open(csv_path, encoding="utf-8", newline="") as handle:
        tables = {r["table"] for r in csv.DictReader(handle)}
    assert "'=1+1" in tables and "=1+1" not in tables


def test_pages_cut_off_by_a_shrinking_commit_are_older_versions():
    frames = [
        _frame(0, 5, 5),   # page 5 committed; database is 5 pages
        _frame(1, 2, 3),   # next commit shrinks the database to 3 pages
    ]

    current = classify_frames(frames)

    assert frames[0].state == COMMITTED_SUPERSEDED
    assert 5 not in current and current[2] is frames[1]


def test_rows_on_pages_removed_by_vacuum_are_recovered(tmp_path, ledger):
    w = Writer(tmp_path / "build", page_size=1024)
    w.run(FILES)
    for i in range(1, 200):
        w.run(f"INSERT INTO files (name, size) VALUES ('Vacuumed {i:03}.txt {'p' * 40}', {i})")
    w.run("PRAGMA wal_checkpoint(TRUNCATE)")  # rows now only in the database file
    w.run("DELETE FROM files WHERE id > 10")
    w.run("VACUUM")                            # shrinks the database, all in the WAL
    db = w.capture(tmp_path / "evidence")
    w.close()

    result = _recover(db, ledger, tmp_path)

    gone = {r.rowid for r in result.rows if r.table == "files" and r.row_state == "not_in_current"}
    assert gone, "rows on pages cut off by VACUUM were not recovered"
