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
# Based off of Yogesh Khatri, @SwiftForensics https://github.com/ydkhatri/OneDrive/blob/main/odl.py
#

import os
import io
import zlib
import re
import string
import datetime
import base64
import json
from ruamel.yaml import YAML
from cerberus import Validator
import pandas as pd
from ode.utils import progress_gui, progress, schema
from dissect import cstruct
from ode.pathutils import windows_name, windows_parent_name
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
import logging
import ctypes
import concurrent.futures
from ode.odl_concurrency import choose_odl_concurrency
from ode.parsers.odl_recovery import recover_structure_prefix
import multiprocessing
import uuid
from contextlib import contextmanager
from functools import lru_cache

kernel32 = ctypes.windll.kernel32
kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)

log = logging.getLogger(__name__)

printable_chars_for_re = string.printable.replace('\\', '\\\\').replace('[', '\\[').replace(']', '\\]')
ascii_chars_re = re.compile(f'[{printable_chars_for_re}]' + '{4,}')
cparser = ''
# Optional lookup of event identifiers to already-registered CStruct names.
# Entries are keyed by (provider_guid, event_id); collisions remain unresolved.
event_schema_index = {}
_loaded_cstruct_dir = None
_loaded_cstruct_df = None
_worker_cstruct_definitions = ()

# UnObfuscation code
dkey_list = {}
key_type = ''
utf_type = 'utf16'

headers = '''

typedef struct _Odl_header{
    uint64    signature;  // 0x44454e4f47464245 EBFGONED
    uint32    odl_version;
} Odl_header;

typedef struct _Odl_header_V1{
    uint32    unk1;
    uint64    unk2;
    uint32    unk3;
    char      one_drive_version[0x44];
} Odl_header_V1;

typedef struct _Odl_header_V2_3{
    uint32    unk1;
    uint64    unk2;
    uint32    unk3;
    char      one_drive_version[0x40];
    char      windows_version[0x40];
    char      reserved[0x64];
} Odl_header_V2_3;

typedef struct _Data_block_V2{
    uint32     signature;  // CCDDEEFF
    uint16    context_data_len;
    uint16    unknown_flag;
    uint64     timestamp;
    uint32     unk1;
    uint32     unk2;
    uint128    guid;
    uint32     unk3;
    uint32     unk4;
    uint32     data_len;
    uint32     unk5;
    // followed by Data
} Data_block_V2;

typedef struct _Data_block_V3{
    uint32    signature;  // CCDDEEFF
    uint16    context_data_len;
    uint16    unknown_flag;
    uint64    timestamp;
    uint32    unk1;
    uint32    unk2;
    uint32    data_len;
    uint32    unk3;
    char      context_data[context_data_len];
    // followed by Data
} Data_block_V3;

typedef struct _Data_v2{
    uint32    code_file_name_len;
    char      code_file_name[code_file_name_len];
    uint32    source_code_line_number;
    uint32    code_function_name_len;
    char      code_function_name[code_function_name_len];
} Data_v2;

typedef struct _Data_v3{
    uint128    guid;
    uint32     event_ID;
    uint32     unk2;
    uint32     code_file_name_len;
    char       code_file_name[code_file_name_len];
    uint32     source_code_line_number;
    uint32     code_function_name_len;
    char       code_function_name[code_function_name_len];
} Data_v3;

'''


