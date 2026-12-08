"""Shared fixtures.  All databases are synthetic and built at test time."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from ode.evidence import get_ledger  # noqa: E402


@pytest.fixture(autouse=True)
def clean_ledger():
    get_ledger().reset()
    yield
    get_ledger().reset()


def snapshot(folder: Path) -> dict[str, tuple[str, int, int]]:
    """Name -> (sha256, size, mtime_ns) for every file below ``folder``."""
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            result[str(path.relative_to(folder))] = (
                hashlib.sha256(data).hexdigest(), len(data), path.stat().st_mtime_ns,
            )
    return result


def build_wal_database(target: Path, statements: list[str], *, keep_shm: bool = True,
                       work: Path) -> Path:
    """Create a WAL-mode database whose rows are still only in the -wal file.

    The database is written in ``work`` and, while the writer still holds it
    open (so nothing has been checkpointed), the database, -wal and optionally
    -shm files are copied to ``target`` - the same state an acquisition of a
    running OneDrive client captures.
    """
    work.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    source = work / target.name
    writer = sqlite3.connect(source)
    try:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("PRAGMA wal_autocheckpoint=0")
        for statement in statements:
            writer.execute(statement)
        writer.commit()

        shutil.copyfile(source, target)
        shutil.copyfile(f"{source}-wal", f"{target}-wal")
        if keep_shm:
            shutil.copyfile(f"{source}-shm", f"{target}-shm")
    finally:
        writer.close()
    return target


def build_hot_journal_database(target: Path, *, work: Path, rows: int = 50) -> Path:
    """Create a rollback-journal database captured mid-transaction.

    ``rows`` committed rows are written, then an UPDATE large enough to spill
    uncommitted pages into the database file is started, and the database and
    its hot -journal are copied to ``target`` before the transaction ends.
    """
    work.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    source = work / target.name
    writer = sqlite3.connect(source, isolation_level=None)
    try:
        writer.execute("PRAGMA journal_mode=DELETE")
        writer.execute("PRAGMA page_size=512")
        writer.execute("PRAGMA cache_size=1")
        writer.execute("CREATE TABLE items (name TEXT)")
        writer.execute("BEGIN")
        for i in range(rows):
            writer.execute("INSERT INTO items VALUES (?)", (f"Committed file {i}.txt " + "x" * 200,))
        writer.execute("COMMIT")
        writer.execute("BEGIN")
        writer.execute("UPDATE items SET name = 'UNCOMMITTED ' || name")
        shutil.copyfile(source, target)
        shutil.copyfile(f"{source}-journal", f"{target}-journal")
        writer.execute("ROLLBACK")
    finally:
        writer.close()
    return target


def build_database(target: Path, statements: list[str]) -> Path:
    """Create an ordinary rollback-journal database with no sidecar files."""
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target)
    try:
        for statement in statements:
            connection.execute(statement)
        connection.commit()
    finally:
        connection.close()
    return target
