# OneDriveExplorer
# Copyright (C) 2022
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

from __future__ import annotations

import io
import logging
import ntpath
import os
import time
from typing import Iterable

import psutil
import pytsk3


log = logging.getLogger(__name__)


def _windows_drive(path: str) -> str:
    drive, _tail = ntpath.splitdrive(path or "")
    return drive.rstrip("\\/").upper()


def _raw_device(device: str) -> str:
    """Return the Windows raw-device path expected by pytsk3."""
    value = (device or "").strip()
    if value.startswith("\\\\.\\"):
        return value
    drive = _windows_drive(value) or value.rstrip("\\/")
    return f"\\\\.\\{drive}"


def _internal_ntfs_path(path: str) -> str:
    """Convert a Windows path to a TSK path relative to the volume root."""
    _drive, tail = ntpath.splitdrive(path or "")
    value = (tail or path or "").replace("\\", "/")
    if not value.startswith("/"):
        value = "/" + value
    return value


def directoryRecurse(directoryObject, parentPath, user, filedata=False):
    """Compatibility fallback that scans one directory for ``NTUSER.DAT``."""
    for entryObject in directoryObject:
        if entryObject.info.name.name in [b".", b".."]:
            continue

        try:
            f_type = entryObject.info.name.type
            size = entryObject.info.meta.size
        except Exception:
            continue

        try:
            if f_type != pytsk3.TSK_FS_NAME_TYPE_REG or size == 0:
                continue
            if entryObject.info.name.name.upper() != b"NTUSER.DAT":
                continue

            log.info(
                "NTUSER: user=%s directory-scan fallback found NTUSER.DAT bytes=%d",
                user,
                size,
            )
            return io.BytesIO(entryObject.read_random(0, size))
        except IOError as exc:
            log.error(exc)
    return False