def load_cparser(cstructs_dir=False, clist=False, force=False):
    global cparser, event_schema_index, _loaded_cstruct_dir
    global _loaded_cstruct_df, _worker_cstruct_definitions

    if not cstructs_dir:
        cstructs_dir = f'{os.getcwd()}\\cstructs'
    resolved_dir = os.path.abspath(cstructs_dir)

    # The GUI/CLI load the ODL CStruct set during application startup.  Reuse
    # that in-process parser state rather than reparsing YAML when another
    # service asks for the same directory later.  ``force`` is reserved for
    # the post-sync reload path where the files may have changed on disk.
    if (
        not clist
        and not force
        and _loaded_cstruct_dir == resolved_dir
        and _loaded_cstruct_df is not None
        and hasattr(cparser, 'Odl_header')
    ):
        log.debug("Reusing already-loaded ODL cstructs from %s", resolved_dir)
        return _loaded_cstruct_df

    event_schema_index = {}
    _resolve_structure.cache_clear()
    cparser = cstruct.cstruct()
    cparser.load(headers)
    yaml = YAML()
    v = Validator()

    if not clist:
        _loaded_cstruct_dir = resolved_dir
        log.info(f"Loading ODL cstructs from {cstructs_dir}")

    li = []
    id = []
    worker_definitions = []

    try:
        for file in os.listdir(cstructs_dir):
            if file.startswith('!'):
                continue
            try:
                if not file.endswith('cstruct'):
                    continue
                with open(os.path.join(cstructs_dir, file)) as f:
                    data = yaml.load(f.read())
                    if clist:
                        list_cstruct(file, data, v, id)
                    else:
                        if not v.validate(data, schema.cstruct):
                            log.error(f'{file} is not valid. {v.errors}')
                            continue
                        if data['Id'] in id:
                            log.error(f'Id is not unique. {file} will not load.')
                            continue
                        else:
                            id.append(data['Id'])

                        for x in data['Functions']:
                            if x.get('Event_ID') is not None:
                                name = f"{data['Code_File'].lower().split('.')[0]}_{x['Event_ID']}_{x['Function'].split('::')[-1].replace('~', '_').replace(' ()', '_').lower()}"
                                definition = x['Structure'] % (name, x['Description'], name)
                                cparser.load(definition)
                                # Keep the exact successfully-loaded definition.
                                # Windows process-pool workers cannot share the
                                # live ``cparser`` object, but they can rebuild
                                # it from this already-validated in-memory
                                # snapshot without reopening/parsing YAML files.
                                worker_definitions.append(definition)

                        df = pd.json_normalize(data)

                if not clist:
                    li.append(df)

            except Exception as ex:
                log.warning(f'Something went wrong loading {file}: {ex}')
                continue

    except Exception as e:
        log.warning(f'{e}. Not needed but, to map ODL events, sync with GitHub to get cstruct files.')

    if not clist:
        try:
            df = pd.concat(li, ignore_index=True, axis=0)
        except Exception:
            df = pd.DataFrame()
        _loaded_cstruct_df = df
        _worker_cstruct_definitions = tuple(worker_definitions)
        log.info(
            "Loading ODL cstructs complete. Cached %d compiled definitions for worker reuse.",
            len(_worker_cstruct_definitions),
        )
        return df


def list_cstruct(file, data, v, id):
    if not v.validate(data, schema.cstruct):
        print(f'\033[1;31m{file} is not valid. {v.errors}\033[1;0m\n')
        return
    if data['Id'] in id:
        print(f'\033[1;31mId is not unique. {file} will not load.\033[1;0m\n')
        return
    else:
        id.append(data['Id'])
    print(f"\033[1;33mODL cstruct: {data['Code_File']}\033[1;0m")
    print(f"\033[1;37m             Description: {data['Description']}\033[1;0m\n")


def ReadUnixMsTime(unix_time_ms):  # Unix millisecond timestamp
    '''Returns datetime object, or empty string upon error'''
    if unix_time_ms not in (0, None, ''):
        try:
            if isinstance(unix_time_ms, str):
                unix_time_ms = float(unix_time_ms)
            return datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=unix_time_ms/1000)
        except (ValueError, OverflowError, TypeError) as ex:
            log.error(f'ReadUnixMsTime() Failed to convert timestamp from value {unix_time_ms} Error was: {ex}')
            pass
    return ''


def guess_encoding(obfuscation_map_path):
    '''Returns either UTF8 or UTF16LE after checking the file'''
    encoding = 'utf-16le'  # on windows this is the default
    with open(obfuscation_map_path, 'rb') as f:
        data = f.read(4)
        if len(data) == 4:
            if data[1] == 0 and data[3] == 0 and data[0] != 0 and data[2] != 0:
                pass  # confirmed utf-16le
            else:
                encoding = 'utf8'
    return encoding


@lru_cache(maxsize=32768)
def decrypt(cipher_text):
    '''cipher_text is expected to be base64 encoded'''
    global dkey_list
    global utf_type

    if not dkey_list:
        return ''
    if len(cipher_text) < 22:
        return ''  # invalid or it was not encrypted!
    # add proper base64 padding
    remainder = len(cipher_text) % 4
    if remainder == 1:
        return ''  # invalid b64 or it was not encrypted!
    elif remainder in (2, 3):
        cipher_text += "=" * (4 - remainder)
    try:
        cipher_text = cipher_text.replace('_', '/').replace('-', '+')
        cipher_text = base64.b64decode(cipher_text)
    except Exception:
        return ''

    if len(cipher_text) % 16 != 0:
        return ''  # invalid b64 or it was not encrypted!

    for key, values in dkey_list.items():
        global key_type
        key_type = key
        for value in values:
            try:
                cipher = AES.new(value, AES.MODE_CBC, iv=b'\0'*16)
                raw = cipher.decrypt(cipher_text)
            except ValueError as ex:
                # log.error(f'Exception while decrypting data {str(ex)}')
                return ''
            try:
                plain_text = unpad(raw, 16)
            except Exception as ex:  # possible fix to change value
                # print("Error in unpad!", str(ex), raw)
                continue
            try:
                plain_text = plain_text.decode(utf_type)
            except ValueError as ex:
                # print(f"Error decoding {utf_type}", str(ex))
                return ''
            return plain_text


