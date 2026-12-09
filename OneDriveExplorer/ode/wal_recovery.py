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

"""Recover older row versions from superseded SQLite WAL frames.

A WAL file holds every page version written since the last checkpoint reset,
not just the newest one.  SQLite shows only the newest committed version of
each page; older versions, versions from transactions that never committed,
and frames left over from an earlier WAL generation stay in the file until it
is overwritten.  Those page versions can hold rows that have since been
changed or deleted.

This module reads such frames from a *working copy* of a WAL file (see
:mod:`ode.evidence`), decodes the table rows on them, and compares each row
with the current database:

* rows identical to the current row are not reported (they add nothing);
* rows whose rowid still exists with different values are ``older_version``;
* rows whose rowid no longer exists are ``not_in_current``;
* rows that cannot be tied to one table are ``unmatched``.

Every recovered row says which frames it came from, whether those frames were
committed, superseded within one transaction, uncommitted or outside the valid
WAL chain, and how the
row was matched to a table.  Recovered rows are reconstructions from page
images: they are leads to verify, not the database as SQLite presents it.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

log = logging.getLogger(__name__)

WAL_MAGIC_LE = 0x377F0682
WAL_MAGIC_BE = 0x377F0683
WAL_HEADER_SIZE = 32
FRAME_HEADER_SIZE = 24

PAGE_INTERIOR_TABLE = 0x05
PAGE_LEAF_TABLE = 0x0D

# Frame states, from most to least trustworthy.
COMMITTED_SUPERSEDED = "committed_superseded"   # committed, later replaced
WITHIN_TRANSACTION = "superseded_within_transaction"  # rewritten later in the same transaction:
                                                      # never visible to a reader
UNCOMMITTED = "uncommitted"                     # valid frame after the last commit
OUTSIDE_CHAIN = "outside_valid_chain"           # stale generation or bad checksum

# How a recovered row was tied to a table, from strongest to weakest.
MATCH_PAGE_AND_SHAPE = "page_and_shape"          # page in the table's current tree; same column
                                                 # count and every value fits the column types
MATCH_PAGE_SHORTER = "page_shorter_record"       # as above but fewer values than columns, as for
                                                 # rows written before ALTER TABLE ADD COLUMN
MATCH_SHAPE_ONLY = "shape_only"                  # page not in any table now; exactly one table has
                                                 # this column count with fitting types
MATCH_UNKNOWN = "unknown"                        # no single table fits; values still reported

SCHEMA_TABLE = "sqlite_master"


class WalRecoveryError(Exception):
    """The WAL or database could not be read for recovery."""


@dataclass
class WalFrame:
    index: int            # 0-based frame number in the file
    page_no: int
    commit_size: int      # non-zero on the last frame of a transaction
    salt_ok: bool
    checksum_ok: bool
    offset: int           # file offset of the page image (not kept in memory)
    state: str = ""       # current, committed_superseded, uncommitted, outside_valid_chain


@dataclass
class WalSummary:
    page_size: int = 0
    frames: int = 0
    valid_frames: int = 0
    committed_frames: int = 0
    committed_superseded_frames: int = 0
    within_transaction_frames: int = 0
    uncommitted_frames: int = 0
    outside_chain_frames: int = 0
    leaf_pages_decoded: int = 0
    other_pages_skipped: int = 0
    cells_decoded: int = 0
    cells_undecodable: int = 0
    unique_rows_identical_to_current: int = 0
    rows_not_compared: int = 0
    rows_reported: int = 0


@dataclass
class RecoveredRow:
    table: str
    table_match: str
    rowid: int
    row_state: str                # older_version, not_in_current or unmatched
    frame_states: str             # ';'-joined, best state first
    frames: str                   # ';'-joined frame indices
    pages: str                    # ';'-joined page numbers
    truncated: bool               # part of the row was on overflow pages that were not read
    undecodable_text: bool        # some text was not valid in the database encoding;
                                  # those values are given as hex bytes
    values: dict = field(default_factory=dict)

    def values_json(self) -> str:
        return json.dumps(self.values, ensure_ascii=False, sort_keys=False)


@dataclass
class DecodedRecord:
    values: list
    truncated: set        # indices of values lost to unread overflow pages
    bad_text: set         # indices of text values kept as raw bytes


# ---------------------------------------------------------------------------
# WAL frames

def _checksum(data: bytes, s0: int, s1: int, big_endian: bool) -> tuple[int, int]:
    fmt = ">II" if big_endian else "<II"
    for x0, x1 in struct.iter_unpack(fmt, data):
        s0 = (s0 + x0 + s1) & 0xFFFFFFFF
        s1 = (s1 + x1 + s0) & 0xFFFFFFFF
    return s0, s1


def read_wal(path: Path) -> tuple[int, list[WalFrame]]:
    """Read every frame header of a WAL file and validate the checksum chain.

    Pages are read one at a time and not kept; use :func:`read_frame_page` to
    read a frame's page again.  Returns ``(page_size, frames)``.  Frames after
    the first salt or checksum failure are still returned, marked as outside
    the valid chain.
    """
    with open(path, "rb") as handle:
        header = handle.read(WAL_HEADER_SIZE)
        if len(header) < WAL_HEADER_SIZE:
            raise WalRecoveryError("WAL file is shorter than its header")

        magic, _version, page_size, _seq, salt1, salt2, hc0, hc1 = struct.unpack(">8I", header)
        if magic not in (WAL_MAGIC_LE, WAL_MAGIC_BE):
            raise WalRecoveryError("WAL header magic number is not valid")
        if page_size == 1:
            page_size = 65536
        if page_size < 512 or page_size > 65536 or page_size & (page_size - 1):
            raise WalRecoveryError(f"WAL header page size {page_size} is not valid")

        big_endian = magic == WAL_MAGIC_BE
        s0, s1 = _checksum(header[:24], 0, 0, big_endian)
        chain_ok = (s0, s1) == (hc0, hc1)

        frames: list[WalFrame] = []
        offset = WAL_HEADER_SIZE
        index = 0
        while True:
            frame_header = handle.read(FRAME_HEADER_SIZE)
            page = handle.read(page_size)
            if len(frame_header) < FRAME_HEADER_SIZE or len(page) < page_size:
                break  # a partial frame at the end is not a frame
            page_no, commit_size, f_salt1, f_salt2, fc0, fc1 = struct.unpack(">6I", frame_header)
            salt_ok = (f_salt1, f_salt2) == (salt1, salt2)
            checksum_ok = False
            if chain_ok and salt_ok:
                n0, n1 = _checksum(frame_header[:8], s0, s1, big_endian)
                n0, n1 = _checksum(page, n0, n1, big_endian)
                checksum_ok = (n0, n1) == (fc0, fc1)
                if checksum_ok:
                    s0, s1 = n0, n1
            if not (salt_ok and checksum_ok):
                chain_ok = False  # SQLite stops at the first bad frame
            frames.append(WalFrame(index, page_no, commit_size, salt_ok, checksum_ok,
                                   offset + FRAME_HEADER_SIZE))
            offset += FRAME_HEADER_SIZE + page_size
            index += 1
    return page_size, frames


def read_frame_page(handle: BinaryIO, frame: WalFrame, page_size: int) -> bytes:
    handle.seek(frame.offset)
    return handle.read(page_size)


def classify_frames(frames: list[WalFrame]) -> dict[int, WalFrame]:
    """Set each frame's state; return the current committed frame per page."""
    valid = [f for f in frames if f.checksum_ok]
    last_commit = -1
    for position, frame in enumerate(valid):
        if frame.commit_size:
            last_commit = position
    committed = valid[:last_commit + 1]

    # Only the last image of a page in each committed transaction was ever
    # visible to a reader; earlier images in the same transaction were not.
    # A commit frame records the database size in pages after that commit:
    # pages beyond it were cut off (VACUUM, auto-vacuum), so their last
    # images are no longer current but older versions, like any other.
    current: dict[int, WalFrame] = {}
    visible_ids: set[int] = set()
    last_in_transaction: dict[int, WalFrame] = {}
    for frame in committed:
        last_in_transaction[frame.page_no] = frame
        if frame.commit_size:
            visible_ids.update(id(f) for f in last_in_transaction.values())
            current.update(last_in_transaction)
            last_in_transaction = {}
            for page_no in [p for p in current if p > frame.commit_size]:
                del current[page_no]

    committed_ids = {id(f) for f in committed}
    current_ids = {id(f) for f in current.values()}
    for frame in frames:
        if id(frame) in current_ids:
            frame.state = "current"
        elif id(frame) in visible_ids:
            frame.state = COMMITTED_SUPERSEDED
        elif id(frame) in committed_ids:
            frame.state = WITHIN_TRANSACTION
        elif frame.checksum_ok:
            frame.state = UNCOMMITTED
        else:
            frame.state = OUTSIDE_CHAIN
    return current