class LiveHiveReader:
    """Fast NTUSER.DAT reader for Live Mode.

    The old implementation reopened every NTFS volume and enumerated the user
    directory for each profile.  This reader first attempts the exact normal
    filesystem path, then falls back to pytsk3 while caching ``Img_Info`` and
    ``FS_Info`` per volume for the entire discovery run.  The raw fallback also
    opens ``/Users/<user>/NTUSER.DAT`` directly before falling back to a one-
    directory scan for compatibility.
    """

    def __init__(self, partitions: Iterable | None = None):
        self.partitions = list(partitions) if partitions is not None else list(psutil.disk_partitions())
        self._images: dict[str, object] = {}
        self._filesystems: dict[str, object] = {}

    def _partition_for_path(self, path: str):
        wanted = _windows_drive(path)
        if not wanted:
            wanted = _windows_drive(os.path.expandvars("%SystemDrive%"))

        for partition in self.partitions:
            if "NTFS" not in str(getattr(partition, "fstype", "")).upper():
                continue
            for candidate in (getattr(partition, "device", ""), getattr(partition, "mountpoint", "")):
                if _windows_drive(candidate) == wanted:
                    return partition

        # A normal live Windows path already tells us the target volume.  Use
        # it even if psutil omitted the partition from its snapshot.
        if wanted:
            return type("Partition", (), {"device": wanted, "mountpoint": wanted + "\\", "fstype": "NTFS"})()
        return None

    def _filesystem_for_path(self, path: str):
        partition = self._partition_for_path(path)
        if partition is None:
            return None

        device = _windows_drive(getattr(partition, "device", "")) or str(getattr(partition, "device", ""))
        key = device.upper()
        if key in self._filesystems:
            log.debug("NTUSER: reusing cached raw NTFS filesystem drive=%s", key)
            return self._filesystems[key]

        raw = _raw_device(getattr(partition, "device", device))
        started = time.perf_counter()
        log.info("NTUSER: opening raw NTFS volume device=%s", raw)
        image = pytsk3.Img_Info(raw)
        filesystem = pytsk3.FS_Info(image)
        log.info(
            "NTUSER: raw NTFS volume ready device=%s elapsed=%.3fs",
            raw,
            time.perf_counter() - started,
        )
        self._images[key] = image
        self._filesystems[key] = filesystem
        return filesystem

    @staticmethod
    def _read_normal_path(hive_path: str):
        try:
            with open(hive_path, "rb", buffering=1024 * 1024) as handle:
                return io.BytesIO(handle.read())
        except (OSError, PermissionError) as exc:
            log.debug(
                "NTUSER: normal filesystem read unavailable path=%s error=%s",
                hive_path,
                exc,
            )
            return False

    @staticmethod
    def _read_tsk_file(file_object):
        try:
            size = file_object.info.meta.size
        except Exception:
            return False
        if not size:
            return False
        return io.BytesIO(file_object.read_random(0, size))

    def read_hive(self, hive_path: str, user: str | None = None):
        """Read one NTUSER.DAT using the fastest available path."""
        if not hive_path:
            log.warning("NTUSER: read requested without a hive path")
            return False

        user_label = user or ntpath.basename(ntpath.dirname(hive_path)) or "unknown"
        started = time.perf_counter()
        try:
            exists = os.path.exists(hive_path)
            size_hint = os.path.getsize(hive_path) if exists else None
        except OSError:
            exists = False
            size_hint = None

        log.info(
            "NTUSER: user=%s acquisition started path=%s exists=%s size=%s",
            user_label,
            hive_path,
            exists,
            size_hint if size_hint is not None else "unknown",
        )

        direct = self._read_normal_path(hive_path)
        if direct:
            size = direct.getbuffer().nbytes
            log.info(
                "NTUSER: user=%s acquired method=filesystem bytes=%d elapsed=%.3fs",
                user_label,
                size,
                time.perf_counter() - started,
            )
            return direct

        log.info(
            "NTUSER: user=%s normal read unavailable; trying raw NTFS fallback",
            user_label,
        )
        filesystem = self._filesystem_for_path(hive_path)
        if filesystem is None:
            log.warning(
                "NTUSER: user=%s no NTFS filesystem found for path=%s elapsed=%.3fs",
                user_label,
                hive_path,
                time.perf_counter() - started,
            )
            return False

        internal_path = _internal_ntfs_path(hive_path)
        try:
            file_object = filesystem.open(path=internal_path)
            data = self._read_tsk_file(file_object)
            if data:
                size = data.getbuffer().nbytes
                log.info(
                    "NTUSER: user=%s acquired method=pytsk3-direct path=%s bytes=%d elapsed=%.3fs",
                    user_label,
                    internal_path,
                    size,
                    time.perf_counter() - started,
                )
                return data
            log.debug(
                "NTUSER: user=%s pytsk3 direct open returned no data path=%s",
                user_label,
                internal_path,
            )
        except Exception as exc:
            log.debug(
                "NTUSER: user=%s direct pytsk3 open failed path=%s error=%s",
                user_label,
                internal_path,
                exc,
            )

        # Compatibility fallback for filesystems/path spellings where TSK's
        # direct open fails.  This still reuses the cached filesystem and scans
        # only the one user directory rather than traversing the volume.
        parent = ntpath.dirname(hive_path)
        parent_internal = _internal_ntfs_path(parent)
        log.info(
            "NTUSER: user=%s trying directory-scan fallback path=%s",
            user_label,
            parent_internal,
        )
        try:
            directory = filesystem.open_dir(path=parent_internal)
            data = directoryRecurse(directory, [], user_label)
            if data:
                log.info(
                    "NTUSER: user=%s acquired method=pytsk3-directory bytes=%d elapsed=%.3fs",
                    user_label,
                    data.getbuffer().nbytes,
                    time.perf_counter() - started,
                )
                return data
            log.warning(
                "NTUSER: user=%s directory-scan fallback did not find a readable NTUSER.DAT elapsed=%.3fs",
                user_label,
                time.perf_counter() - started,
            )
            return False
        except Exception as exc:
            log.warning(
                "NTUSER: user=%s unable to read NTUSER.DAT path=%s error=%s elapsed=%.3fs",
                user_label,
                hive_path,
                exc,
                time.perf_counter() - started,
            )
            return False

    def close(self):
        # pytsk3 objects are normally released by refcount/GC.  Drop the cached
        # references explicitly at the end of Live Mode so raw handles can be
        # released promptly.
        self._filesystems.clear()
        self._images.clear()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


def live_hive(user, profile_path, reader: LiveHiveReader | None = None):
    """Compatibility wrapper for callers that provide a user profile path."""
    profile_path = str(profile_path or "")
    if not _windows_drive(profile_path):
        system_drive = os.path.expandvars("%SystemDrive%")
        if system_drive and system_drive != "%SystemDrive%":
            profile_path = ntpath.join(system_drive, profile_path.lstrip("\\/"))
    hive_path = ntpath.join(profile_path, "NTUSER.DAT")

    if reader is not None:
        return reader.read_hive(hive_path, user=user)
    with LiveHiveReader() as live_reader:
        return live_reader.read_hive(hive_path, user=user)