def read_keystore(keystore_path):
    global dkey_list
    global utf_type
    encoding = guess_encoding(keystore_path)
    with open(keystore_path, 'r', encoding=encoding) as f:
        try:
            j = json.load(f)
            dkey = j[0]['Key']
            version = j[0]['Version']
            utf_type = 'utf32' if dkey.endswith('\\u0000\\u0000') else 'utf16'
            log.info(f"Recovered Unobfuscation key from {f.name}, key:{dkey}, version:{version}, utf_type:{utf_type}")
            if not any(base64.b64decode(dkey) in values for values in dkey_list.values()):
                dkey_list.setdefault(os.path.basename(f.name).split('.')[0], []).append(base64.b64decode(dkey))
                decrypt.cache_clear()
            if version != 1:
                log.warning(f'WARNING: Key version {version} is unsupported. This may not work. Contact the author if you see this to add support for this version.')
        except ValueError as ex:
            log.error("JSON error " + str(ex))


def read_obfuscation_map(obfuscation_map_path, map):
    if map is None:
        map = {}

    repeated_items_found = False
    encoding = guess_encoding(obfuscation_map_path)
    with open(obfuscation_map_path, 'r', encoding=encoding) as f:
        log.info(f"Building map from {f.name}")
        for line in f.readlines():
            line = line.rstrip('\n')
            terms = line.split('\t')
            if len(terms) == 2:
                if terms[0] in map:  # REPEATED item found!
                    pass
                else:
                    map[terms[0]] = terms[1]
                    last_key = terms[0]
                    last_val = terms[1]
            else:
                last_val += '\n' + line
                map[last_key] = last_val

    if repeated_items_found:
        log.warning('WARNING: Multiple instances of some keys were found in the ObfuscationMap.')
    return map


# Preserve the original delimiter set and token boundaries.
_TOKEN_DELIMITERS = frozenset(':\\.@%#&*|{}!?<>;:~()//"\'')


def tokenized_replace(string, map):
    parts = []
    start = 0
    in_token = None
    for index, char in enumerate(string):
        is_token = char in _TOKEN_DELIMITERS
        if in_token is None:
            in_token = is_token
        elif is_token != in_token:
            part = string[start:index]
            if in_token:
                parts.append(part)
            else:
                decrypted = decrypt(part)
                parts.append(decrypted or map.get(part, part))
            start = index
            in_token = is_token
    if start < len(string):
        part = string[start:]
        if in_token:
            parts.append(part)
        else:
            decrypted = decrypt(part)
            parts.append(decrypted or map.get(part, part))
    return ''.join(parts)


def extract_strings(data, map):
    extracted = []
    # for match in not_control_char_re.finditer(data): # This gets all unicode chars, can include lot of garbage if you only care about English, will miss out other languages
    for match in ascii_chars_re.finditer(data):  # Matches ONLY Ascii (old behavior) , good if you only care about English
        x = match.group().rstrip('\n').rstrip('\r')
        x.replace('\r', '').replace('\n', ' ')
        x = tokenized_replace(x, map)
        extracted.append(x)

    if len(extracted) == 0:
        extracted = ''
    elif len(extracted) == 1:
        extracted = extracted[0]
    return extracted


def extract_context_data(data):
    # Same field offsets as the previous hex-string implementation.
    if len(data) < 3:
        return ''
    length = int.from_bytes(data[1:3], 'little')
    index = 3
    segments = [data[index:index + length].decode('utf-8', errors='ignore')]
    index += length
    while index < len(data):
        segment_length = data[index]
        index += 2
        segments.append(data[index:index + segment_length].decode('utf-8', errors='ignore'))
        index += segment_length
    return ' '.join(segments)


def _unobfuscate_items(items, map):
    params = []
    exclude = ['_len', 'unk']

    for key, value in items:
        if any(x in key for x in exclude):
            continue
        if isinstance(value, bytes):
            value = value.decode('utf8', 'ignore')
            value = tokenized_replace(value, map)
        params.append(f'{key}={str(value)}')

    return params


def unobfucate_strings(data, map):
    return _unobfuscate_items(data._values.items(), map)


def unobfucate_partial_strings(values, map):
    return _unobfuscate_items(values.items(), map)


def _normalize_param_items(value):
    if value is None or value == '':
        return []
    if isinstance(value, list):
        return [str(item) for item in value if item not in (None, '')]
    return [str(value)]


def format_partial_raw_remainder(raw_bytes):
    if not raw_bytes:
        return ''
    return f'RAW_REMAINDER_HEX[{len(raw_bytes)}]={raw_bytes.hex(" ")}'


@lru_cache(maxsize=8192)
def _resolve_structure(name):
    if not name:
        return None, ''
    return getattr(cparser, name, None), cparser.consts.get(f'{name}_des', '')




