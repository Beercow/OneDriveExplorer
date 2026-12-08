"""Correlation helpers for unified OneDriveExplorer search.

The GUI search view always navigates with the real OneDrive Treeview item id.
Auxiliary datasets such as FileUsageSync and thumbnails therefore need to be
correlated back to a OneDrive item before they are emitted as search results.
This module contains the data-only part of that correlation so it can be tested
without Tk.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping


_IDENTIFIER_FIELDS = {
    "resourceid",
    "resourceid_base",
    "etag",
}

_AUX_IDENTIFIER_HINTS = (
    "resourceid",
    "driveitemid",
    "listitemuniqueid",
    "filesystemid",
    "uniqueid",
    "itemid",
    "localid",
    "etag",
    "ctag",
)

_NAME_HINTS = (
    "filename",
    "file.name",
    "itemname",
)

_PATH_HINTS = (
    "path",
    "url",
    "weburl",
    "serverrelativeurl",
)


def _clean(value: Any) -> str:
    if value is None:
        return ""
    try:
        # Avoid importing pandas just to detect NaN/NA.  NaN is the one value
        # that is not equal to itself.
        if value != value:
            return ""
    except Exception:
        pass
    return str(value).strip().strip("\"'").casefold()


def _strip_guid_braces(value: str) -> str:
    value = value.strip()
    if value.startswith("{") and value.endswith("}"):
        value = value[1:-1]
    return value


def identifier_variants(value: Any) -> set[str]:
    """Return safe comparison variants for OneDrive/SharePoint identifiers."""
    value = _strip_guid_braces(_clean(value))
    if not value:
        return set()

    variants = {value}

    # resourceID values commonly have a ``+`` suffix while ListSync thumbnail
    # metadata exposes the base list item GUID separately.
    if "+" in value:
        variants.add(_strip_guid_braces(value.split("+", 1)[0]))

    # eTag/cTag-like values may wrap a GUID and append a version.  Keeping the
    # full token while also indexing the GUID gives us a reliable bridge to
    # listItemUniqueId without throwing away exact matching.
    comma_head = value.split(",", 1)[0].strip().strip('"')
    comma_head = _strip_guid_braces(comma_head)
    if comma_head:
        variants.add(comma_head)

    return {variant for variant in variants if variant}


def normalize_name(value: Any) -> str:
    value = _clean(value).replace("/", "\\")
    return value.rsplit("\\", 1)[-1]


def normalize_path(value: Any) -> str:
    value = _clean(value).replace("/", "\\")
    while "\\\\" in value:
        value = value.replace("\\\\", "\\")
    return value.rstrip("\\")


def metadata_from_values(values: Iterable[Any], text: str = "") -> dict[str, str]:
    metadata: dict[str, str] = {}
    for value in values:
        if not isinstance(value, str) or ":" not in value:
            continue
        key, raw = value.split(":", 1)
        key = key.strip().casefold()
        if key:
            metadata[key] = raw.strip()

    if "name" not in metadata and text:
        metadata["name"] = text.strip()
    return metadata


@dataclass(frozen=True)
class SearchTarget:
    iid: str
    values: tuple[Any, ...]
    image_key: str
    folder: bool = True
    folder_shared: str = ""
    tags: str = ""
    text: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)


class SearchTargetIndex:
    """Index OneDrive tree items for auxiliary-dataset correlation."""

    def __init__(self) -> None:
        self.targets: dict[str, SearchTarget] = {}
        self.by_identifier: defaultdict[str, set[str]] = defaultdict(set)
        self.by_name: defaultdict[str, set[str]] = defaultdict(set)
        self.by_path: defaultdict[str, set[str]] = defaultdict(set)

    def add(self, target: SearchTarget) -> None:
        self.targets[target.iid] = target
        metadata = dict(target.metadata)

        for field_name in _IDENTIFIER_FIELDS:
            if field_name not in metadata:
                continue
            for variant in identifier_variants(metadata[field_name]):
                self.by_identifier[variant].add(target.iid)

        name = normalize_name(metadata.get("name", target.text))
        if name:
            self.by_name[name].add(target.iid)

        path = normalize_path(metadata.get("path", ""))
        if path:
            self.by_path[path].add(target.iid)
            if name:
                self.by_path[normalize_path(f"{path}\\{name}")].add(target.iid)

        for key in ("weburl", "remotepath"):
            remote = normalize_path(metadata.get(key, ""))
            if remote:
                self.by_path[remote].add(target.iid)

    def _identifier_matches(self, row: Mapping[str, Any]) -> set[str]:
        matches: set[str] = set()
        for key, value in row.items():
            normalized_key = str(key).casefold().replace("_", "")
            if not any(hint.replace("_", "") in normalized_key for hint in _AUX_IDENTIFIER_HINTS):
                continue
            for variant in identifier_variants(value):
                matches.update(self.by_identifier.get(variant, ()))
        return matches

    def _path_matches(self, row: Mapping[str, Any]) -> set[str]:
        matches: set[str] = set()
        for key, value in row.items():
            normalized_key = str(key).casefold()
            if not any(hint in normalized_key for hint in _PATH_HINTS):
                continue
            path = normalize_path(value)
            if not path:
                continue
            matches.update(self.by_path.get(path, ()))
        return matches

    def _name_matches(self, row: Mapping[str, Any]) -> set[str]:
        matches: set[str] = set()
        for key, value in row.items():
            normalized_key = str(key).casefold()
            if normalized_key == "name" or any(hint in normalized_key for hint in _NAME_HINTS):
                name = normalize_name(value)
                if name:
                    matches.update(self.by_name.get(name, ()))
        return matches

    def resolve_row(self, row: Mapping[str, Any]) -> list[SearchTarget]:
        """Resolve an auxiliary row to OneDrive targets, strongest evidence first."""
        matches = self._identifier_matches(row)
        if not matches:
            matches = self._path_matches(row)
        if not matches:
            matches = self._name_matches(row)

        return [self.targets[iid] for iid in matches if iid in self.targets]
