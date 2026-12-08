# OneDriveExplorer
# Copyright (C) 2025
#
# Partial dissect.cstruct recovery helpers for ODL parameter payloads.

from dataclasses import dataclass
import io
from typing import Any


@dataclass(frozen=True)
class PartialStructureResult:
    """Successfully decoded prefix of a structure that ended at EOF."""

    values: dict[str, Any]
    failed_field: str | None
    failure_offset: int
    bytes_consumed: int
    bytes_available: int
    raw_remainder: bytes

    @property
    def recovered_field_count(self) -> int:
        return len(self.values)

    @property
    def raw_remainder_len(self) -> int:
        return len(self.raw_remainder)


def _result(values, field_name, offset, stream, data):
    return PartialStructureResult(
        values=dict(values),
        failed_field=field_name,
        failure_offset=max(0, offset),
        bytes_consumed=min(len(data), max(0, stream.tell())),
        bytes_available=len(data),
        raw_remainder=data[max(0, offset):],
    )


def _field_name(field) -> str:
    """Return a useful field name across dissect.cstruct 3.x and 4.x."""

    name = getattr(field, "_name", None) or getattr(field, "name", None)
    if name:
        return str(name)

    field_type = getattr(field, "type", None)
    return str(
        getattr(field_type, "__name__", None)
        or getattr(field_type, "name", None)
        or "<anonymous>"
    )


def _recover_v4(structure, data: bytes) -> PartialStructureResult:
    """Recover a prefix using dissect.cstruct 4.x structure internals."""

    stream = io.BytesIO(data)
    struct_start = stream.tell()
    endian = structure.__cs__.endian
    result: dict[str, Any] = {}
    bit_buffer = None

    for field in structure.__fields__:
        offset = stream.tell()

        if field.offset is not None and offset != struct_start + field.offset:
            offset = struct_start + field.offset
            stream.seek(offset)

        if structure.__align__ and field.offset is None:
            offset += -offset & (field.alignment - 1)
            stream.seek(offset)

        field_name = _field_name(field)

        try:
            if field.bits:
                if bit_buffer is None:
                    from dissect.cstruct.bitbuffer import BitBuffer

                    bit_buffer = BitBuffer(stream, endian=endian)

                from dissect.cstruct.types.enum import EnumMetaType

                if isinstance(field.type, EnumMetaType):
                    value = field.type(bit_buffer.read(field.type.__type__, field.bits))
                else:
                    value = bit_buffer.read(field.type, field.bits)
            else:
                if bit_buffer is not None:
                    bit_buffer.reset()
                value = field.type._read(stream, context=result, endian=endian)
        except EOFError:
            failure_offset = max(0, offset - struct_start)
            return PartialStructureResult(
                values=dict(result),
                failed_field=field_name,
                failure_offset=failure_offset,
                bytes_consumed=min(len(data), max(0, stream.tell() - struct_start)),
                bytes_available=len(data),
                raw_remainder=data[failure_offset:],
            )

        result[field_name] = value

    return PartialStructureResult(
        values=dict(result),
        failed_field=None,
        failure_offset=max(0, stream.tell() - struct_start),
        bytes_consumed=min(len(data), max(0, stream.tell() - struct_start)),
        bytes_available=len(data),
        raw_remainder=b'',
    )


def _recover_v3(structure, data: bytes) -> PartialStructureResult:
    """Recover a prefix using dissect.cstruct 3.x structure internals.

    OneDriveExplorer currently supports installations where cstruct structures
    are ``Structure`` instances with ``fields``/``cstruct`` attributes and
    parsed values are exposed through ``Instance._values``.  This mirrors the
    3.x ``Structure._read`` loop instead of using the incompatible 4.x class
    attributes.
    """

    stream = io.BytesIO(data)
    struct_start = stream.tell()
    endian = structure.cstruct.endian
    result: dict[str, Any] = {}
    bit_buffer = None

    for field in structure.fields:
        offset = stream.tell()
        field_type = structure.cstruct.resolve(field.type)
        field_name = _field_name(field)

        # Match dissect.cstruct 3.x exactly: the legacy implementation tests
        # truthiness here, so an offset of zero does not trigger a seek.
        if field.offset and offset != struct_start + field.offset:
            offset = struct_start + field.offset
            stream.seek(offset)

        if structure.align and field.offset is None:
            offset += -offset & (field.alignment - 1)
            stream.seek(offset)

        try:
            if field.bits:
                if bit_buffer is None:
                    from dissect.cstruct.bitbuffer import BitBuffer

                    bit_buffer = BitBuffer(stream, endian)

                # Avoid depending on a specific Enum import path.  In cstruct
                # 3.x Enum instances expose ``type`` and are callable; normal
                # primitive bit-field types do not expose that combination.
                enum_base = getattr(field_type, "type", None)
                if enum_base is not None and field_type.__class__.__name__ == "Enum":
                    value = field_type(bit_buffer.read(enum_base, field.bits))
                else:
                    value = bit_buffer.read(field_type, field.bits)
            else:
                if bit_buffer is not None:
                    bit_buffer.reset()
                value = field_type._read(stream, result)
        except EOFError:
            failure_offset = max(0, offset - struct_start)
            return PartialStructureResult(
                values=dict(result),
                failed_field=field_name,
                failure_offset=failure_offset,
                bytes_consumed=min(len(data), max(0, stream.tell() - struct_start)),
                bytes_available=len(data),
                raw_remainder=data[failure_offset:],
            )

        # Anonymous nested structures are folded into the parent result by
        # dissect.cstruct 3.x.  Preserve that behavior in recovery mode.
        if getattr(field_type, "anonymous", False) and hasattr(value, "_values"):
            result.update(value._values)
        elif getattr(field, "name", None):
            result[field.name] = value

    return PartialStructureResult(
        values=dict(result),
        failed_field=None,
        failure_offset=max(0, stream.tell() - struct_start),
        bytes_consumed=min(len(data), max(0, stream.tell() - struct_start)),
        bytes_available=len(data),
        raw_remainder=b'',
    )


def recover_structure_prefix(structure, data: bytes) -> PartialStructureResult:
    """Recover complete fields decoded before an ``EOFError``.

    ``dissect.cstruct`` 4.0 substantially changed its structure API.  ODE can
    encounter both the legacy 3.x API (``structure.fields``,
    ``structure.cstruct`` and ``Instance._values``) and the newer 4.x API
    (``__fields__``/``__cs__``).  Detect the API at runtime and mirror the
    matching library read loop.

    This helper is intentionally only used after the normal cstruct parser has
    already raised ``EOFError``; successful records remain on the normal fast
    path.
    """

    if hasattr(structure, "__fields__") and hasattr(structure, "__cs__"):
        return _recover_v4(structure, data)

    if hasattr(structure, "fields") and hasattr(structure, "cstruct"):
        return _recover_v3(structure, data)

    raise TypeError(
        "Unsupported dissect.cstruct structure API: "
        f"{type(structure).__module__}.{type(structure).__name__}"
    )