_RAW_REMAINDER_PREFIX = "RAW_REMAINDER_HEX["


def _format_raw_remainder_hex(data, width=16):
    """Return a 16-byte-wide offset/hex/ASCII dump for raw remainder bytes."""
    if not data:
        return ""

    header = (
        "Offset(h)  "
        + " ".join(f"{index:02X}" for index in range(width))
        + "  Decoded text"
    )
    rows = [header]
    hex_width = (width * 3) - 1

    for offset in range(0, len(data), width):
        chunk = data[offset:offset + width]
        hex_text = " ".join(f"{byte:02X}" for byte in chunk).ljust(hex_width)
        decoded = "".join(
            chr(byte) if 0x20 <= byte <= 0x7E else "."
            for byte in chunk
        )
        rows.append(f"{offset:08X}   {hex_text}  {decoded}")

    return "\n".join(rows)


def _raw_remainder_parameter_bytes(value):
    """Decode an existing RAW_REMAINDER_HEX[n]=... pseudo-parameter."""
    if value is None:
        return None

    text = str(value).strip()
    if not text.startswith(_RAW_REMAINDER_PREFIX):
        return None

    split_at = text.find("]=")
    if split_at < 0:
        return None

    payload = text[split_at + 2:].strip()
    try:
        return bytes.fromhex(payload) if payload else b""
    except ValueError:
        return None


def _move_raw_remainder_to_column(odl, params):
    """Remove RAW_REMAINDER_HEX pseudo-params and populate the dump column."""
    raw_bytes = None

    # Param1..Param19 contain exact values, so inspect them first.
    for index in range(1, 20):
        name = f"Param{index}"
        candidate = _raw_remainder_parameter_bytes(odl.get(name))
        if candidate is not None:
            raw_bytes = candidate
            odl[name] = ""

    # Remove any raw-remainder item from a list form of Params.
    if isinstance(params, list):
        kept = []
        for value in params:
            candidate = _raw_remainder_parameter_bytes(value)
            if candidate is not None:
                raw_bytes = candidate
            else:
                kept.append(value)
        params = kept

    # Current EOF/successful-tail paths append RAW_REMAINDER_HEX at the end of
    # joined Params. Strip that suffix from the human-readable parameter text.
    elif params:
        text = str(params)
        marker_index = text.find(_RAW_REMAINDER_PREFIX)
        if marker_index >= 0:
            raw_text = text[marker_index:].strip()
            next_marker = raw_text.find(", " + _RAW_REMAINDER_PREFIX, 1)
            candidate_text = raw_text[:next_marker] if next_marker >= 0 else raw_text
            candidate = _raw_remainder_parameter_bytes(candidate_text)
            if candidate is not None:
                raw_bytes = candidate
                params = text[:marker_index].rstrip(" ,")

    if raw_bytes is not None:
        odl['RAW_REMAINDER_HEX'] = _format_raw_remainder_hex(raw_bytes)

    return params

def _parse_structure_with_trailing(structure, raw_params):
    """Parse a bounded ODL parameter payload and return unconsumed bytes."""
    stream = io.BytesIO(raw_params)
    parsed = structure(stream)
    consumed = max(0, min(stream.tell(), len(raw_params)))
    return parsed, raw_params[consumed:]