# ---------------------------------------------------------------------------
# B-tree pages and records

def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    value = 0
    for i in range(8):
        if pos + i >= len(buf):
            raise IndexError("varint runs past the end of the page")
        byte = buf[pos + i]
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, pos + i + 1
    if pos + 8 >= len(buf):
        raise IndexError("varint runs past the end of the page")
    value = (value << 8) | buf[pos + 8]
    return value, pos + 9


def _signed(value: int, bits: int) -> int:
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def _serial_value(serial: int, buf: bytes, pos: int, encoding: str):
    """Decode one record value.  Returns (value, length, bad_text).

    Blobs are returned as bytes.  Text that is not valid in ``encoding`` is
    returned as its raw bytes with ``bad_text`` set, never altered.
    """
    sizes = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 6, 6: 8, 7: 8, 8: 0, 9: 0}
    if serial in sizes:
        size = sizes[serial]
        if pos + size > len(buf):
            raise IndexError("value runs past the payload")
        raw = buf[pos:pos + size]
        if serial == 0:
            return None, 0, False
        if serial == 8:
            return 0, 0, False
        if serial == 9:
            return 1, 0, False
        if serial == 7:
            return struct.unpack(">d", raw)[0], size, False
        return _signed(int.from_bytes(raw, "big"), size * 8), size, False
    if serial in (10, 11):
        raise ValueError(f"reserved serial type {serial}")
    size = (serial - 12) // 2 if serial % 2 == 0 else (serial - 13) // 2
    if pos + size > len(buf):
        raise IndexError("value runs past the payload")
    raw = bytes(buf[pos:pos + size])
    if serial % 2 == 0:
        return raw, size, False
    try:
        return raw.decode(encoding), size, False
    except UnicodeDecodeError:
        return raw, size, True


