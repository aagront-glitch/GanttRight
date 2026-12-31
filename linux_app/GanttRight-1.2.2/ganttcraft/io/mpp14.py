"""Pure-Python Microsoft Project binary (.mpp) MPP14+ reader (zero Java / zero Node).

Supports Microsoft Project 2010, 2013, 2016, 2019, 2021, and 365 files
(``MSProject.MPP14``, ``MSProject.MPT14``, ``MSProject.GLOBAL14``) using only the
Python standard library. No ``olefile``, ``mpxj``, Java JRE, or Node.js runtime is
required for MPP14+ import.

Binary format layout and decoding rules are adapted from ``mpp-reader-js``
(LGPL-3.0) by the GanttRight project for native desktop parity with the web
workbench.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import math
import re
import struct
from typing import Dict, List, Optional, Sequence, Set, Tuple

from ..core.calendar import default_standard_calendar
from ..core.models import (
    Assignment,
    ConstraintType,
    ContourType,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    ScheduleMode,
    Task,
)
from ..core.scheduler import Scheduler

# ---------------------------------------------------------------------------
# Public exceptions & constants
# ---------------------------------------------------------------------------

CFBF_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
SUPPORTED_FORMATS = {"MSProject.MPP14", "MSProject.MPT14", "MSProject.GLOBAL14"}

_HEADER_LENGTH = 512
_DIR_ENTRY_LENGTH = 128
_HEADER_DIFAT_ENTRIES = 109
_BYTE_ORDER_MARK = 0xFFFE
_MINI_SECTOR_SHIFT = 6
_MINI_SECTOR_LEN = 1 << _MINI_SECTOR_SHIFT
_MINI_STREAM_CUTOFF = 4096
_MAX_REGULAR_SECTOR = 0xFFFFFFFA
_DIFAT_SECTOR = 0xFFFFFFFC
_FAT_SECTOR = 0xFFFFFFFD
_END_OF_CHAIN = 0xFFFFFFFE
_FREE_SECTOR = 0xFFFFFFFF
_NO_STREAM = 0xFFFFFFFF
_ROOT_ID = 0
_MAX_STREAM_SIZE = 128 * 1024 * 1024

_COMPOBJ_PATH = "\x01CompObj"
_ROOT_PROPS_PATH = "Props14"
_PROJECT_PROPS_PATH = "   114/Props"
_TASK_STORAGE = "   114/TBkndTask"
_REL_STORAGE = "   114/TBkndCons"
_RSC_STORAGE = "   114/TBkndRsc"
_ASSN_STORAGE = "   114/TBkndAssn"
_SUMMARY_INFO_PATH = "\x05SummaryInformation"
_DOC_SUMMARY_INFO_PATH = "\x05DocumentSummaryInformation"

# Root Props14 keys
_PROP_PASSWORD_FLAGS = 893_386_752
_PROP_PROTECTION_HASH = 893_386_756
_PROP_ENCRYPTION_CODE = 893_386_759

# Project Props keys (   114/Props)
_PK_TITLE = 37_748_744
_PK_SUBJECT = 37_748_745
_PK_AUTHOR = 37_748_748
_PK_MANAGER = 37_748_737
_PK_COMPANY = 37_748_736
_PK_PROJECT_START_DATE = 37_748_738
_PK_MINUTES_PER_DAY = 37_748_765
_PK_TASK_FIELD_MAP = 131_092
_PK_TASK_FIELD_MAP2 = 50_331_668
_PK_RESOURCE_FIELD_MAP = 131_093
_PK_RESOURCE_FIELD_MAP2 = 50_331_669
_PK_ASSIGNMENT_FIELD_MAP = 131_095
_PK_ASSIGNMENT_FIELD_MAP2 = 50_331_671

# FixedMeta / VarMeta constants
_TABLE_MAGIC = 0xFADFADBA
_FIXED_HEADER = 16
_VAR_HEADER = 24
_VAR_ENTRY = 12
_DESCRIPTOR_WIDTH = 28
_KNOWN_CATEGORIES = {0x02, 0x03, 0x05, 0x08, 0x0B, 0x13, 0x1D, 0x48, 0x64, 0x65, 0x66}

_PROJECT_EPOCH = date(1983, 12, 31)
_NULL_RESOURCE_ID = -65_535

_LINK_KINDS: Dict[int, LinkType] = {
    0: LinkType.FF,
    1: LinkType.FS,
    2: LinkType.SF,
    3: LinkType.SS,
}

_CONSTRAINT_KINDS: Dict[int, ConstraintType] = {
    0: ConstraintType.ASAP,
    1: ConstraintType.ALAP,
    2: ConstraintType.MSO,
    3: ConstraintType.MFO,
    4: ConstraintType.SNET,
    5: ConstraintType.SNLT,
    6: ConstraintType.FNET,
    7: ConstraintType.FNLT,
    8: ConstraintType.MSO,  # start_on
    9: ConstraintType.MFO,  # finish_on
}

_TASK_MODES: Dict[int, ScheduleMode] = {
    0: ScheduleMode.FIXED_UNITS,
    1: ScheduleMode.FIXED_DURATION,
    2: ScheduleMode.FIXED_WORK,
}

_TWO_BYTE_TYPES = {
    "SHORT",
    "BOOLEAN",
    "CONSTRAINT",
    "PERCENTAGE",
    "PRIORITY",
    "TASK_TYPE",
    "TIME_UNITS",
    "ACCRUE",
    "EARNED_VALUE_METHOD",
    "RATE_UNITS",
    "WORK_UNITS",
}
_FOUR_BYTE_TYPES = {"INTEGER", "DATE", "DURATION"}
_EIGHT_BYTE_TYPES = {"NUMERIC", "WORK", "CURRENCY", "RATE", "UNITS"}

# Built-in fallback descriptors (name, data_type, field_id, block, offset)
_TASK_FALLBACK_SPECS: List[Tuple[str, str, int, int, int]] = [
    ("UNIQUE_ID", "INTEGER", 188_743_766, 0, 0),
    ("ID", "INTEGER", 188_743_703, 0, 4),
    ("PARENT_TASK_UNIQUE_ID", "INTEGER", 188_743_840, 0, 36),
    ("OUTLINE_LEVEL", "SHORT", 188_743_929, 0, 40),
    ("SCHEDULED_DURATION", "DURATION", 188_743_709, 0, 42),
    ("ACTUAL_DURATION_UNITS", "TIME_UNITS", 188_743_861, 0, 46),
    ("CONSTRAINT_TYPE", "CONSTRAINT", 188_743_697, 0, 56),
    ("LEVELING_DELAY", "DURATION", 188_743_700, 0, 58),
    ("LEVELING_DELAY_UNITS", "TIME_UNITS", 188_743_858, 0, 62),
    ("SCHEDULED_START", "DATE", 188_743_715, 0, 64),
    ("SCHEDULED_FINISH", "DATE", 188_743_716, 0, 68),
    ("ACTUAL_START", "DATE", 188_743_721, 0, 72),
    ("ACTUAL_FINISH", "DATE", 188_743_722, 0, 76),
    ("CONSTRAINT_DATE", "DATE", 188_743_698, 0, 80),
    ("PRIORITY", "PRIORITY", 188_743_705, 0, 88),
    ("PERCENT_COMPLETE", "PERCENTAGE", 188_743_712, 0, 90),
    ("TYPE", "TASK_TYPE", 188_743_808, 0, 94),
    ("CREATED", "DATE", 188_743_773, 0, 98),
    ("DEADLINE", "DATE", 188_744_117, 0, 122),
    ("WORK", "WORK", 188_743_680, 0, 126),
    ("COST", "CURRENCY", 188_743_685, 0, 150),
    ("NAME", "STRING", 188_743_694, -1, 14),
    ("NOTES", "NOTES", 188_743_695, -1, 15),
    ("WBS", "STRING", 188_743_696, -1, 16),
    ("START", "DATE", 188_744_963, 1, 50),
    ("FINISH", "DATE", 188_744_964, 1, 54),
    ("MANUAL_DURATION", "DURATION", 188_744_968, 1, 58),
    ("MANUAL_DURATION_UNITS", "TIME_UNITS", 188_744_969, 1, 62),
]

_RESOURCE_FALLBACK_SPECS: List[Tuple[str, str, int, int, int]] = [
    ("UNIQUE_ID", "INTEGER", 205_520_923, 0, 0),
    ("ID", "INTEGER", 205_520_896, 0, 4),
    ("STANDARD_RATE_UNITS", "RATE_UNITS", 205_520_966, 0, 8),
    ("OVERTIME_RATE_UNITS", "RATE_UNITS", 205_520_967, 0, 10),
    ("STANDARD_RATE", "RATE", 205_520_902, 0, 28),
    ("OVERTIME_RATE", "RATE", 205_520_903, 0, 36),
    ("MAX_UNITS", "UNITS", 205_520_900, 0, 44),
    ("COST_PER_USE", "CURRENCY", 205_520_914, 0, 84),
    ("NAME", "STRING", 205_520_897, -1, 1),
    ("INITIALS", "STRING", 205_520_898, -1, 2),
    ("GROUP", "STRING", 205_520_899, -1, 3),
    ("CODE", "STRING", 205_520_906, -1, 10),
    ("EMAIL_ADDRESS", "STRING", 205_520_931, -1, 35),
    ("MATERIAL_LABEL", "STRING", 205_521_195, -1, 299),
]

_ASSIGNMENT_FALLBACK_SPECS: List[Tuple[str, str, int, int, int]] = [
    ("UNIQUE_ID", "INTEGER", 255_852_544, 0, 0),
    ("TASK_UNIQUE_ID", "INTEGER", 255_852_545, 0, 4),
    ("RESOURCE_UNIQUE_ID", "INTEGER", 255_852_546, 0, 8),
    ("START", "DATE", 255_852_564, 0, 12),
    ("FINISH", "DATE", 255_852_565, 0, 16),
    ("ASSIGNMENT_UNITS", "UNITS", 255_852_551, 0, 46),
    ("WORK", "WORK", 255_852_552, 0, 54),
]


class Mpp14Error(ValueError):
    """Base error raised when an MPP14+ binary file cannot be decoded."""


class Mpp14PasswordError(Mpp14Error):
    """Raised when an MPP14+ file is password-protected for reading."""


class Mpp14UnsupportedFormatError(Mpp14Error):
    """Raised when a CFBF/OLE2 file is not MPP14+ (e.g. MPP8/9/12)."""


# ---------------------------------------------------------------------------
# Scalar helpers
# ---------------------------------------------------------------------------


def _u16(buf: bytes, off: int = 0) -> Optional[int]:
    if off < 0 or off + 2 > len(buf):
        return None
    return struct.unpack_from("<H", buf, off)[0]


def _i16(buf: bytes, off: int = 0) -> Optional[int]:
    if off < 0 or off + 2 > len(buf):
        return None
    return struct.unpack_from("<h", buf, off)[0]


def _u32(buf: bytes, off: int = 0) -> Optional[int]:
    if off < 0 or off + 4 > len(buf):
        return None
    return struct.unpack_from("<I", buf, off)[0]


def _i32(buf: bytes, off: int = 0) -> Optional[int]:
    if off < 0 or off + 4 > len(buf):
        return None
    return struct.unpack_from("<i", buf, off)[0]


def _f64(buf: bytes, off: int = 0) -> Optional[float]:
    if off < 0 or off + 8 > len(buf):
        return None
    val = struct.unpack_from("<d", buf, off)[0]
    return val if math.isfinite(val) else None


def _decode_mask(data: bytes, mask: int) -> bytes:
    if mask == 0:
        return data
    return bytes(b ^ mask for b in data)


def _utf16_z(buf: bytes) -> str:
    limit = len(buf) - (len(buf) % 2)
    end = 0
    while end < limit and (buf[end] != 0 or buf[end + 1] != 0):
        end += 2
    if end == 0:
        return ""
    return buf[:end].decode("utf-16le", errors="replace")


def _compact_timestamp(buf: bytes, off: int = 0) -> Optional[datetime]:
    tenths = _u16(buf, off)
    days = _u16(buf, off + 2)
    if tenths is None or days is None:
        return None
    if tenths == 0xFFFF:
        tenths = 0
    if days in (0, 1, 0xFFFF) or (days < 100 and tenths % 10 != 0):
        return None
    secs = (tenths * 6) % 86_400
    d = _PROJECT_EPOCH + timedelta(days=days)
    return datetime(d.year, d.month, d.day) + timedelta(seconds=secs)


def _type_width(data_type: str) -> int:
    if data_type in _TWO_BYTE_TYPES:
        return 2
    if data_type in _FOUR_BYTE_TYPES:
        return 4
    if data_type in _EIGHT_BYTE_TYPES:
        return 8
    return 16 if data_type == "GUID" else 1


# ---------------------------------------------------------------------------
# RTF notes -> plain text stripper
# ---------------------------------------------------------------------------

_RTF_SKIP_DESTS = {
    "fonttbl",
    "colortbl",
    "stylesheet",
    "info",
    "listtable",
    "listoverridetable",
    "rsidtbl",
    "generator",
    "themedata",
    "colorschememapping",
    "datastore",
    "latentstyles",
    "pict",
    "object",
}

_RTF_TOKEN_RE = re.compile(
    r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\([{}\\~_-])|([{}])|([^\\{}]+)"
)


def _decode_notes(raw: Optional[bytes]) -> str:
    if not raw:
        return ""
    # Detect UTF-16LE plain text notes vs ASCII/RTF notes
    stripped = raw.rstrip(b"\x00")
    if not stripped:
        return ""
    if stripped.startswith(b"{\\rtf"):
        text = stripped.decode("cp1252", errors="replace")
        return _strip_rtf(text).strip()
    if len(raw) >= 2 and raw[1:2] == b"\x00":
        candidate = _utf16_z(raw)
        if candidate.startswith("{\\rtf"):
            return _strip_rtf(candidate).strip()
        return candidate.strip()
    decoded = stripped.decode("cp1252", errors="replace")
    if decoded.startswith("{\\rtf"):
        return _strip_rtf(decoded).strip()
    return decoded.strip()


def _strip_rtf(rtf: str) -> str:
    out: List[str] = []
    stack: List[Tuple[int, bool]] = []  # (uc_skip_count, ignoring)
    uc_skip = 1
    ignorable = False
    skip_next_chars = 0

    for match in _RTF_TOKEN_RE.finditer(rtf):
        word, param, hex_byte, esc_char, brace, plain = match.groups()
        if brace == "{":
            stack.append((uc_skip, ignorable))
            continue
        if brace == "}":
            if stack:
                uc_skip, ignorable = stack.pop()
            continue
        if word:
            if word == "uc" and param is not None:
                uc_skip = max(0, int(param))
            elif word in _RTF_SKIP_DESTS:
                ignorable = True
            elif not ignorable:
                if word in ("par", "line"):
                    out.append("\n")
                elif word == "tab":
                    out.append("\t")
                elif word == "u" and param is not None:
                    code = int(param)
                    if code < 0:
                        code += 65536
                    if 0 <= code <= 0x10FFFF:
                        out.append(chr(code))
                    skip_next_chars = uc_skip
            continue
        if hex_byte:
            if skip_next_chars > 0:
                skip_next_chars -= 1
                continue
            if not ignorable:
                out.append(bytes([int(hex_byte, 16)]).decode("cp1252", errors="replace"))
            continue
        if esc_char:
            if esc_char == "*" and stack:
                ignorable = True
            elif skip_next_chars > 0:
                skip_next_chars -= 1
            elif not ignorable:
                if esc_char == "~":
                    out.append(" ")
                elif esc_char == "_":
                    out.append("-")
                elif esc_char in ("{", "}", "\\"):
                    out.append(esc_char)
            continue
        if plain:
            if skip_next_chars > 0:
                if len(plain) <= skip_next_chars:
                    skip_next_chars -= len(plain)
                    continue
                plain = plain[skip_next_chars:]
                skip_next_chars = 0
            if not ignorable:
                cleaned = plain.replace("\r", "").replace("\n", "")
                if cleaned:
                    out.append(cleaned)
    result = "".join(out)
    # Collapse excessive trailing blank lines
    return re.sub(r"\n{3,}", "\n\n", result)


# ---------------------------------------------------------------------------
# Minimal read-only CFBF / OLE2 container reader (Python stdlib only)
# ---------------------------------------------------------------------------


@dataclass
class _DirEntry:
    name: str
    obj_type: int  # 0=Unalloc, 1=Storage, 2=Stream, 5=Root
    left: int
    right: int
    child: int
    start: int
    size: int


def _compare_cfb_names(a: str, b: str) -> int:
    if len(a) != len(b):
        return len(a) - len(b)
    au = a.upper()
    bu = b.upper()
    if au < bu:
        return -1
    if au > bu:
        return 1
    return 0


class CfbReader:
    """Bounds-checked, read-only OLE2 Compound File Binary reader."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        length = len(data)
        if length < _HEADER_LENGTH:
            raise Mpp14Error(f"Invalid OLE2/CFBF file ({length} bytes is too small).")
        if data[:8] != CFBF_SIGNATURE:
            raise Mpp14Error("Invalid OLE2/CFBF magic header.")

        version = _u16(data, 26)
        bom = _u16(data, 28)
        if bom != _BYTE_ORDER_MARK:
            raise Mpp14Error(f"Invalid CFBF byte order mark: 0x{bom or 0:04X}.")
        if version not in (3, 4):
            raise Mpp14Error(f"Unsupported CFBF version {version}.")

        sector_shift = _u16(data, 30)
        expected_shift = 9 if version == 3 else 12
        if sector_shift != expected_shift:
            raise Mpp14Error(f"Invalid CFBF sector shift {sector_shift}.")
        mini_shift = _u16(data, 32)
        if mini_shift != _MINI_SECTOR_SHIFT:
            raise Mpp14Error(f"Invalid CFBF mini-sector shift {mini_shift}.")

        first_dir = _u32(data, 48) or 0
        mini_cutoff = _u32(data, 56)
        if mini_cutoff != _MINI_STREAM_CUTOFF:
            raise Mpp14Error(f"Invalid CFBF mini-stream cutoff {mini_cutoff}.")
        first_mini_fat = _u32(data, 60)
        first_difat = _u32(data, 68)

        self._sector_len = 1 << sector_shift
        if length < self._sector_len:
            raise Mpp14Error("CFBF file is shorter than one sector.")
        sector_count = (length + self._sector_len - 1) // self._sector_len - 1
        per_sector = self._sector_len // 4

        # DIFAT
        difat: List[int] = []
        for idx in range(_HEADER_DIFAT_ENTRIES):
            nxt = _u32(data, 76 + idx * 4)
            if nxt is None or nxt == _FREE_SECTOR:
                break
            if nxt > _MAX_REGULAR_SECTOR:
                raise Mpp14Error(f"Invalid DIFAT sector index 0x{nxt:08X}.")
            difat.append(nxt)

        cur = first_difat
        seen_difat: Set[int] = set()
        while cur is not None and cur not in (_END_OF_CHAIN, _FREE_SECTOR):
            if cur > _MAX_REGULAR_SECTOR or cur >= sector_count or cur in seen_difat:
                raise Mpp14Error("Malformed CFBF DIFAT chain.")
            seen_difat.add(cur)
            base = (cur + 1) * self._sector_len
            for idx in range(per_sector - 1):
                nxt = _u32(data, base + idx * 4)
                if nxt is None:
                    raise Mpp14Error("Truncated CFBF DIFAT sector.")
                if nxt != _FREE_SECTOR:
                    if nxt > _MAX_REGULAR_SECTOR:
                        raise Mpp14Error("Invalid sector in DIFAT chain.")
                    difat.append(nxt)
            cur = _u32(data, base + (per_sector - 1) * 4)

        while difat and difat[-1] == _FREE_SECTOR:
            difat.pop()

        # FAT
        fat: List[int] = []
        for sec in difat:
            if sec >= sector_count:
                raise Mpp14Error("DIFAT references sector past end of file.")
            base = (sec + 1) * self._sector_len
            for idx in range(per_sector):
                val = _u32(data, base + idx * 4)
                fat.append(_FREE_SECTOR if val is None else val)

        while len(fat) > sector_count and fat[-1] == 0:
            fat.pop()
        while fat and fat[-1] == _FREE_SECTOR:
            fat.pop()

        for sec in seen_difat:
            if sec < len(fat):
                fat[sec] = _DIFAT_SECTOR
        for sec in difat:
            if sec < len(fat):
                fat[sec] = _FAT_SECTOR
        self._fat = fat

        # Directory entries
        entries: List[_DirEntry] = []
        cur_dir = first_dir
        seen_dir: Set[int] = set()
        while cur_dir != _END_OF_CHAIN:
            if cur_dir > _MAX_REGULAR_SECTOR or cur_dir >= sector_count or cur_dir in seen_dir:
                raise Mpp14Error("Malformed CFBF directory chain.")
            seen_dir.add(cur_dir)
            base = (cur_dir + 1) * self._sector_len
            for off in range(0, self._sector_len, _DIR_ENTRY_LENGTH):
                at = base + off
                if at + _DIR_ENTRY_LENGTH > length:
                    raise Mpp14Error("Truncated CFBF directory entry.")
                name_len = _u16(data, at + 64) or 0
                if name_len > 64 or name_len % 2 != 0:
                    name = ""
                else:
                    units = (name_len // 2 - 1) if name_len > 0 else 0
                    name = data[at : at + units * 2].decode("utf-16le", errors="replace")
                obj_type = data[at + 66]
                if obj_type == 5:
                    name = "Root Entry"
                left = _u32(data, at + 68)
                right = _u32(data, at + 72)
                child = _u32(data, at + 76)
                start = 0 if obj_type == 1 else (_u32(data, at + 116) or 0)
                low_size = _u32(data, at + 120) or 0
                high_size = 0 if version == 3 else (_u32(data, at + 124) or 0)
                size = 0 if obj_type == 1 else ((high_size << 32) | low_size)
                entries.append(
                    _DirEntry(
                        name=name,
                        obj_type=obj_type,
                        left=_NO_STREAM if left is None else left,
                        right=_NO_STREAM if right is None else right,
                        child=_NO_STREAM if child is None else child,
                        start=start,
                        size=size,
                    )
                )
            cur_dir = self._next_fat(cur_dir)

        if not entries or entries[0].obj_type != 5:
            raise Mpp14Error("Missing CFBF Root Entry.")
        self._entries = entries

        # MiniFAT
        mini_fat: List[int] = []
        if first_mini_fat is not None and first_mini_fat != _END_OF_CHAIN:
            for sec in self._fat_chain(first_mini_fat):
                base = (sec + 1) * self._sector_len
                for idx in range(per_sector):
                    val = _u32(data, base + idx * 4)
                    mini_fat.append(_FREE_SECTOR if val is None else val)
            while mini_fat and mini_fat[-1] == _FREE_SECTOR:
                mini_fat.pop()
            max_mini = entries[_ROOT_ID].size // _MINI_SECTOR_LEN
            if max_mini < len(mini_fat):
                mini_fat = mini_fat[:max_mini]
        self._mini_fat = mini_fat
        self._mini_stream_sectors: Optional[List[int]] = None

    def _next_fat(self, sec: int) -> int:
        if sec < 0 or sec >= len(self._fat):
            raise Mpp14Error(f"CFBF FAT reference {sec} out of range.")
        nxt = self._fat[sec]
        if nxt != _END_OF_CHAIN and (nxt > _MAX_REGULAR_SECTOR or nxt >= len(self._fat)):
            raise Mpp14Error(f"Invalid CFBF FAT link {nxt}.")
        return nxt

    def _fat_chain(self, start: int) -> List[int]:
        out: List[int] = []
        seen: Set[int] = set()
        cur = start
        while cur != _END_OF_CHAIN:
            if cur in seen or cur > _MAX_REGULAR_SECTOR or cur >= len(self._fat):
                raise Mpp14Error("Malformed CFBF sector chain.")
            seen.add(cur)
            out.append(cur)
            cur = self._next_fat(cur)
        return out

    def _mini_chain(self, start: int) -> List[int]:
        out: List[int] = []
        seen: Set[int] = set()
        cur = start
        while cur != _END_OF_CHAIN:
            if cur in seen or cur < 0 or cur >= len(self._mini_fat):
                raise Mpp14Error("Malformed CFBF mini-sector chain.")
            seen.add(cur)
            out.append(cur)
            nxt = self._mini_fat[cur]
            if nxt != _END_OF_CHAIN and (nxt > _MAX_REGULAR_SECTOR or nxt >= len(self._mini_fat)):
                raise Mpp14Error("Invalid CFBF mini-FAT link.")
            cur = nxt
        return out

    def _find_child(self, parent: _DirEntry, target_name: str) -> Optional[_DirEntry]:
        if parent.child == _NO_STREAM or parent.child >= len(self._entries):
            return None
        # Standard BST lookup
        cur_id = parent.child
        visited: Set[int] = set()
        while cur_id != _NO_STREAM and cur_id < len(self._entries) and cur_id not in visited:
            visited.add(cur_id)
            entry = self._entries[cur_id]
            cmp = _compare_cfb_names(target_name, entry.name)
            if cmp == 0:
                return entry
            cur_id = entry.left if cmp < 0 else entry.right
        # Permissive fallback traversal for slightly unsorted sibling trees
        stack = [parent.child]
        seen: Set[int] = set()
        target_upper = target_name.upper()
        while stack:
            nid = stack.pop()
            if nid == _NO_STREAM or nid >= len(self._entries) or nid in seen:
                continue
            seen.add(nid)
            entry = self._entries[nid]
            if entry.name.upper() == target_upper:
                return entry
            stack.append(entry.left)
            stack.append(entry.right)
        return None

    def list_top_level(self) -> List[str]:
        root = self._entries[_ROOT_ID]
        names: List[str] = []
        if root.child == _NO_STREAM or root.child >= len(self._entries):
            return names
        stack = [root.child]
        seen: Set[int] = set()
        while stack:
            nid = stack.pop()
            if nid == _NO_STREAM or nid >= len(self._entries) or nid in seen:
                continue
            seen.add(nid)
            entry = self._entries[nid]
            names.append(entry.name)
            stack.append(entry.left)
            stack.append(entry.right)
        return names

    def stream(self, path: str) -> Optional[bytes]:
        parts = [p for p in path.split("/") if p]
        entry: Optional[_DirEntry] = self._entries[_ROOT_ID]
        for part in parts:
            entry = self._find_child(entry, part)
            if entry is None:
                return None
        if entry.obj_type != 2:
            return None
        if entry.size > _MAX_STREAM_SIZE:
            raise Mpp14Error("CFBF stream exceeds 128 MiB safety limit.")
        if entry.size == 0:
            return b""
        if entry.size < _MINI_STREAM_CUTOFF:
            return self._read_mini(entry.start, entry.size)
        return self._read_regular(entry.start, entry.size)

    def _read_regular(self, start: int, size: int) -> bytes:
        sectors = self._fat_chain(start)
        chunks: List[bytes] = []
        remaining = size
        for sec in sectors:
            if remaining <= 0:
                break
            pos = (sec + 1) * self._sector_len
            take = min(self._sector_len, remaining)
            if pos + take > len(self._data):
                raise Mpp14Error("Unexpected end of CFBF stream data.")
            chunks.append(self._data[pos : pos + take])
            remaining -= take
        if remaining > 0:
            raise Mpp14Error("Truncated CFBF regular stream.")
        return b"".join(chunks)

    def _read_mini(self, start: int, size: int) -> bytes:
        mini_secs = self._mini_chain(start)
        if self._mini_stream_sectors is None:
            root = self._entries[_ROOT_ID]
            self._mini_stream_sectors = self._fat_chain(root.start) if root.size > 0 else []
        per_sector = self._sector_len // _MINI_SECTOR_LEN
        chunks: List[bytes] = []
        remaining = size
        for msec in mini_secs:
            if remaining <= 0:
                break
            reg_idx = msec // per_sector
            if reg_idx >= len(self._mini_stream_sectors):
                raise Mpp14Error("Mini-stream references invalid regular sector.")
            reg_sec = self._mini_stream_sectors[reg_idx]
            pos = (reg_sec + 1) * self._sector_len + (msec % per_sector) * _MINI_SECTOR_LEN
            take = min(_MINI_SECTOR_LEN, remaining)
            if pos + take > len(self._data):
                raise Mpp14Error("Unexpected end of CFBF mini-stream data.")
            chunks.append(self._data[pos : pos + take])
            remaining -= take
        if remaining > 0:
            raise Mpp14Error("Truncated CFBF mini-stream.")
        return b"".join(chunks)


# ---------------------------------------------------------------------------
# CompObj, Props bag, OLE document summary metadata
# ---------------------------------------------------------------------------


@dataclass
class _CompObj:
    application: str
    version: int
    format_identity: str


def _parse_compobj(data: bytes) -> Optional[_CompObj]:
    off = 28

    def read_str() -> Optional[str]:
        nonlocal off
        length = _u32(data, off)
        if length is None:
            return None
        off += 4
        if length == 0 or length > (1 << 20) or off + length > len(data):
            return None
        raw = data[off : off + length]
        off += length
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        return raw.decode("utf-8", errors="replace")

    app = read_str()
    fmt = read_str()
    cls = read_str()
    if app is None or fmt is None or cls is None:
        return None
    ver = 14
    if app.endswith(".0"):
        token = re.split(r"[.\t\n\f\r ]", app[:-2])[-1]
        if re.match(r"^\+?[0-9]+$", token):
            parsed = int(token)
            if parsed <= 0xFFFFFFFF:
                ver = parsed
    return _CompObj(application=app, version=ver, format_identity=fmt)


class _Props:
    def __init__(self, values: Dict[int, bytes]) -> None:
        self._values = values

    @classmethod
    def parse(cls, data: bytes) -> "_Props":
        if len(data) < 16:
            raise Mpp14Error("Property bag header is truncated.")
        values: Dict[int, bytes] = {}
        off = 16
        while off < len(data) and len(data) - off >= 12:
            length = _u32(data, off) or 0
            key = _u32(data, off + 4) or 0
            if length == 0:
                break
            start = off + 12
            end = start + length
            if end > len(data):
                break
            values[key] = data[start:end]
            off = end + (length & 1)
        return cls(values)

    def get(self, key: int) -> Optional[bytes]:
        return self._values.get(key)

    def get_i16(self, key: int) -> Optional[int]:
        raw = self.get(key)
        return _i16(raw) if raw is not None else None

    def get_i32(self, key: int) -> Optional[int]:
        raw = self.get(key)
        return _i32(raw) if raw is not None else None

    def get_text(self, key: int) -> str:
        raw = self.get(key)
        return _utf16_z(raw).strip() if raw else ""

    def get_date(self, key: int) -> Optional[datetime]:
        raw = self.get(key)
        return _compact_timestamp(raw) if raw is not None else None


_OLE_CODE_PAGES = {
    0: "cp1252",
    874: "cp874",
    932: "shift_jis",
    936: "gbk",
    949: "euc-kr",
    950: "big5",
    1250: "cp1250",
    1251: "cp1251",
    1252: "cp1252",
    1253: "cp1253",
    1254: "cp1254",
    1255: "cp1255",
    1256: "cp1256",
    1257: "cp1257",
    1258: "cp1258",
    65001: "utf-8",
}


def _read_ole_property_texts(data: bytes, ids: Dict[str, int]) -> Dict[str, str]:
    if _u16(data, 0) != 0xFFFE or len(data) < 48:
        return {}
    section_count = _u32(data, 24) or 0
    if section_count == 0 or 28 + section_count * 20 > len(data):
        return {}
    sec_start = _u32(data, 44) or 0
    sec_size = _u32(data, sec_start)
    if sec_size is None or sec_size < 8 or sec_start + sec_size > len(data):
        return {}
    sec_end = sec_start + sec_size
    count = _u32(data, sec_start + 4) or 0
    if count > (sec_size - 8) // 8:
        return {}
    offsets: Dict[int, int] = {}
    for idx in range(count):
        at = sec_start + 8 + idx * 8
        pid = _u32(data, at) or 0
        rel = _u32(data, at + 4) or 0
        ab = sec_start + rel
        if ab <= sec_end - 4:
            offsets[pid] = ab
    cp_off = offsets.get(1)
    code_page = 1252
    if cp_off is not None and _u32(data, cp_off) == 2:
        code_page = _u16(data, cp_off + 4) or 1252
    codec = _OLE_CODE_PAGES.get(code_page, "utf-8")

    out: Dict[str, str] = {}
    for name, pid in ids.items():
        off = offsets.get(pid)
        if off is None:
            continue
        vtype = _u32(data, off)
        if vtype not in (30, 31):  # VT_LPSTR / VT_LPWSTR
            continue
        cnt = _u32(data, off + 4)
        if cnt is None:
            continue
        start = off + 8
        end = start + (cnt * 2 if vtype == 31 else cnt)
        if end > sec_end:
            continue
        raw = data[start:end]
        if vtype == 31:
            txt = _utf16_z(raw).strip()
        else:
            raw = raw.rstrip(b"\x00")
            if code_page == 1200:
                txt = _utf16_z(raw).strip()
            else:
                txt = raw.decode(codec, errors="replace").strip()
        if txt:
            out[name] = txt
    return out


# ---------------------------------------------------------------------------
# FixedMeta, VarMeta, runtime FieldMap, FieldReader
# ---------------------------------------------------------------------------


class _FixedMeta:
    def __init__(self, data: bytes, row_width: int) -> None:
        self._data = data
        self.row_width = row_width
        self.declared_count = _u32(data, 8) or 0
        self.row_count = (len(data) - _FIXED_HEADER) // row_width

    @classmethod
    def parse(cls, data: bytes, row_width: int) -> Optional["_FixedMeta"]:
        if len(data) < _FIXED_HEADER or row_width <= 0:
            return None
        if _u32(data, 0) != _TABLE_MAGIC:
            return None
        return cls(data, row_width)

    def row(self, index: int) -> Optional[bytes]:
        if index < 0 or index >= self.row_count:
            return None
        start = _FIXED_HEADER + index * self.row_width
        return self._data[start : start + self.row_width]

    def offset(self, index: int) -> Optional[int]:
        r = self.row(index)
        return _u32(r, 4) if r is not None else None


def _fixed_record(data: bytes, meta: _FixedMeta, index: int, maximum: int) -> Optional[bytes]:
    start = meta.offset(index)
    if start is None or start > len(data):
        return None
    nxt = meta.offset(index + 1)
    if nxt is None:
        nxt = len(data)
    extent = (nxt - start) if nxt > start else maximum
    end = min(start + min(extent, maximum), len(data))
    return data[start:end]


class _VarMeta:
    def __init__(self, entries: Dict[int, Dict[int, int]]) -> None:
        self._entries = entries

    @classmethod
    def parse(cls, data: bytes) -> Optional["_VarMeta"]:
        if len(data) < _VAR_HEADER:
            return None
        magic = _u32(data, 0)
        if magic not in (0, _TABLE_MAGIC):
            return None
        declared = _u32(data, 8) or 0
        max_rows = (len(data) - _VAR_HEADER) // _VAR_ENTRY
        count = min(declared, max_rows)
        entries: Dict[int, Dict[int, int]] = {}
        for idx in range(count):
            at = _VAR_HEADER + idx * _VAR_ENTRY
            owner = _i32(data, at)
            off = _u32(data, at + 4)
            key = _u16(data, at + 8)
            if owner is None or off is None or key is None:
                continue
            entries.setdefault(owner, {})[key] = off
        return cls(entries)

    def contains_owner(self, owner: int) -> bool:
        return owner in self._entries

    def payload(self, var_data: bytes, owner: int, key: int) -> Optional[bytes]:
        off = self._entries.get(owner, {}).get(key)
        if off is None:
            return None
        length = _u32(var_data, off)
        if length is None:
            return None
        start = off + 4
        if start + length > len(var_data):
            return None
        return var_data[start : start + length]


@dataclass
class _FieldDesc:
    name: str
    data_type: str
    field_id: int
    block: int  # 0=FixedData, 1=Fixed2Data, -1=Var2Data
    at: int
    width: int


class _FieldMap:
    def __init__(self, fields: List[_FieldDesc]) -> None:
        self.fields = fields
        self.by_name: Dict[str, _FieldDesc] = {f.name: f for f in fields}

    @classmethod
    def build(
        cls,
        props: _Props,
        map_keys: Sequence[int],
        field_class: int,
        fallback_specs: Sequence[Tuple[str, str, int, int, int]],
    ) -> "_FieldMap":
        by_id = {fid: (name, dtype) for name, dtype, fid, _, _ in fallback_specs}
        raw: Optional[bytes] = None
        for key in map_keys:
            candidate = props.get(key)
            if candidate is not None:
                raw = candidate
                break
        if raw and len(raw) >= _DESCRIPTOR_WIDTH and len(raw) % _DESCRIPTOR_WIDTH == 0:
            fields: List[_FieldDesc] = []
            block = 0
            prev_off: Optional[int] = None
            for idx in range(len(raw) // _DESCRIPTOR_WIDTH):
                at = idx * _DESCRIPTOR_WIDTH
                offset = _u16(raw, at + 4)
                fid = _u32(raw, at + 12)
                if offset is None or fid is None:
                    continue
                if (fid >> 16) != field_class:
                    continue
                cat = _u16(raw, at + 20)
                if cat not in _KNOWN_CATEGORIES or cat in (0x0B, 0x64):
                    continue
                size_hint = _u16(raw, at + 22) or 0
                if offset == 0xFFFF:
                    fblock = -1
                    fat = fid & 0xFFFF
                else:
                    if prev_off is not None and offset < prev_off:
                        block = 1
                    prev_off = offset
                    fblock = block
                    fat = offset
                spec = by_id.get(fid)
                if spec is None:
                    continue
                name, dtype = spec
                width = size_hint if size_hint > 0 else _type_width(dtype)
                fields.append(_FieldDesc(name, dtype, fid, fblock, fat, width))
            if fields:
                return cls(fields)
        return cls(
            [
                _FieldDesc(name, dtype, fid, blk, at, _type_width(dtype))
                for name, dtype, fid, blk, at in fallback_specs
            ]
        )

    def maximum(self, block: int) -> int:
        mx = 0
        for f in self.fields:
            if f.block == block:
                mx = max(mx, f.at + f.width)
        return mx


class _FieldReader:
    def __init__(
        self,
        fmap: _FieldMap,
        primary: bytes,
        secondary: Optional[bytes],
        var_meta: _VarMeta,
        var_data: bytes,
        owner: int,
    ) -> None:
        self._map = fmap
        self._primary = primary
        self._secondary = secondary
        self._var_meta = var_meta
        self._var_data = var_data
        self._owner = owner

    def with_owner(self, owner: int) -> "_FieldReader":
        return _FieldReader(
            self._map, self._primary, self._secondary, self._var_meta, self._var_data, owner
        )

    def raw(self, name: str) -> Optional[bytes]:
        desc = self._map.by_name.get(name)
        if desc is None:
            return None
        if desc.block < 0:
            return self._var_meta.payload(self._var_data, self._owner, desc.at)
        rec = self._primary if desc.block == 0 else self._secondary
        if rec is None or desc.at + desc.width > len(rec):
            return None
        return rec[desc.at : desc.at + desc.width]

    def is_readable(self, name: str) -> bool:
        desc = self._map.by_name.get(name)
        if desc is None:
            return False
        if desc.block < 0:
            return True
        rec = self._primary if desc.block == 0 else self._secondary
        return rec is not None and desc.at + desc.width <= len(rec)

    def i32(self, name: str) -> Optional[int]:
        b = self.raw(name)
        return _i32(b) if b is not None else None

    def i16(self, name: str) -> Optional[int]:
        b = self.raw(name)
        return _i16(b) if b is not None else None

    def text(self, name: str) -> str:
        b = self.raw(name)
        return _utf16_z(b).strip() if b is not None else ""

    def dt(self, name: str) -> Optional[datetime]:
        b = self.raw(name)
        return _compact_timestamp(b) if b is not None else None

    def duration_minutes(self, name: str) -> Optional[float]:
        raw = self.i32(name)
        if raw is None or raw == -1:
            return None
        return raw / 10.0

    def work_minutes(self, name: str) -> Optional[float]:
        b = self.raw(name)
        val = _f64(b) if b is not None else None
        return None if val is None else (val / 1000.0)  # raw/60000 hrs -> *60 mins = raw/1000

    def units_ratio(self, name: str) -> Optional[float]:
        b = self.raw(name)
        val = _f64(b) if b is not None else None
        return None if val is None else (val / 10_000.0)

    def rate_raw(self, name: str) -> Optional[float]:
        b = self.raw(name)
        return _f64(b) if b is not None else None

    def cost_amount(self, name: str) -> Optional[float]:
        b = self.raw(name)
        val = _f64(b) if b is not None else None
        return None if val is None else (val / 100.0)


def _choose_task_secondary_meta(data: bytes, expected: int) -> Optional[_FixedMeta]:
    best: Optional[Tuple[int, bool, _FixedMeta]] = None
    payload = max(len(data) - _FIXED_HEADER, 0)
    for width in range(92, 97):
        meta = _FixedMeta.parse(data, width)
        if meta is None:
            continue
        dist = abs(meta.row_count - expected)
        inexact = (payload % width) != 0
        if best is None or dist < best[0] or (dist == best[0] and not inexact and best[1]):
            best = (dist, inexact, meta)
    return best[2] if best is not None else None


def _choose_rsc_secondary_meta(data: bytes, expected: int) -> Optional[_FixedMeta]:
    best: Optional[Tuple[int, _FixedMeta]] = None
    for width in (50, 51):
        meta = _FixedMeta.parse(data, width)
        if meta is None:
            continue
        dist = abs(meta.row_count - expected)
        if best is None or dist < best[0]:
            best = (dist, meta)
    return best[1] if best is not None else None


# ---------------------------------------------------------------------------
# Entity readers
# ---------------------------------------------------------------------------


@dataclass
class _RawTaskRow:
    uid: int
    parent: Optional[int]
    outline_level: int
    name: str
    wbs: str
    duration_min: Optional[float]
    milestone: bool
    summary: bool
    percent_complete: int
    priority: int
    constraint_type: ConstraintType
    constraint_date: Optional[datetime]
    deadline: Optional[datetime]
    schedule_mode: ScheduleMode
    leveling_delay_min: int
    work_min: Optional[float]
    notes: str
    order_high: int
    order_low: int
    index: int
    preferred: bool


def _read_tasks(
    cfb: CfbReader, project_props: _Props, version: int, xor_mask: int
) -> List[_RawTaskRow]:
    fixed_meta_bytes = cfb.stream(f"{_TASK_STORAGE}/FixedMeta")
    fixed_data_bytes = cfb.stream(f"{_TASK_STORAGE}/FixedData")
    var_meta_bytes = cfb.stream(f"{_TASK_STORAGE}/VarMeta")
    var_data_bytes = cfb.stream(f"{_TASK_STORAGE}/Var2Data")
    if not fixed_meta_bytes or not fixed_data_bytes or not var_meta_bytes or var_data_bytes is None:
        raise Mpp14Error("Mandatory MPP14 task streams are missing.")

    meta = _FixedMeta.parse(fixed_meta_bytes, 47)
    var_meta = _VarMeta.parse(var_meta_bytes)
    if meta is None or var_meta is None:
        raise Mpp14Error("MPP14 task metadata tables are damaged or truncated.")
    fixed_data = _decode_mask(fixed_data_bytes, xor_mask)

    fmap = _FieldMap.build(
        project_props,
        (_PK_TASK_FIELD_MAP, _PK_TASK_FIELD_MAP2),
        0x0B40,
        _TASK_FALLBACK_SPECS,
    )

    sec_meta_bytes = cfb.stream(f"{_TASK_STORAGE}/Fixed2Meta")
    sec_data_bytes = cfb.stream(f"{_TASK_STORAGE}/Fixed2Data")
    sec_data = _decode_mask(sec_data_bytes, xor_mask) if sec_data_bytes is not None else None
    sec_meta = _choose_task_secondary_meta(sec_meta_bytes, meta.row_count) if sec_meta_bytes else None

    primary_max = max(fmap.maximum(0), 16)
    sec_max = max(fmap.maximum(1), 24)
    placeholder_dates = ("SCHEDULED_START", "SCHEDULED_FINISH", "START", "FINISH", "CREATED")

    candidates: Dict[int, _RawTaskRow] = {}
    for index in range(3, meta.row_count):
        row = meta.row(index)
        if row is None:
            continue
        primary = _fixed_record(fixed_data, meta, index, primary_max)
        if primary is None or len(primary) < 8:
            continue
        deleted = (row[0] & 0x02) != 0
        secondary = _fixed_record(sec_data, sec_meta, index, sec_max) if (sec_meta and sec_data is not None) else None
        sec_meta_row = sec_meta.row(index) if sec_meta else None

        unbound = _FieldReader(fmap, primary, secondary, var_meta, var_data_bytes, 0)
        uid = unbound.i32("UNIQUE_ID")
        if uid is None:
            uid = _i32(primary, 0)
        if uid is None:
            continue
        reader = unbound.with_owner(uid)

        is_null = len(primary) == 16 or (
            reader.is_readable("NAME")
            and all(reader.is_readable(d) for d in placeholder_dates)
            and not reader.text("NAME")
            and all(reader.dt(d) is None for d in placeholder_dates)
        )
        if not is_null and (len(primary) * 4 < primary_max * 3):
            continue
        if deleted and not var_meta.contains_owner(uid):
            continue

        sec_flags = sec_meta_row[8] if (sec_meta_row and len(sec_meta_row) > 8) else None
        manual: Optional[bool] = None
        if sec_flags is not None:
            manual = (sec_flags & (0x08 if version == 14 else 0x80)) != 0
        ms_byte_idx = 8 if version == 14 else 10
        milestone = False
        if len(row) > ms_byte_idx:
            milestone = (row[ms_byte_idx] & (0x20 if version == 14 else 0x02)) != 0

        sched_dur = reader.duration_minutes("SCHEDULED_DURATION")
        man_dur = reader.duration_minutes("MANUAL_DURATION")
        dur_min = (man_dur if man_dur is not None else sched_dur) if manual is True else (sched_dur if sched_dur is not None else man_dur)

        parent_raw = reader.i32("PARENT_TASK_UNIQUE_ID")
        parent = parent_raw if (parent_raw is not None and parent_raw > 0) else None
        outline_raw = reader.i16("OUTLINE_LEVEL")
        outline_level = max(0, outline_raw) if outline_raw is not None else 0

        ctype_raw = reader.i16("CONSTRAINT_TYPE")
        ctype = _CONSTRAINT_KINDS.get(ctype_raw, ConstraintType.ASAP) if ctype_raw is not None else ConstraintType.ASAP
        tmode_raw = reader.i16("TYPE")
        tmode = _TASK_MODES.get(tmode_raw, ScheduleMode.FIXED_DURATION) if tmode_raw is not None else ScheduleMode.FIXED_DURATION

        pct_raw = reader.i16("PERCENT_COMPLETE")
        pct = max(0, min(100, int(pct_raw))) if pct_raw is not None else 0
        prio_raw = reader.i16("PRIORITY")
        priority = max(0, min(1000, int(prio_raw))) if prio_raw is not None else 500
        lvl_delay_min = reader.duration_minutes("LEVELING_DELAY")
        lvl_delay_int = max(0, int(round(lvl_delay_min))) if lvl_delay_min is not None else 0

        ordered = secondary is not None and len(secondary) >= 24
        order_high = (_u32(secondary, 20) or 0) if ordered else 0
        order_low = (_u32(secondary, 16) or 0) if ordered else index
        preferred = (row[0] & 0x04) != 0

        raw_task = _RawTaskRow(
            uid=uid,
            parent=parent,
            outline_level=outline_level,
            name=reader.text("NAME"),
            wbs=reader.text("WBS"),
            duration_min=dur_min,
            milestone=milestone,
            summary=False,
            percent_complete=pct,
            priority=priority,
            constraint_type=ctype,
            constraint_date=reader.dt("CONSTRAINT_DATE"),
            deadline=reader.dt("DEADLINE"),
            schedule_mode=tmode,
            leveling_delay_min=lvl_delay_int,
            work_min=reader.work_minutes("WORK"),
            notes=_decode_notes(reader.raw("NOTES")),
            order_high=order_high,
            order_low=order_low,
            index=index,
            preferred=preferred,
        )
        prev = candidates.get(uid)
        if prev is not None and prev.preferred and not preferred:
            continue
        candidates[uid] = raw_task

    ordered_tasks = sorted(candidates.values(), key=lambda t: (t.order_high, t.order_low, t.index))
    valid_ids = {t.uid for t in ordered_tasks}
    summary_ids: Set[int] = set()
    for t in ordered_tasks:
        if t.parent is not None and (t.parent == t.uid or t.parent not in valid_ids):
            t.parent = None
        if t.parent is not None:
            summary_ids.add(t.parent)
    for t in ordered_tasks:
        if t.uid in summary_ids:
            t.summary = True
    return ordered_tasks


def _read_relations(
    cfb: CfbReader, tasks: List[_RawTaskRow], version: int, xor_mask: int
) -> List[Tuple[int, int, LinkType, int]]:
    meta_bytes = cfb.stream(f"{_REL_STORAGE}/FixedMeta")
    data_bytes = cfb.stream(f"{_REL_STORAGE}/FixedData")
    if not meta_bytes or not data_bytes:
        return []
    meta = _FixedMeta.parse(meta_bytes, 10)
    if meta is None:
        return []
    data = _decode_mask(data_bytes, xor_mask)

    parents: Dict[int, Optional[int]] = {t.uid: t.parent for t in tasks}

    def is_ancestor(cand: int, desc: int) -> bool:
        cur = desc
        for _ in range(len(parents)):
            p = parents.get(cur)
            if p is None:
                return False
            if p == cand:
                return True
            cur = p
        return False

    rels: Dict[int, Tuple[int, int, LinkType, int]] = {}
    for index in range(meta.row_count):
        row = meta.row(index)
        if row is None or row[0] != 0:
            continue
        rec = _fixed_record(data, meta, index, 20)
        if rec is None or len(rec) < 20:
            continue
        rid = _i32(rec, 0)
        pred = _i32(rec, 4)
        succ = _i32(rec, 8)
        kind_raw = _u16(rec, 12)
        if rid is None or pred is None or succ is None or kind_raw is None:
            continue
        if pred == 0 or succ == 0 or pred == succ:
            continue
        if pred not in parents or succ not in parents:
            continue
        if is_ancestor(succ, pred) or is_ancestor(pred, succ):
            continue
        link_type = _LINK_KINDS.get(kind_raw)
        if link_type is None:
            continue
        lag_raw = _i32(rec, 16) if version == 14 else _i32(rec, 14)
        lag_min = int(round((lag_raw or 0) / 10.0))
        rels[rid] = (pred, succ, link_type, lag_min)
    return list(rels.values())


def _read_resources(
    cfb: CfbReader, project_props: _Props, version: int, xor_mask: int
) -> List[Resource]:
    meta_bytes = cfb.stream(f"{_RSC_STORAGE}/FixedMeta")
    fixed_bytes = cfb.stream(f"{_RSC_STORAGE}/FixedData")
    var_meta_bytes = cfb.stream(f"{_RSC_STORAGE}/VarMeta")
    if not meta_bytes or not fixed_bytes or not var_meta_bytes:
        return []
    meta = _FixedMeta.parse(meta_bytes, 37)
    var_meta = _VarMeta.parse(var_meta_bytes)
    if meta is None or var_meta is None:
        return []
    fixed_data = _decode_mask(fixed_bytes, xor_mask)
    var_data = cfb.stream(f"{_RSC_STORAGE}/Var2Data") or b""

    fmap = _FieldMap.build(
        project_props,
        (_PK_RESOURCE_FIELD_MAP, _PK_RESOURCE_FIELD_MAP2),
        0x0C40,
        _RESOURCE_FALLBACK_SPECS,
    )
    sec_meta_bytes = cfb.stream(f"{_RSC_STORAGE}/Fixed2Meta")
    sec_bytes = cfb.stream(f"{_RSC_STORAGE}/Fixed2Data")
    sec_data = _decode_mask(sec_bytes, xor_mask) if sec_bytes is not None else None
    sec_meta = _choose_rsc_secondary_meta(sec_meta_bytes, meta.row_count) if sec_meta_bytes else None

    primary_max = max(fmap.maximum(0), 8)
    sec_max = max(fmap.maximum(1), 24)
    uid_desc = fmap.by_name.get("UNIQUE_ID")

    resources: List[Resource] = []
    for index in range(meta.row_count):
        row = meta.row(index)
        if row is None:
            continue
        primary = _fixed_record(fixed_data, meta, index, primary_max)
        if primary is None or len(primary) < 8:
            continue
        lead_id = _i32(primary, 0)
        if lead_id is None or lead_id < 0:
            continue
        mapped_id = _i32(primary, uid_desc.at) if (uid_desc and uid_desc.block == 0) else None
        uid = mapped_id if mapped_id is not None else lead_id
        if (row[0] & 0x02) != 0 and not var_meta.contains_owner(uid):
            continue

        secondary = _fixed_record(sec_data, sec_meta, index, sec_max) if (sec_meta and sec_data is not None) else None
        sec_meta_row = sec_meta.row(index) if sec_meta else None
        reader = _FieldReader(fmap, primary, secondary, var_meta, var_data, uid)
        name = reader.text("NAME")
        if uid <= 0 or not name:
            continue

        is_work = ((row[9] & 0x02) != 0) if (version == 14 and len(row) > 9) else (
            ((row[12] & 0x10) != 0) if len(row) > 12 else True
        )
        if is_work:
            rtype = ResourceType.WORK
        else:
            is_cost = bool(sec_meta_row and len(sec_meta_row) > 8 and (sec_meta_row[8] & 0x10) != 0)
            rtype = ResourceType.COST if is_cost else ResourceType.MATERIAL

        initials = reader.text("INITIALS")
        if not initials:
            initials = "".join(w[0] for w in name.split() if w)[:2].upper()
        max_units_raw = reader.units_ratio("MAX_UNITS")
        max_units = max(0.05, round(max_units_raw * 100.0) / 100.0) if max_units_raw is not None else 1.0

        resources.append(
            Resource(
                id=uid,
                name=name,
                initials=initials,
                resource_type=rtype,
                max_units=max_units,
                standard_rate=reader.rate_raw("STANDARD_RATE") or 0.0,
                overtime_rate=reader.rate_raw("OVERTIME_RATE") or 0.0,
                cost_per_use=reader.cost_amount("COST_PER_USE") or 0.0,
                group=reader.text("GROUP"),
                email=reader.text("EMAIL_ADDRESS"),
                calendar_id="standard",
            )
        )
    return resources


def _read_assignments(
    cfb: CfbReader,
    project_props: _Props,
    valid_task_ids: Set[int],
    valid_res_ids: Set[int],
    xor_mask: int,
) -> List[Assignment]:
    meta_bytes = cfb.stream(f"{_ASSN_STORAGE}/FixedMeta")
    fixed_bytes = cfb.stream(f"{_ASSN_STORAGE}/FixedData")
    var_meta_bytes = cfb.stream(f"{_ASSN_STORAGE}/VarMeta")
    if not meta_bytes or not fixed_bytes or not var_meta_bytes:
        return []
    meta = _FixedMeta.parse(meta_bytes, 34)
    var_meta = _VarMeta.parse(var_meta_bytes)
    if meta is None or var_meta is None:
        return []
    fixed_data = _decode_mask(fixed_bytes, xor_mask)
    var_data = cfb.stream(f"{_ASSN_STORAGE}/Var2Data") or b""

    fmap = _FieldMap.build(
        project_props,
        (_PK_ASSIGNMENT_FIELD_MAP, _PK_ASSIGNMENT_FIELD_MAP2),
        0x0F40,
        _ASSIGNMENT_FALLBACK_SPECS,
    )
    primary_max = max(fmap.maximum(0), 110)

    seen_ids: Set[int] = set()
    seen_pairs: Set[Tuple[int, int]] = set()
    assignments: List[Assignment] = []
    next_id = 1
    for index in range(meta.row_count):
        row = meta.row(index)
        if row is None or row[0] != 0:
            continue
        primary = _fixed_record(fixed_data, meta, index, primary_max)
        if primary is None or len(primary) < 12:
            continue
        aid = _i32(primary, 0)
        tid = _i32(primary, 4)
        rid = _i32(primary, 8)
        if aid is None or tid is None or rid is None:
            continue
        if not var_meta.contains_owner(aid):
            continue
        if rid == _NULL_RESOURCE_ID:
            continue
        if aid in seen_ids:
            continue
        seen_ids.add(aid)
        if tid not in valid_task_ids or rid not in valid_res_ids:
            continue
        if (tid, rid) in seen_pairs:
            continue
        seen_pairs.add((tid, rid))

        reader = _FieldReader(fmap, primary, None, var_meta, var_data, aid)
        units_raw = reader.units_ratio("ASSIGNMENT_UNITS")
        units = max(0.05, round(units_raw * 100.0) / 100.0) if units_raw is not None else 1.0
        work_min = reader.work_minutes("WORK")
        assignments.append(
            Assignment(
                id=next_id,
                task_id=tid,
                resource_id=rid,
                units=units,
                work_minutes=int(round(work_min)) if work_min is not None else None,
                contour=ContourType.FLAT,
            )
        )
        next_id += 1
    return assignments


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def is_mpp14_bytes(data: bytes) -> bool:
    """Return True if ``data`` is a CFBF container whose CompObj identifies MPP14+."""
    if len(data) < _HEADER_LENGTH or data[:8] != CFBF_SIGNATURE:
        return False
    try:
        cfb = CfbReader(data)
        comp_bytes = cfb.stream(_COMPOBJ_PATH)
        if not comp_bytes:
            return False
        info = _parse_compobj(comp_bytes)
        return info is not None and info.format_identity in SUPPORTED_FORMATS
    except Mpp14Error:
        return False


def import_mpp14_bytes(data: bytes, fallback_title: str = "Imported MPP Project") -> Project:
    """Decode an MPP14+ (Project 2010–365) binary ``.mpp`` file into a GanttRight Project."""
    cfb = CfbReader(data)

    comp_bytes = cfb.stream(_COMPOBJ_PATH)
    info = _parse_compobj(comp_bytes) if comp_bytes else None
    if info is None or info.format_identity not in SUPPORTED_FORMATS:
        fmt_label = info.format_identity if info else "unknown OLE2 format"
        raise Mpp14UnsupportedFormatError(
            f"Unsupported binary format ({fmt_label}). Built-in native reader supports "
            "MPP14+ (Microsoft Project 2010–365)."
        )

    xor_mask = 0
    root_props_bytes = cfb.stream(_ROOT_PROPS_PATH)
    if root_props_bytes:
        root_props = _Props.parse(root_props_bytes)
        flags = root_props.get_i16(_PROP_PASSWORD_FLAGS) or 0
        pw_hash = root_props.get(_PROP_PROTECTION_HASH)
        if (flags & 1) != 0 and pw_hash is not None and len(pw_hash) > 0:
            raise Mpp14PasswordError(
                "This .mpp file is password-protected for reading. Remove the password "
                "or export it as MS Project XML (.xml) before importing."
            )
        enc_code = (root_props.get_i16(_PROP_ENCRYPTION_CODE) or 0) & 0xFF
        xor_mask = 0 if enc_code == 0 else (0xFF - enc_code)

    proj_props_bytes = cfb.stream(_PROJECT_PROPS_PATH)
    if not proj_props_bytes:
        raise Mpp14Error("Mandatory MPP14 project properties stream (   114/Props) is missing.")
    project_props = _Props.parse(_decode_mask(proj_props_bytes, xor_mask))

    title = project_props.get_text(_PK_TITLE)
    author = project_props.get_text(_PK_AUTHOR)
    company = project_props.get_text(_PK_COMPANY)

    # Overlay non-empty OLE document metadata (matches Web UI documentMetadata: true)
    sum_bytes = cfb.stream(_SUMMARY_INFO_PATH)
    if sum_bytes:
        meta_sum = _read_ole_property_texts(sum_bytes, {"title": 2, "author": 4})
        title = meta_sum.get("title") or title
        author = meta_sum.get("author") or author
    doc_sum_bytes = cfb.stream(_DOC_SUMMARY_INFO_PATH)
    if doc_sum_bytes:
        meta_doc = _read_ole_property_texts(doc_sum_bytes, {"company": 15})
        company = meta_doc.get("company") or company

    minutes_per_day = max(60, project_props.get_i32(_PK_MINUTES_PER_DAY) or 480)
    start_dt = project_props.get_date(_PK_PROJECT_START_DATE) or datetime(2026, 1, 5, 9, 0)

    raw_tasks = _read_tasks(cfb, project_props, info.version, xor_mask)
    raw_rels = _read_relations(cfb, raw_tasks, info.version, xor_mask)
    resources = _read_resources(cfb, project_props, info.version, xor_mask)

    # Skip synthetic UID 0 root summary row if present
    filtered_tasks = [
        t for t in raw_tasks if not (t.uid == 0 and t.outline_level == 0 and t.summary)
    ]
    id_map: Dict[int, int] = {}
    for idx, t in enumerate(filtered_tasks, start=1):
        id_map[t.uid] = t.uid if t.uid > 0 else idx

    deps_by_succ: Dict[int, List[Dependency]] = {}
    for pred_uid, succ_uid, link_type, lag_min in raw_rels:
        pred_id = id_map.get(pred_uid)
        succ_id = id_map.get(succ_uid)
        if not pred_id or not succ_id or pred_id == succ_id:
            continue
        lst = deps_by_succ.setdefault(succ_id, [])
        if not any(d.predecessor_id == pred_id for d in lst):
            lst.append(Dependency(predecessor_id=pred_id, link_type=link_type, lag_minutes=lag_min))

    min_outline = min((max(0, t.outline_level) for t in filtered_tasks), default=0)
    tasks: List[Task] = []
    for idx, t in enumerate(filtered_tasks, start=1):
        mapped_id = id_map[t.uid]
        raw_min = t.duration_min if t.duration_min is not None else float(minutes_per_day)
        is_milestone = t.milestone or (raw_min == 0 and not t.summary)
        dur_min = 0 if is_milestone else max(15, int(round(raw_min)))
        work_min = int(round(t.work_min)) if t.work_min is not None else dur_min
        tasks.append(
            Task(
                id=mapped_id,
                name=t.name or f"Task {mapped_id}",
                duration_minutes=dur_min,
                work_minutes=max(0, work_min),
                percent_complete=t.percent_complete,
                outline_level=max(0, t.outline_level - min_outline),
                milestone=is_milestone,
                summary=t.summary,
                schedule_mode=t.schedule_mode,
                constraint_type=t.constraint_type,
                constraint_date=t.constraint_date,
                deadline=t.deadline,
                priority=t.priority,
                notes=t.notes,
                dependencies=deps_by_succ.get(mapped_id, []),
                leveling_delay_minutes=t.leveling_delay_min,
                wbs=t.wbs or str(mapped_id),
            )
        )

    # Fallback: compute summary flags from outline levels if omitted
    for i in range(len(tasks) - 1):
        if tasks[i + 1].outline_level > tasks[i].outline_level:
            tasks[i].summary = True

    mapped_res_ids = {r.id for r in resources}
    raw_assignments = _read_assignments(
        cfb,
        project_props,
        set(id_map.keys()),
        mapped_res_ids,
        xor_mask,
    )
    assignments: List[Assignment] = []
    for idx, a in enumerate(raw_assignments, start=1):
        mapped_tid = id_map.get(a.task_id)
        if not mapped_tid or a.resource_id not in mapped_res_ids:
            continue
        assignments.append(
            Assignment(
                id=idx,
                task_id=mapped_tid,
                resource_id=a.resource_id,
                units=a.units,
                work_minutes=a.work_minutes,
                contour=a.contour,
            )
        )

    project = Project(
        title=title or fallback_title,
        author=author,
        company=company,
        start_date=start_dt,
        minutes_per_day=minutes_per_day,
        hours_per_day=minutes_per_day / 60.0,
        tasks=tasks,
        resources=resources,
        assignments=assignments,
        next_task_id=max((t.id for t in tasks), default=0) + 1,
        next_resource_id=max((r.id for r in resources), default=0) + 1,
        next_assignment_id=len(assignments) + 1,
    )
    std = default_standard_calendar()
    project.calendars[std.calendar_id] = std
    Scheduler(project).schedule()
    return project