def process_odl(filename, map):
    global key_type
    odl_rows = []
    basename = windows_name(filename)
    profile = windows_parent_name(filename)

    try:
        f = open(filename, 'rb')
    except Exception as e:
        log.error(e)
        return pd.DataFrame()
    with f:
        i = 1
        try:
            header = cparser.Odl_header(f.read(12))
            if header.odl_version == 1:
                header_con = cparser.Odl_header_V1(f.read(84))
                header_con._values.update([('windows_version', b'')])
            else:
                header_con = cparser.Odl_header_V2_3(f.read(244))
        except Exception:
            log.warning(f'Unable to parse {basename}. Not a valid log file.')
            return pd.DataFrame()

        if header.signature == 0x44454e4f47464245:  # Odl header EBFGONED
            pass
        else:
            log.error(f'{basename} wrong header! Did not find EBFGONED')
            return pd.DataFrame()
        signature = f.read(8)
        # Now either we have the gzip header here or the CDEF header (compressed or uncompressed handles both)
        if signature[0:4] == b'\x1F\x8B\x08\x00':  # gzip
            try:
                f.seek(-8, 1)
                all_data = f.read()
                z = zlib.decompressobj(31)
                file_data = z.decompress(all_data)
            except (zlib.error, OSError) as ex:
                log.error(f'..decompression error for file {basename}. {ex}')
                return pd.DataFrame()
            f.close()
            f = io.BytesIO(file_data)
            signature = f.read(8)
        if signature[0:4] != b'\xCC\xDD\xEE\xFF':  # CDEF header
            log.error(f'{basename} wrong header! Did not find 0xCCDDEEFF')
            return pd.DataFrame()
        else:
            context_data_len = int.from_bytes(signature[4:6], byteorder='little')
            f.seek(-8, 1)
            if header.odl_version == 3:
                db_size = 32
                first_db_size = 32 + context_data_len
            else:
                db_size = 56
                first_db_size = 56
            data_block = f.read(first_db_size)  # odl complete header is 56 bytes
        while data_block:
            description = ''
            odl = {
                'Profile': profile,
                'Key_Type': key_type,
                'Log_Type': basename.split('-')[0],
                'Filename': basename,
                'File_Index': i,
                'Timestamp': None,
                'One_Drive_Version': header_con.one_drive_version.decode('utf8').split('\x00', 1)[0],
                'OS_Version': header_con.windows_version.decode('utf8').split('\x00', 1)[0],
                'Code_File': '',
                'source_code_line_number': '',
                'Event_ID': None,
                'Provider_GUID': '',
                'Schema_Match': '',
                'RAW_REMAINDER_HEX': '',
                'Function': '',
                'Context_Data': '',
                'Description': '',
                'Params': '',
                'Param1': '',
                'Param2': '',
                'Param3': '',
                'Param4': '',
                'Param5': '',
                'Param6': '',
                'Param7': '',
                'Param8': '',
                'Param9': '',
                'Param10': '',
                'Param11': '',
                'Param12': '',
                'Param13': '',
                'Param14': '',
                'Param15': '',
                'Param16': '',
                'Param17': '',
                'Param18': '',
                'Param19': ''
            }

            try:
                if header.odl_version in [1, 2]:
                    data_block = cparser.Data_block_V2(data_block)
                elif header.odl_version == 3:
                    data_block = cparser.Data_block_V3(data_block)
                else:
                    log.error(f'Unknown odl_version = {header.odl_version}')
                    return pd.DataFrame()
            except Exception as e:
                log.warning(f'Unable to parse {basename} completely. {type(e).__name__}')
                return pd.DataFrame.from_records(odl_rows)

            if data_block.signature != 0xffeeddcc:
                log.warning(f'Unable to parse {basename} completely. Did not find 0xCCDDEEFF')
                return pd.DataFrame.from_records(odl_rows)

            timestamp = ReadUnixMsTime(data_block.timestamp)
            odl['Timestamp'] = timestamp

            try:
                if header.odl_version == 3:
                    if data_block.context_data_len > 0:
                        data = cparser.Data_v2(f.read(data_block.data_len - data_block.context_data_len))
                        params_len = (data_block.data_len - data_block.context_data_len - data.code_file_name_len - data.code_function_name_len - 12)
                    else:
                        data = cparser.Data_v3(f.read(data_block.data_len))
                        params_len = (data_block.data_len - data.code_file_name_len - data.code_function_name_len - 36)
                else:
                    data = cparser.Data_v2(f.read(data_block.data_len))
                    params_len = (data_block.data_len - data.code_file_name_len - data.code_function_name_len - 12)
                f.seek(- params_len, 1)
            except Exception as e:
                log.warning(f'Unable to parse {basename} completely. {type(e).__name__}')
                return pd.DataFrame.from_records(odl_rows)

            # In Data_v3 the 16-byte GUID precedes two uint32 values.
            # The first uint32 is treated as a candidate event ID based on
            # earlier record correlation; validate against raw sample logs.
            event_id = None
            provider_guid = None
            if header.odl_version == 3 and data_block.context_data_len == 0:
                event_id = f"{data.event_ID:#010x}"
                try:
                    provider_guid = str(uuid.UUID(bytes_le=int(data.guid).to_bytes(16, 'little')))
                except (ValueError, OverflowError, TypeError):
                    log.debug('Unable to decode event GUID in %s record %s', basename, i)
            odl['Event_ID'] = event_id
            odl['Provider_GUID'] = provider_guid or ''

            if params_len:
                c_string = ""
                if event_id:
                    c_string = f"{data.code_file_name.decode('utf8', 'ignore').lower().split('.')[0]}_{data.event_ID}_{data.code_function_name.decode('utf8', 'ignore').split('::')[-1].replace('~', '_').replace(' ()', '_').lower()}"
                try:
                    structure, schema_description = _resolve_structure(c_string)
                    if structure is None:
                        raise AttributeError(c_string)
                    description = schema_description
                    try:
                        raw_params = f.read(params_len)
                        params, trailing = _parse_structure_with_trailing(
                            structure, raw_params
                        )
                        if len(params) == 0:
                            params = extract_strings(raw_params.decode('utf8', 'ignore'), map)
                        else:
                            params = unobfucate_strings(params, map)
                            for param_index, param_value in enumerate(params[:19], 1):
                                odl[f'Param{param_index}'] = param_value

                            params = ', '.join(params)

                        # Successful CStruct trailing bytes.
                        if trailing:
                            raw_remainder = (
                                f"RAW_REMAINDER_HEX[{len(trailing)}]="
                                f"{trailing.hex(' ')}"
                            )
                            if isinstance(params, list):
                                params.append(raw_remainder)
                                params = ', '.join(str(value) for value in params)
                            elif params:
                                params = f"{params}, {raw_remainder}"
                            else:
                                params = raw_remainder
                        
                            for raw_param_index in range(1, 20):
                                raw_param_name = f'Param{raw_param_index}'
                                if not odl.get(raw_param_name):
                                    odl[raw_param_name] = raw_remainder
                                    break
                        
                        # Store successful-parse trailing bytes in the raw remainder column.
                        if trailing:
                            odl['RAW_REMAINDER_HEX'] = _format_raw_remainder_hex(trailing)
                        
                        # Successful CStruct Schema_Match.
                        if trailing:
                            consumed = len(raw_params) - len(trailing)
                            schema_note = (
                                f"Partial schema: {consumed}/{len(raw_params)} bytes consumed; "
                                f"{len(trailing)} raw tail byte(s) exposed"
                            )
                            existing_schema_match = str(
                                odl.get('Schema_Match') or ''
                            ).strip()
                            odl['Schema_Match'] = (
                                f"{existing_schema_match}; {schema_note}"
                                if existing_schema_match
                                else schema_note
                            )
                        
                        description = schema_description
                    except EOFError:
                        try:
                            partial = recover_structure_prefix(structure, raw_params)
                            recovered = unobfucate_partial_strings(partial.values, map)
                            failed_field = partial.failed_field or '<unknown>'
                            raw_remainder = format_partial_raw_remainder(partial.raw_remainder)
                            odl['Schema_Match'] = (
                                f'Partial EOF: {failed_field} @ '
                                f'0x{partial.failure_offset:08x}; '
                                f'{partial.recovered_field_count} field(s) recovered; '
                                f'{partial.bytes_consumed}/{partial.bytes_available} bytes consumed; '
                                f'{partial.raw_remainder_len} raw tail byte(s) exposed'
                            )

                            visible_params = list(recovered)
                            if not visible_params:
                                # Preserve the previous raw-string fallback if
                                # the only completed fields were hidden length/
                                # unknown fields.  The Schema_Match marker still
                                # makes the partial recovery explicit.
                                visible_params.extend(
                                    _normalize_param_items(
                                        extract_strings(raw_params.decode('utf8', 'ignore'), map)
                                    )
                                )
                            if raw_remainder:
                                visible_params.append(raw_remainder)

                            for param_index, param_value in enumerate(visible_params[:19], 1):
                                odl[f'Param{param_index}'] = param_value
                            params = ', '.join(visible_params)

                            log.warning(
                                'EOFError while parsing %s; recovered %d field(s) before %s '
                                'at 0x%08x (%d/%d bytes consumed); exposed %d raw tail byte(s)',
                                c_string,
                                partial.recovered_field_count,
                                failed_field,
                                partial.failure_offset,
                                partial.bytes_consumed,
                                partial.bytes_available,
                                partial.raw_remainder_len,
                            )
                        except Exception as recovery_error:
                            log.warning(
                                'EOFError while parsing %s; partial recovery failed: %s: %s',
                                c_string,
                                type(recovery_error).__name__,
                                recovery_error,
                            )
                            log.debug(
                                'Partial recovery traceback for %s',
                                c_string,
                                exc_info=True,
                            )
                            params = extract_strings(raw_params.decode('utf8', 'ignore'), map)
                except AttributeError as e:
                    #log.warning(f"AttributeError while parsing {c_string}: {e}")
                    params = extract_strings(f.read(params_len).decode('utf8', 'ignore'), map)

            else:
                params = ''

            odl['Key_Type'] = key_type
            odl['Code_File'] = data.code_file_name.decode('utf8', 'ignore')
            odl['source_code_line_number'] = data.source_code_line_number
            odl['Function'] = data.code_function_name.decode('utf8', 'ignore')
            if hasattr(data_block, 'context_data') and data_block.context_data:
                odl['Context_Data'] = extract_context_data(data_block.context_data)
            odl['Description'] = description
            # Move raw CStruct remainder out of Params into its own column.
            params = _move_raw_remainder_to_column(odl, params)
            odl['Params'] = params
            odl_rows.append(odl)

            key_type = ''
            i += 1
            eof = f.read(8)[4:6]

            if eof == b'':
                break

            context_data_len = int.from_bytes(eof, byteorder='little')
            f.seek(-8, 1)
            data_block = f.read(db_size + context_data_len)

    f.close()
    return pd.DataFrame.from_records(odl_rows)



