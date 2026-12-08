"""Adaptive concurrency policy for OneDrive ODL parsing.

The policy is intentionally UI-neutral so GUI and CLI parsing make the same
choice.  ``workers=None`` and ``parallel=None`` mean automatic selection.
Manual values always win, subject only to basic safety/validity constraints.
"""
from __future__ import annotations

from dataclasses import dataclass
import ctypes
import math
import os
from pathlib import Path
from typing import Iterable, Sequence


_MIB = 1024 * 1024
MAX_MANUAL_WORKERS = 61  # ProcessPoolExecutor Windows limit.


@dataclass(frozen=True)
class ODLWorkload:
    file_count: int
    total_bytes: int
    largest_bytes: int
    average_bytes: int


@dataclass(frozen=True)
class ODLConcurrencyDecision:
    workers: int
    parallel: bool
    automatic_workers: bool
    automatic_parallel: bool
    cpu_count: int
    available_memory: int | None
    workload: ODLWorkload
    reason: str

    @property
    def mode(self) -> str:
        return "parallel" if self.parallel and self.workers > 1 else "sequential"

    @property
    def label(self) -> str:
        if self.mode == "sequential":
            return "sequential"
        return f"parallel, {self.workers} workers"


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def available_memory_bytes() -> int | None:
    """Best-effort available physical memory without adding a dependency."""
    try:
        if os.name == "nt":
            status = _MemoryStatusEx()
            status.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys)
    except Exception:
        pass

    try:
        pages = os.sysconf("SC_AVPHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return int(pages * page_size)
    except (AttributeError, OSError, ValueError):
        return None


def inspect_odl_workload(filenames: Sequence[str] | Iterable[str]) -> ODLWorkload:
    files = list(filenames)
    sizes: list[int] = []
    for filename in files:
        try:
            sizes.append(max(0, int(Path(filename).stat().st_size)))
        except OSError:
            sizes.append(0)

    total = sum(sizes)
    count = len(files)
    return ODLWorkload(
        file_count=count,
        total_bytes=total,
        largest_bytes=max(sizes, default=0),
        average_bytes=(total // count) if count else 0,
    )


def _memory_worker_cap(available_memory: int | None) -> int:
    # Parsing a file creates a DataFrame in the worker and again retains the
    # result in the parent.  A conservative 512 MiB/worker budget avoids an
    # aggressive auto setting on memory-constrained systems while still
    # allowing modern workstations to scale.
    if not available_memory:
        return 64
    return max(1, int(available_memory // (512 * _MIB)))


def choose_odl_concurrency(
    filenames: Sequence[str] | Iterable[str],
    *,
    workers: int | None = None,
    parallel: bool | None = None,
    cpu_count: int | None = None,
    available_memory: int | None = None,
) -> ODLConcurrencyDecision:
    """Choose ODL process concurrency from hardware and workload.

    Automatic mode aims to avoid process-spawn overhead for tiny workloads and
    reserves one logical CPU for the parent/UI.  It also caps workers by
    available memory and by the amount of work so a large-core machine does not
    spawn dozens of mostly idle Python processes.
    """
    files = list(filenames)
    workload = inspect_odl_workload(files)
    cpus = max(1, int(cpu_count if cpu_count is not None else (os.cpu_count() or 1)))
    memory = available_memory if available_memory is not None else available_memory_bytes()

    if workers is not None:
        workers = int(workers)
        if workers < 1 or workers > MAX_MANUAL_WORKERS:
            raise ValueError(
                f"workers must be between 1 and {MAX_MANUAL_WORKERS}"
            )

    auto_workers = workers is None
    auto_parallel = parallel is None

    if workload.file_count <= 1:
        return ODLConcurrencyDecision(
            workers=1,
            parallel=False,
            automatic_workers=auto_workers,
            automatic_parallel=auto_parallel,
            cpu_count=cpus,
            available_memory=memory,
            workload=workload,
            reason="one or fewer ODL files",
        )

    # Keep one logical CPU free for the parent process/UI where possible.
    cpu_cap = max(1, cpus - 1) if cpus > 2 else cpus
    memory_cap = _memory_worker_cap(memory)

    if workers is None:
        # Aim for at least ~4 files or ~16 MiB of source data per worker.  The
        # max() lets either many small files or fewer large files justify more
        # workers, while the caps prevent over-subscription.
        by_count = max(1, math.ceil(workload.file_count / 4))
        by_bytes = max(1, math.ceil(workload.total_bytes / (16 * _MIB)))
        desired = max(2, by_count, by_bytes)
        # ProcessPool spawn + pandas/cstruct state has non-trivial overhead;
        # beyond 12 workers the returns diminish rapidly for typical ODL sets.
        workers = min(workload.file_count, cpu_cap, memory_cap, 12, desired)
        workers = max(1, workers)
    else:
        # Manual worker count is honored, but there cannot be more useful
        # workers than files.  Do not silently cap a manual value by CPU count.
        workers = min(workers, workload.file_count)

    # Approximate parse work includes a per-file cost because ODL setup/header
    # processing matters even when files themselves are small.
    work_score = workload.total_bytes + workload.file_count * (256 * 1024)
    auto_parallel_ok = (
        workers > 1
        and workload.file_count >= 3
        and work_score >= 8 * _MIB
    )

    if parallel is None:
        use_parallel = auto_parallel_ok
    else:
        use_parallel = bool(parallel) and workers > 1

    if not use_parallel:
        reason = (
            "parallel disabled by user"
            if parallel is False
            else "workload too small for process-pool overhead"
        )
        effective_workers = 1
    else:
        reason = (
            "manual parallel setting"
            if parallel is True
            else "automatic hardware/workload selection"
        )
        effective_workers = workers

    return ODLConcurrencyDecision(
        workers=effective_workers,
        parallel=use_parallel,
        automatic_workers=auto_workers,
        automatic_parallel=auto_parallel,
        cpu_count=cpus,
        available_memory=memory,
        workload=workload,
        reason=reason,
    )


def parse_workers_setting(value) -> int | None:
    """Normalize persisted/CLI worker settings (``auto`` -> ``None``)."""
    if value is None or value == 0:
        return None
    if isinstance(value, str):
        stripped = value.strip().lower()
        if stripped in {"", "auto", "none", "0"}:
            return None
        value = stripped
    parsed = int(value)
    if parsed < 1 or parsed > MAX_MANUAL_WORKERS:
        raise ValueError(
            f"ODL workers must be 'auto' or an integer from 1 to {MAX_MANUAL_WORKERS}"
        )
    return parsed


def parse_parallel_setting(value) -> bool | None:
    """Normalize persisted/CLI parallel mode (auto/on/off)."""
    if value is None or value is True or value is False:
        return value
    text = str(value).strip().lower()
    if text in {"auto", "", "none"}:
        return None
    if text in {"on", "true", "yes", "1", "enabled"}:
        return True
    if text in {"off", "false", "no", "0", "disabled"}:
        return False
    raise ValueError("ODL parallel must be one of: auto, on, off")
