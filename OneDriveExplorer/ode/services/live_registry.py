from __future__ import annotations

import logging
import ntpath
import os
from dataclasses import dataclass
from typing import Any

try:  # pragma: no cover - unavailable on non-Windows test hosts
    import winreg  # type: ignore
except ImportError:  # pragma: no cover
    winreg = None  # type: ignore


log = logging.getLogger(__name__)
PROFILE_LIST = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList"


def _norm_profile(path: str) -> str:
    value = os.path.expandvars(str(path or "")).replace("/", "\\")
    return ntpath.normcase(ntpath.normpath(value.rstrip("\\/")))


@dataclass(frozen=True)
class LiveRegistryValue:
    _name: str
    _value: Any

    def name(self) -> str:
        return self._name

    def value(self) -> Any:
        return self._value


@dataclass(frozen=True)
class LiveRegistryKey:
    _name: str
    _values: tuple[LiveRegistryValue, ...] = ()
    _subkeys: tuple["LiveRegistryKey", ...] = ()

    def name(self) -> str:
        return self._name

    def values(self) -> list[LiveRegistryValue]:
        return list(self._values)

    def subkeys(self) -> list["LiveRegistryKey"]:
        return list(self._subkeys)


class LiveRegistryHive:
    """Small read-only adapter over an already-mounted ``HKEY_USERS`` hive.

    It intentionally exposes the tiny subset of the python-registry ``Key``
    API used by OneDriveExplorer (``open()``, ``subkeys()``, ``values()``,
    ``name()``, ``value()``).  This lets Live Mode consume OneDrive registry
    metadata without copying and reparsing the complete NTUSER.DAT file.
    """

    source = "HKEY_USERS"

    def __init__(self, sid: str, registry_module=None):
        self.sid = sid
        self._winreg = registry_module or winreg
        if self._winreg is None:
            raise RuntimeError("winreg is unavailable")
        self._cache: dict[str, LiveRegistryKey] = {}

    @staticmethod
    def _depth_for(path: str) -> int:
        lowered = path.rstrip("\\").lower()
        if lowered.endswith(r"software\microsoft\onedrive\accounts"):
            return 2
        return 1

    def _snapshot(self, key_handle, name: str, depth: int) -> LiveRegistryKey:
        values: list[LiveRegistryValue] = []
        index = 0
        while True:
            try:
                value_name, value, _kind = self._winreg.EnumValue(key_handle, index)
            except OSError:
                break
            values.append(LiveRegistryValue(value_name, value))
            index += 1

        subkeys: list[LiveRegistryKey] = []
        if depth > 0:
            index = 0
            while True:
                try:
                    child_name = self._winreg.EnumKey(key_handle, index)
                except OSError:
                    break
                index += 1
                try:
                    with self._winreg.OpenKey(key_handle, child_name) as child:
                        subkeys.append(self._snapshot(child, child_name, depth - 1))
                except OSError:
                    continue

        return LiveRegistryKey(name, tuple(values), tuple(subkeys))

    def open(self, path: str) -> LiveRegistryKey:
        normalized = path.strip("\\")
        cached = self._cache.get(normalized.lower())
        if cached is not None:
            return cached

        full_path = f"{self.sid}\\{normalized}" if normalized else self.sid
        with self._winreg.OpenKey(self._winreg.HKEY_USERS, full_path) as handle:
            key = self._snapshot(handle, ntpath.basename(normalized), self._depth_for(normalized))
        self._cache[normalized.lower()] = key
        return key


class LiveRegistryResolver:
    """Resolve Windows profile directories to already-mounted user hives."""

    def __init__(self, registry_module=None):
        self._winreg = registry_module or winreg
        self._profile_to_sid: dict[str, str] | None = None

    def _build_profile_map(self) -> dict[str, str]:
        if self._profile_to_sid is not None:
            log.debug(
                "NTUSER: reusing mounted-hive profile map (%d profile(s))",
                len(self._profile_to_sid),
            )
            return self._profile_to_sid

        result: dict[str, str] = {}
        wr = self._winreg
        if wr is None:
            log.debug("NTUSER: winreg unavailable; HKEY_USERS fast path disabled")
            self._profile_to_sid = result
            return result

        log.debug("NTUSER: building ProfileList -> HKEY_USERS map")
        try:
            with wr.OpenKey(wr.HKEY_LOCAL_MACHINE, PROFILE_LIST) as profile_list:
                index = 0
                while True:
                    try:
                        sid = wr.EnumKey(profile_list, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        with wr.OpenKey(profile_list, sid) as sid_key:
                            profile_path, _kind = wr.QueryValueEx(sid_key, "ProfileImagePath")
                        normalized = _norm_profile(profile_path)
                        if not normalized:
                            log.debug("NTUSER: SID %s has no usable ProfileImagePath", sid)
                            continue
                        # Only return hives which are actually mounted.  An
                        # unloaded profile falls back to NTUSER.DAT/pytsk3.
                        with wr.OpenKey(wr.HKEY_USERS, sid):
                            pass
                        result[normalized] = sid
                        log.debug(
                            "NTUSER: mounted hive found profile=%s sid=%s",
                            profile_path,
                            sid,
                        )
                    except OSError as exc:
                        log.debug(
                            "NTUSER: profile SID %s is not available under HKEY_USERS: %s",
                            sid,
                            exc,
                        )
                        continue
        except OSError as exc:
            log.warning("NTUSER: unable to enumerate Windows ProfileList: %s", exc)

        self._profile_to_sid = result
        log.debug("NTUSER: mounted-hive profile map contains %d profile(s)", len(result))
        return result

    def for_profile(self, profile_path: str) -> LiveRegistryHive | None:
        normalized = _norm_profile(profile_path)
        sid = self._build_profile_map().get(normalized)
        if not sid:
            log.debug(
                "NTUSER: no mounted HKEY_USERS hive matched profile=%s normalized=%s",
                profile_path,
                normalized,
            )
            return None
        try:
            hive = LiveRegistryHive(sid, registry_module=self._winreg)
            log.debug(
                "NTUSER: resolved profile=%s to mounted HKEY_USERS sid=%s",
                profile_path,
                sid,
            )
            return hive
        except (OSError, RuntimeError) as exc:
            log.warning(
                "NTUSER: unable to create HKEY_USERS adapter profile=%s sid=%s: %s",
                profile_path,
                sid,
                exc,
            )
            return None