# Logging is disabled by default for the fast path. When enabled, workers
# aggregate their own messages and return one compact batch per completed file.
# There is deliberately no multiprocessing logging queue or per-record IPC.
_WORKER_LOG_ENABLED = False


class _ODLBatchHandler(logging.Handler):
    """Collect messages within a worker; collapse repeated messages."""

    def __init__(self, level=logging.INFO):
        super().__init__(level=level)
        self.messages = {}

    def emit(self, record):
        try:
            message = record.getMessage()
            # Group the common per-record CStruct warning by structure name.
            # Exact duplicate messages are grouped as well.
            console_silent = bool(getattr(record, 'console_silent', False))
            identity = (record.levelno, message, console_silent)
            self.messages[identity] = self.messages.get(identity, 0) + 1
        except Exception:
            self.handleError(record)

    def drain(self):
        messages = [(level, message, count, console_silent)
                    for (level, message, console_silent), count in self.messages.items()]
        self.messages.clear()
        return messages


_WORKER_BATCH_HANDLER = None


@contextmanager
def _odl_logging(enabled, log_sink=None, level=logging.INFO):
    """Optional parent-process sink, independent of root logging configuration.

    No handler, formatter, queue, or log record is created when disabled.
    """
    was_disabled = log.disabled
    old_level = log.level
    old_propagate = log.propagate
    handler = None
    log.disabled = not enabled
    if enabled:
        # Honor the requested verbosity even when records propagate to the root
        # logger (CLI --debug passes no dedicated log_sink).
        log.setLevel(level)
    if enabled and log_sink is not None:
        handler = logging.StreamHandler(log_sink)
        handler.setLevel(level)
        handler.setFormatter(logging.Formatter(
            '%(asctime)s, %(levelname)s, %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'))
        log.addHandler(handler)
        # Prevent duplicate output to the GUI through the root logger.
        log.propagate = False
    try:
        yield
    finally:
        if handler is not None:
            log.removeHandler(handler)
            handler.close()
        log.disabled = was_disabled
        log.setLevel(old_level)
        log.propagate = old_propagate