def decode_record(payload: bytes, encoding: str, truncated: bool) -> DecodedRecord:
    """Decode a record.

    Values that lie past a truncated payload are ``None`` and listed in
    ``truncated``.  Raises ValueError/IndexError if the record header itself
    is malformed.
    """
    header_size, pos = _varint(payload, 0)
    if header_size < 1 or header_size > len(payload):
        raise ValueError("record header size is not valid")
    serials = []
    while pos < header_size:
        serial, pos = _varint(payload, pos)
        serials.append(serial)
    if pos != header_size:
        raise ValueError("record header does not end where its size says")

    record = DecodedRecord([], set(), set())
    body = header_size
    for index, serial in enumerate(serials):
        try:
            value, size, bad = _serial_value(serial, payload, body, encoding)
        except IndexError:
            if not truncated:
                raise
            record.values.append(None)
            record.truncated.add(index)
            body = len(payload)
            continue
        if bad:
            record.bad_text.add(index)
        record.values.append(value)
        body += size
    return record


def _local_payload(payload_size: int, usable: int) -> int:
    max_local = usable - 35
    if payload_size <= max_local:
        return payload_size
    min_local = ((usable - 12) * 32 // 255) - 23
    k = min_local + ((payload_size - min_local) % (usable - 4))
    return k if k <= max_local else min_local


def table_leaf_cells(page: bytes, page_no: int, usable: int):
    """Yield (rowid, payload, truncated) for each cell of a table leaf page."""
    base = 100 if page_no == 1 else 0
    if base >= len(page) or page[base] != PAGE_LEAF_TABLE:
        return
    cell_count = struct.unpack(">H", page[base + 3:base + 5])[0]
    for i in range(cell_count):
        pointer_at = base + 8 + 2 * i
        if pointer_at + 2 > len(page):
            raise IndexError("cell pointer array runs past the page")
        cell = struct.unpack(">H", page[pointer_at:pointer_at + 2])[0]
        payload_size, pos = _varint(page, cell)
        rowid, pos = _varint(page, pos)
        rowid = _signed(rowid, 64)
        local = _local_payload(payload_size, usable)
        if pos + local > usable:
            raise IndexError("cell payload runs past the usable page")
        yield rowid, page[pos:pos + local], local < payload_size


def _interior_children(page: bytes, page_no: int) -> list[int]:
    base = 100 if page_no == 1 else 0
    if page[base] != PAGE_INTERIOR_TABLE:
        return []
    cell_count = struct.unpack(">H", page[base + 3:base + 5])[0]
    children = [struct.unpack(">I", page[base + 8:base + 12])[0]]
    for i in range(cell_count):
        cell = struct.unpack(">H", page[base + 12 + 2 * i:base + 14 + 2 * i])[0]
        children.append(struct.unpack(">I", page[cell:cell + 4])[0])
    return children


# ---------------------------------------------------------------------------
# Tables and type affinity

def _affinity(declared: str) -> str:
    """SQLite's column affinity rules (https://sqlite.org/datatype3.html 3.1)."""
    declared = (declared or "").upper()
    if "INT" in declared:
        return "INTEGER"
    if any(word in declared for word in ("CHAR", "CLOB", "TEXT")):
        return "TEXT"
    if "BLOB" in declared or not declared:
        return "BLOB"
    if any(word in declared for word in ("REAL", "FLOA", "DOUB")):
        return "REAL"
    return "NUMERIC"


def _fits(value, affinity: str) -> bool:
    """Could SQLite have stored ``value`` in a column with this affinity?

    The useful test is TEXT: SQLite turns numbers stored there into text, so
    an integer or real value cannot come from a TEXT column.
    """
    if value is None or isinstance(value, bytes) or affinity in ("BLOB", "NUMERIC", "INTEGER", "REAL"):
        return True
    if affinity == "TEXT":
        return isinstance(value, str)
    return True


@dataclass
class _Table:
    name: str
    rootpage: int
    columns: list[str]
    affinities: list[str]
    ipk: int | None       # index of an INTEGER PRIMARY KEY column (stored as NULL)
    pages: set = field(default_factory=set)

    def fits(self, record: DecodedRecord) -> bool:
        if len(record.values) > len(self.columns):
            return False
        return all(
            _fits(value, self.affinities[i])
            for i, value in enumerate(record.values)
            if i not in record.truncated and i != self.ipk)


def _tables(connection: sqlite3.Connection) -> list[_Table]:
    # The schema table itself: older versions of its pages can show dropped
    # tables and changed definitions.  It is matched by page only.
    tables = [_Table(SCHEMA_TABLE, 1, ["type", "name", "tbl_name", "rootpage", "sql"],
                     ["TEXT", "TEXT", "TEXT", "INTEGER", "TEXT"], None)]
    rows = connection.execute(
        "SELECT name, rootpage, sql FROM sqlite_master WHERE type = 'table' AND rootpage > 0").fetchall()
    for name, rootpage, sql in rows:
        if sql and "WITHOUT ROWID" in sql.upper():
            continue  # stored as index b-trees; not handled here
        info = connection.execute(f'PRAGMA table_info("{name.replace(chr(34), chr(34) * 2)}")').fetchall()
        columns = [row[1] for row in info]
        affinities = [_affinity(row[2]) for row in info]
        pk = [row for row in info if row[5]]
        ipk = None
        if len(pk) == 1 and (pk[0][2] or "").upper() == "INTEGER":
            ipk = pk[0][0]
        tables.append(_Table(name, rootpage, columns, affinities, ipk))
    return tables


def _match_table(page_no: int, record: DecodedRecord, owner: dict, tables: list):
    count = len(record.values)
    table = owner.get(page_no)
    if table is not None and table.fits(record):
        if count == len(table.columns):
            return table, MATCH_PAGE_AND_SHAPE
        return table, MATCH_PAGE_SHORTER
    candidates = [t for t in tables
                  if t.name != SCHEMA_TABLE and len(t.columns) == count and t.fits(record)]
    if len(candidates) == 1:
        return candidates[0], MATCH_SHAPE_ONLY
    return None, MATCH_UNKNOWN


def _encoding(db_header: bytes) -> str:
    code = struct.unpack(">I", db_header[56:60])[0]
    return {2: "utf-16-le", 3: "utf-16-be"}.get(code, "utf-8")


# ---------------------------------------------------------------------------
# Recovery

def _output_value(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "x'" + bytes(value).hex() + "'"
    return value


def _current_row(connection: sqlite3.Connection, table: _Table, rowid: int):
    """Read the current row, keeping text that is not valid UTF-8 as bytes.

    SQLite hands text to Python as UTF-8 whatever the database encoding.
    Text is read as bytes and decoded here, so a row with damaged text can
    still be compared (recovered damaged text is also kept as bytes) instead
    of raising.  typeof() keeps blobs apart from text.
    """
    name = table.name.replace('"', '""')
    columns = ", ".join('"' + c.replace('"', '""') + '"' for c in table.columns)
    types = ", ".join('typeof("' + c.replace('"', '""') + '")' for c in table.columns)
    previous = connection.text_factory
    connection.text_factory = bytes
    try:
        row = connection.execute(
            f'SELECT {columns}, {types} FROM "{name}" WHERE rowid = ?', (rowid,)).fetchone()
    finally:
        connection.text_factory = previous
    if row is None:
        return None
    count = len(table.columns)
    values = []
    for value, kind in zip(row[:count], row[count:]):
        if kind == b"text":
            try:
                value = value.decode("utf-8")
            except UnicodeDecodeError:
                pass  # kept as bytes, as recovered damaged text is
        values.append(value)
    return values


def _typed_key(values: list, record: DecodedRecord) -> str:
    """A key that keeps text, blobs and undecodable text apart."""
    typed = [[type(v).__name__, v.hex() if isinstance(v, bytes) else v] for v in values]
    return json.dumps([typed, sorted(record.truncated), sorted(record.bad_text)])


def _same_as_current(record: DecodedRecord, current: list) -> bool:
    """True if every value that was actually decoded equals the current row.

    Values lost to unread overflow pages are not compared: they are unknown,
    not different.  A record written before ALTER TABLE ADD COLUMN is shorter
    than the current row; only the columns it holds are compared.
    """
    if len(record.values) > len(current):
        return False
    for index, value in enumerate(record.values):
        if index in record.truncated:
            continue
        now = current[index]
        if isinstance(now, memoryview):
            now = bytes(now)
        if value != now:
            return False
    return True


def recover_wal_rows(db_path: Path, wal_path: Path,
                     connection: sqlite3.Connection) -> tuple[list[RecoveredRow], WalSummary]:
    """Recover rows from superseded WAL frames of a working-copy database.

    ``connection`` must be open on ``db_path`` (it is used for the schema and
    to read current rows).  Nothing is written.
    """
    summary = WalSummary()
    page_size, frames = read_wal(wal_path)
    summary.page_size = page_size
    summary.frames = len(frames)
    current_frames = classify_frames(frames)
    summary.valid_frames = sum(1 for f in frames if f.checksum_ok)
    summary.committed_frames = sum(1 for f in frames if f.state in ("current", COMMITTED_SUPERSEDED))
    summary.committed_superseded_frames = sum(1 for f in frames if f.state == COMMITTED_SUPERSEDED)
    summary.within_transaction_frames = sum(1 for f in frames if f.state == WITHIN_TRANSACTION)
    summary.uncommitted_frames = sum(1 for f in frames if f.state == UNCOMMITTED)
    summary.outside_chain_frames = sum(1 for f in frames if f.state == OUTSIDE_CHAIN)

    with open(wal_path, "rb") as wal, open(db_path, "rb") as db:
        db_header = db.read(100)
        if len(db_header) == 100 and db_header.startswith(b"SQLite format 3\x00"):
            db_page_size = struct.unpack(">H", db_header[16:18])[0]
            db_page_size = 65536 if db_page_size == 1 else db_page_size
        else:
            # A database whose content is still entirely in the WAL: the
            # current page 1 in the WAL holds the header.
            page_one = current_frames.get(1)
            if page_one is None:
                raise WalRecoveryError("database header not found in the database or the WAL")
            db_header = read_frame_page(wal, page_one, page_size)[:100]
            db_page_size = page_size
        if db_page_size != page_size:
            raise WalRecoveryError(f"WAL page size {page_size} differs from database page size {db_page_size}")
        usable = page_size - db_header[20]
        encoding = _encoding(db_header)

        def current_page(page_no: int) -> bytes:
            frame = current_frames.get(page_no)
            if frame is not None:
                return read_frame_page(wal, frame, page_size)
            db.seek((page_no - 1) * page_size)
            return db.read(page_size)

        tables = _tables(connection)
        owner: dict[int, _Table] = {}
        for table in tables:
            stack, seen = [table.rootpage], set()
            while stack:
                page_no = stack.pop()
                if page_no in seen or page_no < 1:
                    continue
                seen.add(page_no)
                page = current_page(page_no)
                if len(page) < page_size:
                    continue
                try:
                    stack.extend(_interior_children(page, page_no))
                except (IndexError, struct.error) as exc:
                    log.debug("Table %s page %d: interior page unreadable: %s", table.name, page_no, exc)
            table.pages = seen
            for page_no in seen:
                owner.setdefault(page_no, table)

        collected: dict[tuple, RecoveredRow] = {}
        identical: set[tuple] = set()
        state_rank = {COMMITTED_SUPERSEDED: 0, WITHIN_TRANSACTION: 1, UNCOMMITTED: 2, OUTSIDE_CHAIN: 3}
        for frame in frames:
            if frame.state == "current":
                continue
            page = read_frame_page(wal, frame, page_size)
            base = 100 if frame.page_no == 1 else 0
            if page[base] != PAGE_LEAF_TABLE:
                summary.other_pages_skipped += 1
                continue
            summary.leaf_pages_decoded += 1
            try:
                cells = list(table_leaf_cells(page, frame.page_no, usable))
            except (IndexError, ValueError, struct.error) as exc:
                summary.cells_undecodable += 1
                log.debug("Frame %d page %d: cell array unreadable: %s", frame.index, frame.page_no, exc)
                continue

            for rowid, payload, truncated in cells:
                try:
                    record = decode_record(payload, encoding, truncated)
                except (IndexError, ValueError, struct.error) as exc:
                    summary.cells_undecodable += 1
                    log.debug("Frame %d page %d rowid %d: record unreadable: %s",
                              frame.index, frame.page_no, rowid, exc)
                    continue
                summary.cells_decoded += 1

                table, match = _match_table(frame.page_no, record, owner, tables)
                values = list(record.values)
                if table is not None:
                    if table.ipk is not None and table.ipk < len(values) and values[table.ipk] is None:
                        values[table.ipk] = rowid
                    record.values = values
                    columns = table.columns
                    named = {columns[i]: _output_value(v) for i, v in enumerate(values)}
                    key = (table.name, rowid, _typed_key(values, record))
                    try:
                        current = _current_row(connection, table, rowid)
                    except sqlite3.Error as exc:
                        # Report the row unjudged rather than lose it, or
                        # lose the rest of the recovery with it.
                        log.debug("Table %s rowid %d: current row unreadable: %s", table.name, rowid, exc)
                        row_state = "not_compared"
                    else:
                        if current is not None and _same_as_current(record, current):
                            identical.add(key)
                            continue
                        row_state = "older_version" if current is not None else "not_in_current"
                    table_name = table.name
                else:
                    named = {f"col{i}": _output_value(v) for i, v in enumerate(values)}
                    key = ("", rowid, _typed_key(values, record))
                    row_state = "unmatched"  # no table to compare with
                    table_name = ""

                existing = collected.get(key)
                if existing is None:
                    collected[key] = RecoveredRow(
                        table=table_name, table_match=match, rowid=rowid, row_state=row_state,
                        frame_states=frame.state, frames=str(frame.index), pages=str(frame.page_no),
                        truncated=bool(record.truncated), undecodable_text=bool(record.bad_text),
                        values=named)
                else:
                    states = set(existing.frame_states.split(";")) | {frame.state}
                    existing.frame_states = ";".join(sorted(states, key=state_rank.get))
                    existing.frames += f";{frame.index}"
                    if str(frame.page_no) not in existing.pages.split(";"):
                        existing.pages += f";{frame.page_no}"

    summary.unique_rows_identical_to_current = len(identical)
    summary.rows_not_compared = sum(1 for r in collected.values() if r.row_state == "not_compared")
    rows = sorted(collected.values(), key=lambda r: (r.table, r.rowid, r.frames))
    summary.rows_reported = len(rows)
    return rows, summary
