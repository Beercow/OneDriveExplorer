from __future__ import annotations

import ctypes
import logging
import os
import ntpath
import re
import time
from dataclasses import dataclass
from typing import Any, Callable

from Registry import Registry

from ode.helpers.mft import LiveHiveReader
from ode.services.live_registry import LiveRegistryResolver
from ode.utils import has_settings


SETTINGS_DIR_RE = re.compile(r"\\settings\\(?P<account>Personal|Business[0-9])$")
LISTSYNC_SETTINGS_DIR_RE = re.compile(r"\\ListSync\\(.*?)\\settings$")
log = logging.getLogger(__name__)


LOGS_DIR_RE = re.compile(r"\\(?P<logs>logs)$")


@dataclass(frozen=True)
class LiveProfile:
    user: str
    path: str
    profile: dict[str, Any]
    registry_hive: Any = False
    recycle_bin: Any = False


def is_user_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class ProfileService:
    """Discover OneDrive profile components without depending on CLI or GUI code."""

    def build(self, profile_path: str) -> dict[str, Any]:
        """Discover profile components without enumerating large data folders.

        ``os.walk`` lists every file in every directory it visits.  In Live
        Mode that meant merely discovering the ``logs`` directory could enumerate
        tens of thousands of ODL files.  This directory-only scan classifies a
        directory *before* descending into it and prunes settings/ListSync/logs
        once they are found.
        """
        profile: dict[str, Any] = {}
        root = os.path.normpath(profile_path)
        if not os.path.isdir(root):
            return profile

        pending = [root]
        while pending:
            current = pending.pop()
            try:
                entries = os.scandir(current)
            except OSError:
                continue

            with entries:
                for entry in entries:
                    try:
                        if not entry.is_dir(follow_symlinks=False):
                            continue
                    except OSError:
                        continue

                    path = entry.path
                    match_path = path.replace("/", "\\")
                    settings_find = SETTINGS_DIR_RE.findall(match_path)
                    listsync_find = LISTSYNC_SETTINGS_DIR_RE.findall(match_path)
                    logs_find = LOGS_DIR_RE.findall(match_path)

                    if settings_find:
                        profile.setdefault(settings_find[0], {})
                        profile[settings_find[0]]["settings"] = path
                        continue

                    if listsync_find:
                        profile.setdefault(listsync_find[0], {})
                        profile[listsync_find[0]]["listsync"] = path
                        continue

                    if logs_find:
                        profile.setdefault(logs_find[0], [])
                        profile[logs_find[0]].append(path)
                        continue

                    pending.append(path)

        return profile

    def resolve_registry_hive(
        self,
        hive: Any,
        status: Callable[[str], None] | None = None,
    ) -> Any:
        if not hive:
            return hive
        if hasattr(hive, "open"):
            return hive

        try:
            Registry.Registry(hive)
            log.info("NTUSER: supplied registry hive opened directly path=%s", hive)
            return hive
        except Exception as exc:
            log.debug(
                "NTUSER: supplied hive could not be opened directly path=%s error=%s; trying live acquisition",
                hive,
                exc,
            )

        try:
            hive_path = os.fspath(hive)
            key = ntpath.basename(ntpath.dirname(hive_path)) or "user"
            if status:
                status(f"Reading {key}'s NTUSER.DAT. Please wait....")
            started = time.perf_counter()
            log.info("NTUSER: resolving supplied hive path=%s user=%s", hive_path, key)
            with LiveHiveReader() as reader:
                resolved = reader.read_hive(hive_path, user=key)
            if resolved:
                log.info(
                    "NTUSER: supplied hive acquisition succeeded user=%s elapsed=%.3fs",
                    key,
                    time.perf_counter() - started,
                )
                return resolved
            log.warning(
                "NTUSER: supplied hive acquisition failed user=%s; keeping original path=%s elapsed=%.3fs",
                key,
                hive,
                time.perf_counter() - started,
            )
            return hive
        except Exception as exc:
            log.warning("NTUSER: error resolving supplied hive %s: %s", hive, exc)
            return hive

    def discover_live(
        self,
        base_path: str | None = None,
        resolve_hives: bool = True,
        status: Callable[[str], None] | None = None,
    ) -> list[LiveProfile]:
        users_folder = base_path or os.path.expandvars("%SystemDrive%\\Users\\")
        recycle_folder = os.path.expandvars("%SystemDrive%\\$Recycle.Bin\\")
        recycle_bin = recycle_folder if os.path.exists(recycle_folder) else False

        profiles: list[LiveProfile] = []
        if not os.path.isdir(users_folder):
            return profiles

        try:
            user_names = [
                entry.name
                for entry in os.scandir(users_folder)
                if entry.is_dir(follow_symlinks=False)
            ]
        except OSError:
            return profiles

        can_resolve_hives = bool(resolve_hives and is_user_admin())
        hive_reader = LiveHiveReader() if can_resolve_hives else None
        live_registry = LiveRegistryResolver() if resolve_hives else None
        discovery_started = time.perf_counter()
        log.info(
            "NTUSER: Live Mode registry discovery started users_root=%s users=%d resolve_hives=%s elevated=%s",
            users_folder,
            len(user_names),
            bool(resolve_hives),
            can_resolve_hives,
        )
        if resolve_hives and not can_resolve_hives:
            log.warning(
                "NTUSER: Live Mode is not elevated; unloaded NTUSER.DAT hives cannot use raw NTFS fallback"
            )
        try:
            for user in user_names:
                user_started = time.perf_counter()
                user_folder = os.path.join(users_folder, user)
                one_drive_path = os.path.join(
                    user_folder,
                    "AppData\\Local\\Microsoft\\OneDrive",
                )
                profile_started = time.perf_counter()
                profile = self.build(one_drive_path)
                log.debug(
                    "Live profile discovery for %s completed in %.3fs",
                    user,
                    time.perf_counter() - profile_started,
                )
                hive = False

                if resolve_hives and has_settings(profile):
                    registry_started = time.perf_counter()
                    log.info(
                        "NTUSER: user=%s registry resolution started profile=%s",
                        user,
                        user_folder,
                    )
                    # Fast path: if Windows already has this user's hive mounted,
                    # consume the few OneDrive registry branches directly from
                    # HKEY_USERS.  This avoids copying/reparsing all of NTUSER.DAT.
                    try:
                        hive = live_registry.for_profile(user_folder) if live_registry else None
                    except Exception as exc:
                        log.warning(
                            "NTUSER: user=%s HKEY_USERS lookup raised %s; falling back when possible",
                            user,
                            exc,
                        )
                        hive = None

                    if hive:
                        if status:
                            status(f"Reading {user}'s live OneDrive registry. Please wait....")
                        log.info(
                            "NTUSER: user=%s source=HKEY_USERS sid=%s; NTUSER.DAT read skipped elapsed=%.3fs",
                            user,
                            getattr(hive, "sid", "unknown"),
                            time.perf_counter() - registry_started,
                        )
                    elif can_resolve_hives:
                        hive_path = os.path.join(user_folder, "NTUSER.DAT")
                        if status:
                            status(f"Reading {user}'s NTUSER.DAT fallback. Please wait....")
                        log.info(
                            "NTUSER: user=%s mounted hive unavailable; fallback path=%s",
                            user,
                            hive_path,
                        )
                        try:
                            hive = hive_reader.read_hive(hive_path, user=user)
                        except Exception as exc:
                            log.exception(
                                "NTUSER: user=%s unexpected fallback acquisition error path=%s: %s",
                                user,
                                hive_path,
                                exc,
                            )
                            hive = False
                        if hive:
                            try:
                                hive_size = hive.getbuffer().nbytes
                            except Exception:
                                hive_size = "unknown"
                            log.info(
                                "NTUSER: user=%s source=NTUSER.DAT bytes=%s elapsed=%.3fs",
                                user,
                                hive_size,
                                time.perf_counter() - registry_started,
                            )
                        else:
                            log.warning(
                                "NTUSER: user=%s NTUSER.DAT fallback failed elapsed=%.3fs",
                                user,
                                time.perf_counter() - registry_started,
                            )
                    else:
                        log.warning(
                            "NTUSER: user=%s mounted hive unavailable and raw NTUSER.DAT fallback is disabled because ODE is not elevated",
                            user,
                        )
                elif resolve_hives:
                    log.debug(
                        "NTUSER: user=%s skipped registry resolution because no OneDrive settings were discovered",
                        user,
                    )

                log.debug(
                    "Live discovery for %s completed in %.3fs",
                    user,
                    time.perf_counter() - user_started,
                )
                profiles.append(
                    LiveProfile(
                        user=user,
                        path=one_drive_path,
                        profile=profile,
                        registry_hive=hive,
                        recycle_bin=recycle_bin,
                    )
                )
        finally:
            if hive_reader is not None:
                hive_reader.close()

        log.info(
            "NTUSER: Live Mode registry discovery completed users=%d elapsed=%.3fs",
            len(profiles),
            time.perf_counter() - discovery_started,
        )
        return profiles