def _replay_worker_logs(messages):
    for level, message, count, console_silent in messages:
        if count > 1:
            message = f'{message} (repeated {count} times)'
        log.log(
            level,
            '%s',
            message,
            extra={'console_silent': console_silent},
        )

def _initialize_odl_worker(cstruct_definitions, keys, encoding, log_enabled=False, log_level=logging.INFO):
    """Spawn-safe worker initialization from the parent's CStruct snapshot.

    Windows ``spawn`` cannot share the live ``dissect.cstruct`` object from the
    GUI/CLI process.  The parent therefore passes the exact definitions that
    were successfully loaded at application startup.  Workers rebuild only the
    lightweight parser object and never reopen, parse, or validate the YAML
    ``*.cstruct`` files.
    """
    global cparser, dkey_list, utf_type, key_type
    global _WORKER_LOG_ENABLED, _WORKER_BATCH_HANDLER
    _WORKER_LOG_ENABLED = log_enabled
    log.disabled = not log_enabled
    if log_enabled:
        # Do not inherit or write to GUI logging streams from a worker.
        log.propagate = False
        log.handlers.clear()
        _WORKER_BATCH_HANDLER = _ODLBatchHandler(level=log_level)
        log.setLevel(log_level)
        log.addHandler(_WORKER_BATCH_HANDLER)
    dkey_list = keys
    utf_type = encoding
    key_type = ''
    decrypt.cache_clear()
    _resolve_structure.cache_clear()

    cparser = cstruct.cstruct()
    cparser.load(headers)
    for definition in cstruct_definitions or ():
        cparser.load(definition)


def _process_odl_job(job):
    index, filename, obfuscation_map = job
    frame = process_odl(filename, obfuscation_map)
    if _WORKER_LOG_ENABLED:
        log.debug(
            "Parsed %s: %d ODL records",
            os.path.basename(filename),
            len(frame),
            extra={'console_silent': True},
        )
        return index, frame, _WORKER_BATCH_HANDLER.drain()
    return index, frame, None


def parse_odl(rootDir, key='', pb=False, value_label=False, gui=False,
              workers=None, parallel=None, log_enabled=False, log_sink=None,
              log_level=logging.INFO, progress_callback=None):
    """Parse ODL files in parallel across processes, preserving file order.

    Set parallel=False to use the single-process reference path. Windows spawn
    requires calling code to be guarded by if __name__ == '__main__' when used
    from a standalone script. GUI widgets are never sent to worker processes.
    """
    # Disabled mode adds no queue, log records, or per-record communication.
    with _odl_logging(log_enabled, log_sink, log_level):
        if log_enabled:
            log.info("ODL logging enabled; starting parse of %s", rootDir)
        return _parse_odl_impl(rootDir, key, pb, value_label, gui,
                               workers, parallel, log_enabled, log_level, progress_callback)


def _parse_odl_impl(rootDir, key, pb, value_label, gui, workers,
                    parallel, log_enabled, log_level, progress_callback=None):
    filenames = []
    obfuscation_maps = []
    obfuscation_map = {}
    for path, _subdirs, files in os.walk(rootDir):
        filenames.extend(os.path.join(path, file) for file in files
                         if file.endswith(('.odl', '.odlgz', '.odlsent', '.aodl')))
        obfuscation_maps.extend(os.path.join(path, file) for file in files
                                if file == 'ObfuscationStringMap.txt')
        for file in files:
            if file in ('general.keystore', 'vault.keystore'):
                read_keystore(os.path.join(path, file))

    for path in obfuscation_maps:
        obfuscation_map = read_obfuscation_map(path, obfuscation_map)

    total = len(filenames)
    if not total:
        return pd.DataFrame()
    if not hasattr(cparser, 'Odl_header'):
        load_cparser(_loaded_cstruct_dir or os.path.join(os.getcwd(), 'cstructs'))
    if gui:
        pb.configure(mode='determinate')

    decision = choose_odl_concurrency(
        filenames,
        workers=workers,
        parallel=parallel,
    )
    count_workers = decision.workers
    use_processes = decision.parallel and count_workers > 1
    results = [None] * total

    log.info(
        "ODL concurrency: %s (%d files, %.1f MiB, %d logical CPUs; %s)",
        decision.label,
        decision.workload.file_count,
        decision.workload.total_bytes / (1024 * 1024),
        decision.cpu_count,
        decision.reason,
    )

    def update_progress(count):
        status = f'Parsing log files for {key} [{decision.label}]. Please wait....'
        if progress_callback is not None:
            progress_callback(total, count, status)
        elif gui:
            progress_gui(total, count, pb, value_label, status=status)
        else:
            progress(count, total, status=status)

    # Surface the selected tuning before the first file completes so GUI/CLI
    # users can see what Auto chose and can override it if desired.
    update_progress(0)

    if use_processes:
        log.info(
            "ODL workers reusing startup CStruct snapshot: %d compiled definitions; no worker CStruct file reloads",
            len(_worker_cstruct_definitions),
        )
        # Spawn is explicit for Windows compatibility and deterministic state.
        context = multiprocessing.get_context('spawn')
        indexed = list(enumerate(filenames))
        # Schedule larger files first to reduce the long-tail where one large
        # ODL file is left running after all small files have completed.
        indexed.sort(
            key=lambda item: os.path.getsize(item[1]) if os.path.exists(item[1]) else 0,
            reverse=True,
        )
        jobs = iter((i, filename, obfuscation_map) for i, filename in indexed)
        with concurrent.futures.ProcessPoolExecutor(
                max_workers=count_workers, mp_context=context,
                initializer=_initialize_odl_worker,
                initargs=(_worker_cstruct_definitions, dkey_list.copy(), utf_type, log_enabled, log_level)) as pool:
            # Keep only a small multiple of workers in flight.  Large profiles
            # can contain thousands of log files; submitting every Future at
            # once adds unnecessary memory and scheduling overhead.
            pending = {}
            in_flight_limit = max(count_workers * 3, count_workers)

            def submit_next():
                try:
                    job = next(jobs)
                except StopIteration:
                    return False
                future = pool.submit(_process_odl_job, job)
                pending[future] = job[0]
                return True

            for _ in range(min(in_flight_limit, total)):
                if not submit_next():
                    break

            completed = 0
            while pending:
                done, _ = concurrent.futures.wait(
                    pending,
                    return_when=concurrent.futures.FIRST_COMPLETED,
                )
                for future in done:
                    pending.pop(future, None)
                    index, frame, messages = future.result()
                    results[index] = frame
                    if log_enabled and messages:
                        _replay_worker_logs(messages)
                    completed += 1
                    update_progress(completed)
                    submit_next()
    else:
        for index, filename in enumerate(filenames):
            results[index] = process_odl(filename, obfuscation_map)
            if log_enabled:
                log.debug(
                    "Parsed %s: %d ODL records",
                    os.path.basename(filename),
                    len(results[index]),
                    extra={'console_silent': True},
                )
            update_progress(index + 1)

    frames = [frame for frame in results if frame is not None and not frame.empty]
    if not frames:
        if log_enabled:
            log.info("ODL parsing complete: no decoded records")
        return pd.DataFrame()
    if log_enabled:
        log.info("ODL parsing complete: %d files, %d records", total, sum(len(frame) for frame in frames))
    df = pd.concat(frames, ignore_index=True, copy=False)
    for column in ('File_Index', 'source_code_line_number'):
        if column in df.columns:
            df[column] = df[column].astype('Int64')
    return df
