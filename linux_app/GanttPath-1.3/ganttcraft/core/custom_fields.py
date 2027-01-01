"""Task Custom Fields (up to 30 per project) & safe MS Project formula engine.

Implements a pure-Python tokenizer, recursive-descent parser, and sandboxed
evaluator (zero eval/exec) supporting standard arithmetic, comparison, logical,
string-concatenation operators, task/project/custom field references ([Field]),
optional leading `=`, and Microsoft Project custom field functions:
Conversion, Date/Time & Project Calendar, Math, Text, and General/Conditional.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from .calendar import Calendar, default_standard_calendar

MAX_CUSTOM_FIELDS = 30
CUSTOM_FIELD_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_ ]{0,49}$")

RESERVED_FIELD_NAMES: Set[str] = {
    "id",
    "uid",
    "unique id",
    "wbs",
    "name",
    "task name",
    "duration",
    "duration days",
    "duration minutes",
    "actual duration",
    "remaining duration",
    "baseline duration",
    "start",
    "finish",
    "early start",
    "early finish",
    "late start",
    "late finish",
    "actual start",
    "actual finish",
    "baseline start",
    "baseline finish",
    "deadline",
    "constraint",
    "constraint type",
    "constraint date",
    "slack",
    "total slack",
    "free slack",
    "percent complete",
    "% complete",
    "predecessors",
    "successors",
    "priority",
    "resources",
    "resource names",
    "work",
    "actual work",
    "remaining work",
    "fixed cost",
    "cost",
    "notes",
    "outline level",
    "outline number",
    "summary",
    "milestone",
    "critical",
    "missed deadline",
    "leveling delay",
    "schedule mode",
    "effort driven",
    "active",
    "type",
    "calendar",
    "project",
    "project name",
    "project start",
    "project finish",
    "status date",
    "hours per day",
    "minutes per day",
    "title",
    "author",
    "company",
    "text",
    "date",
    "flag",
    "number",
    "true",
    "false",
    "yes",
    "no",
    "null",
    "empty",
    "and",
    "or",
    "not",
    "xor",
    "mod",
}


class CustomFieldType(str, Enum):
    DATE = "date"
    DURATION = "duration"
    TEXT = "text"
    FLAG = "flag"
    NUMBER = "number"

    @property
    def label(self) -> str:
        return self.value.capitalize()


class SummaryRowAction(str, Enum):
    NONE = "none"
    FORMULA = "formula"
    SUM = "sum"
    AVERAGE = "average"
    MIN = "min"
    MAX = "max"
    COUNT = "count"
    ANY_YES = "any_yes"
    ALL_YES = "all_yes"

    @property
    def label(self) -> str:
        return SUMMARY_ROW_ACTION_LABELS[self]


SUMMARY_ROW_ACTION_LABELS: Dict[SummaryRowAction, str] = {
    SummaryRowAction.NONE: "None (Blank)",
    SummaryRowAction.FORMULA: "Compute Using Formula",
    SummaryRowAction.SUM: "Sum (Total of Subtasks)",
    SummaryRowAction.AVERAGE: "Average (Mean of Subtasks)",
    SummaryRowAction.MIN: "Minimum (Lowest / Earliest Subtask)",
    SummaryRowAction.MAX: "Maximum (Highest / Latest Subtask)",
    SummaryRowAction.COUNT: "Count (Number of Subtasks)",
    SummaryRowAction.ANY_YES: "Any Yes (Yes if Any Subtask is Yes)",
    SummaryRowAction.ALL_YES: "All Yes (Yes if Every Subtask is Yes)",
}


@dataclass
class CustomFieldDef:
    """User-defined task custom field with an optional MS Project formula."""

    field_id: str  # e.g. "cf1" .. "cf30"
    name: str
    field_type: CustomFieldType = CustomFieldType.TEXT
    formula: str = ""
    summary_action: SummaryRowAction = SummaryRowAction.NONE

    @property
    def column_id(self) -> str:
        return f"cf:{self.field_id}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_id": self.field_id,
            "name": self.name,
            "field_type": self.field_type.value,
            "formula": self.formula,
            "summary_action": self.summary_action.value,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "CustomFieldDef":
        ft_raw = str(raw.get("field_type") or "text").lower()
        try:
            ft = CustomFieldType(ft_raw)
        except ValueError:
            ft = CustomFieldType.TEXT
        sa_raw = str(raw.get("summary_action") or "none").lower()
        try:
            sa = SummaryRowAction(sa_raw)
        except ValueError:
            sa = SummaryRowAction.NONE
        return cls(
            field_id=str(raw.get("field_id") or "").strip(),
            name=str(raw.get("name") or "").strip(),
            field_type=ft,
            formula=str(raw.get("formula") or ""),
            summary_action=sa,
        )


def next_custom_field_id(existing: Sequence[CustomFieldDef]) -> str:
    used = {cf.field_id for cf in existing}
    for i in range(1, MAX_CUSTOM_FIELDS + 1):
        cand = f"cf{i}"
        if cand not in used:
            return cand
    return f"cf{len(existing) + 1}"


def validate_custom_field_name(
    name: str,
    existing: Sequence[CustomFieldDef],
    editing_id: Optional[str] = None,
) -> Optional[str]:
    """Return an error message string if invalid, or None when valid."""
    cleaned = name.strip()
    if not cleaned:
        return "Custom Field Name is required."
    if len(cleaned) > 50:
        return "Custom Field Name must be 50 characters or fewer."
    if not CUSTOM_FIELD_NAME_RE.match(cleaned):
        return (
            "Name must start with a letter and contain only letters, numbers, "
            "spaces, or underscores (no brackets or symbols)."
        )
    if "  " in cleaned:
        return "Custom Field Name cannot contain consecutive spaces."
    low = cleaned.lower()
    if low in RESERVED_FIELD_NAMES:
        return f"'{cleaned}' is a reserved project field name. Choose a different name."
    for cf in existing:
        if editing_id and cf.field_id == editing_id:
            continue
        if cf.name.strip().lower() == low:
            return f"A custom field named '{cf.name}' already exists in this project."
    return None


# ---------------------------------------------------------------------------
# Tokenizer & Recursive-Descent Parser
# ---------------------------------------------------------------------------


class FormulaError(ValueError):
    """Raised when a custom field formula cannot be parsed or evaluated."""


@dataclass(frozen=True)
class _Tok:
    kind: str  # NUM, STR, DATE, FIELD, IDENT, OP, LPAREN, RPAREN, COMMA, EOF
    value: Any
    pos: int


def _tokenize(src: str) -> List[_Tok]:
    text = src.strip()
    if text.startswith("="):
        text = text[1:].lstrip()
    tokens: List[_Tok] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(_Tok("LPAREN", "(", i))
            i += 1
            continue
        if ch == ")":
            tokens.append(_Tok("RPAREN", ")", i))
            i += 1
            continue
        if ch == ",":
            tokens.append(_Tok("COMMA", ",", i))
            i += 1
            continue
        # Two-character comparison operators
        if ch in ("<", ">", "!") and i + 1 < n and text[i : i + 2] in ("<=", ">=", "<>", "!="):
            tokens.append(_Tok("OP", text[i : i + 2], i))
            i += 2
            continue
        if ch in "+-*/\\^&=<>" :
            tokens.append(_Tok("OP", ch, i))
            i += 1
            continue
        # String literal "..." or '...' with doubled-quote escape
        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            buf: List[str] = []
            while j < n:
                if text[j] == quote:
                    if j + 1 < n and text[j + 1] == quote:
                        buf.append(quote)
                        j += 2
                    else:
                        break
                else:
                    buf.append(text[j])
                    j += 1
            if j >= n:
                raise FormulaError(f"Unterminated string literal at position {i + 1}.")
            tokens.append(_Tok("STR", "".join(buf), i))
            i = j + 1
            continue
        # Date literal #...#
        if ch == "#":
            j = text.find("#", i + 1)
            if j < 0:
                raise FormulaError(f"Unterminated date literal at position {i + 1}.")
            raw_date = text[i + 1 : j].strip()
            dt = _parse_date(raw_date)
            if dt is None:
                raise FormulaError(f"Invalid date literal '#{raw_date}#'.")
            tokens.append(_Tok("DATE", dt, i))
            i = j + 1
            continue
        # Field reference [...]
        if ch == "[":
            j = text.find("]", i + 1)
            if j < 0:
                raise FormulaError(f"Unterminated field reference at position {i + 1}.")
            fname = text[i + 1 : j].strip()
            if not fname:
                raise FormulaError(f"Empty field reference '[]' at position {i + 1}.")
            tokens.append(_Tok("FIELD", fname, i))
            i = j + 1
            continue
        # Number literal
        if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
            j = i
            has_dot = False
            while j < n and (text[j].isdigit() or (text[j] == "." and not has_dot)):
                if text[j] == ".":
                    has_dot = True
                j += 1
            if j < n and text[j] in ("e", "E"):
                k = j + 1
                if k < n and text[k] in ("+", "-"):
                    k += 1
                if k < n and text[k].isdigit():
                    while k < n and text[k].isdigit():
                        k += 1
                    j = k
            tokens.append(_Tok("NUM", float(text[i:j]), i))
            i = j
            continue
        # Identifier / keyword / function
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            tokens.append(_Tok("IDENT", text[i:j], i))
            i = j
            continue
        raise FormulaError(f"Unexpected character '{ch}' at position {i + 1}.")
    tokens.append(_Tok("EOF", None, n))
    return tokens


# AST node representations (simple tuples)
# ("lit", val), ("field", name), ("unop", op, node), ("binop", op, left, right), ("call", name_lower, [args])


class _Parser:
    def __init__(self, tokens: List[_Tok]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> _Tok:
        return self.tokens[self.pos]

    def advance(self) -> _Tok:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def match_op(self, ops: Set[str]) -> Optional[str]:
        tok = self.peek()
        if tok.kind == "OP" and tok.value in ops:
            self.advance()
            return str(tok.value)
        if tok.kind == "IDENT" and str(tok.value).lower() in ops:
            self.advance()
            return str(tok.value).lower()
        return None

    def parse(self) -> Any:
        if self.peek().kind == "EOF":
            raise FormulaError("Formula is empty.")
        node = self.parse_xor()
        if self.peek().kind != "EOF":
            tok = self.peek()
            raise FormulaError(f"Unexpected token '{tok.value}' at position {tok.pos + 1}.")
        return node

    def parse_xor(self) -> Any:
        node = self.parse_or()
        while self.match_op({"xor"}):
            node = ("binop", "xor", node, self.parse_or())
        return node

    def parse_or(self) -> Any:
        node = self.parse_and()
        while self.match_op({"or"}):
            node = ("binop", "or", node, self.parse_and())
        return node

    def parse_and(self) -> Any:
        node = self.parse_not()
        while self.match_op({"and"}):
            node = ("binop", "and", node, self.parse_not())
        return node

    def parse_not(self) -> Any:
        if self.match_op({"not"}):
            return ("unop", "not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self) -> Any:
        node = self.parse_concat()
        while True:
            op = self.match_op({"=", "<>", "!=", "<", "<=", ">", ">="})
            if not op:
                break
            node = ("binop", op, node, self.parse_concat())
        return node

    def parse_concat(self) -> Any:
        node = self.parse_add()
        while self.match_op({"&"}):
            node = ("binop", "&", node, self.parse_add())
        return node

    def parse_add(self) -> Any:
        node = self.parse_mod()
        while True:
            op = self.match_op({"+", "-"})
            if not op:
                break
            node = ("binop", op, node, self.parse_mod())
        return node

    def parse_mod(self) -> Any:
        node = self.parse_idiv()
        while self.match_op({"mod"}):
            node = ("binop", "mod", node, self.parse_idiv())
        return node

    def parse_idiv(self) -> Any:
        node = self.parse_mul()
        while self.match_op({"\\"}):
            node = ("binop", "\\", node, self.parse_mul())
        return node

    def parse_mul(self) -> Any:
        node = self.parse_unary()
        while True:
            op = self.match_op({"*", "/"})
            if not op:
                break
            node = ("binop", op, node, self.parse_unary())
        return node

    def parse_unary(self) -> Any:
        op = self.match_op({"+", "-"})
        if op:
            return ("unop", op, self.parse_unary())
        return self.parse_pow()

    def parse_pow(self) -> Any:
        node = self.parse_primary()
        if self.match_op({"^"}):
            return ("binop", "^", node, self.parse_unary())
        return node

    def parse_primary(self) -> Any:
        tok = self.peek()
        if tok.kind in ("NUM", "STR", "DATE"):
            self.advance()
            return ("lit", tok.value)
        if tok.kind == "FIELD":
            self.advance()
            return ("field", tok.value)
        if tok.kind == "LPAREN":
            self.advance()
            node = self.parse_xor()
            if self.peek().kind != "RPAREN":
                raise FormulaError("Missing closing parenthesis ')'.")
            self.advance()
            return node
        if tok.kind == "IDENT":
            self.advance()
            ident = str(tok.value)
            low = ident.lower()
            if self.peek().kind == "LPAREN":
                self.advance()
                args: List[Any] = []
                if self.peek().kind != "RPAREN":
                    while True:
                        args.append(self.parse_xor())
                        if self.peek().kind == "COMMA":
                            self.advance()
                        else:
                            break
                if self.peek().kind != "RPAREN":
                    raise FormulaError(f"Expected ')' after arguments to '{ident}'.")
                self.advance()
                return ("call", low, args)
            if low in ("true", "yes"):
                return ("lit", True)
            if low in ("false", "no"):
                return ("lit", False)
            if low in ("null", "empty", "nothing"):
                return ("lit", None)
            if low in ("now", "date", "time", "timer", "rnd"):
                return ("call", low, [])
            # Treat bare identifiers matching project/task field names gracefully
            return ("field", ident)
        raise FormulaError(f"Unexpected token '{tok.value}' at position {tok.pos + 1}.")


def parse_formula(formula: str) -> Any:
    """Validate and parse a formula string into an AST."""
    return _Parser(_tokenize(formula)).parse()


def validate_formula_syntax(formula: str) -> Optional[str]:
    """Return None if formula syntax is valid or empty, else a human-readable error."""
    if not formula.strip():
        return None
    try:
        parse_formula(formula)
        return None
    except FormulaError as exc:
        return str(exc)


# ---------------------------------------------------------------------------
# Type coercion & Date / Duration helpers
# ---------------------------------------------------------------------------


def _parse_date(val: Any) -> Optional[datetime]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day, 0, 0)
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        # Excel/Project serial date fallback (epoch 1899-12-30)
        try:
            return datetime(1899, 12, 30) + timedelta(days=float(val))
        except Exception:
            return None
    s = str(val).strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y",
        "%m/%d/%y",
        "%d-%b-%Y",
        "%b %d, %Y",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _to_num(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        return -1.0 if val else 0.0
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, datetime):
        return (val - datetime(1899, 12, 30)).total_seconds() / 86400.0
    if isinstance(val, date):
        return (datetime(val.year, val.month, val.day) - datetime(1899, 12, 30)).total_seconds() / 86400.0
    s = str(val).strip().replace(",", "").replace("$", "")
    if s.endswith("%"):
        try:
            return float(s[:-1])
        except ValueError:
            return default
    try:
        return float(s)
    except ValueError:
        return default


def _to_bool(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    s = str(val).strip().lower()
    if s in ("", "0", "false", "no", "null"):
        return False
    if s in ("true", "yes", "-1", "1"):
        return True
    return bool(s)


def _to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "True" if val else "False"
    if isinstance(val, datetime):
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%Y-%m-%d")
        return val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


_DUR_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(min|mins|minute|minutes|m|hr|hrs|hour|hours|h|day|days|d|wk|wks|week|weeks|w|mon|mo)?\s*$", re.I)


def _parse_duration_minutes(val: Any, hours_per_day: float = 8.0, days_per_week: int = 5) -> float:
    """Convert numeric minutes or strings like '3d', '16h', '2w', '90m' into minutes."""
    if val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    s = str(val).strip().lower()
    m = _DUR_RE.match(s)
    if not m:
        return _to_num(val, 0.0)
    amount = float(m.group(1))
    unit = (m.group(2) or "m").lower()
    mpd = max(1.0, hours_per_day * 60.0)
    if unit.startswith("m") and unit not in ("mon", "mo"):
        return amount
    if unit.startswith("h"):
        return amount * 60.0
    if unit.startswith("d"):
        return amount * mpd
    if unit.startswith("w"):
        return amount * mpd * max(1, days_per_week)
    if unit in ("mon", "mo"):
        return amount * mpd * 20.0
    return amount


def _is_numeric(val: Any) -> bool:
    if isinstance(val, bool) or val is None:
        return False
    if isinstance(val, (int, float)):
        return True
    s = str(val).strip().replace(",", "")
    if not s:
        return False
    try:
        float(s)
        return True
    except ValueError:
        return False


def _compare_values(left: Any, right: Any) -> int:
    if left is None and right is None:
        return 0
    if isinstance(left, (datetime, date)) or isinstance(right, (datetime, date)):
        ld = _parse_date(left)
        rd = _parse_date(right)
        if ld is not None and rd is not None:
            return -1 if ld < rd else (1 if ld > rd else 0)
    if isinstance(left, bool) and isinstance(right, bool):
        return -1 if left < right else (1 if left > right else 0)
    if _is_numeric(left) and _is_numeric(right):
        ln, rn = _to_num(left), _to_num(right)
        return -1 if ln < rn else (1 if ln > rn else 0)
    ls, rs = _to_str(left).lower(), _to_str(right).lower()
    return -1 if ls < rs else (1 if ls > rs else 0)


def _add_months(dt: datetime, months: int) -> datetime:
    total = (dt.year * 12 + (dt.month - 1)) + months
    ny, nm = divmod(total, 12)
    nm += 1
    # clamp day to month length
    if nm == 12:
        next_first = date(ny + 1, 1, 1)
    else:
        next_first = date(ny, nm + 1, 1)
    last_day = (next_first - timedelta(days=1)).day
    return dt.replace(year=ny, month=nm, day=min(dt.day, last_day))


def _date_add(interval: str, num: float, dt_val: Any) -> Optional[datetime]:
    dt = _parse_date(dt_val)
    if dt is None:
        return None
    iv = interval.strip().lower()
    n = int(round(num))
    if iv == "yyyy":
        return _add_months(dt, n * 12)
    if iv == "q":
        return _add_months(dt, n * 3)
    if iv == "m":
        return _add_months(dt, n)
    if iv in ("d", "y", "w"):
        return dt + timedelta(days=n)
    if iv == "ww":
        return dt + timedelta(weeks=n)
    if iv == "h":
        return dt + timedelta(hours=num)
    if iv == "n":
        return dt + timedelta(minutes=num)
    if iv == "s":
        return dt + timedelta(seconds=num)
    raise FormulaError(f"Unsupported DateAdd interval '{interval}'.")


def _date_diff(interval: str, d1_val: Any, d2_val: Any) -> float:
    d1 = _parse_date(d1_val)
    d2 = _parse_date(d2_val)
    if d1 is None or d2 is None:
        return 0.0
    iv = interval.strip().lower()
    delta = d2 - d1
    if iv == "yyyy":
        return float(d2.year - d1.year)
    if iv == "q":
        return float((d2.year - d1.year) * 4 + ((d2.month - 1) // 3 - (d1.month - 1) // 3))
    if iv == "m":
        return float((d2.year - d1.year) * 12 + (d2.month - d1.month))
    if iv in ("d", "y"):
        return float((d2.date() - d1.date()).days)
    if iv in ("w", "ww"):
        return float((d2.date() - d1.date()).days // 7)
    if iv == "h":
        return delta.total_seconds() / 3600.0
    if iv == "n":
        return delta.total_seconds() / 60.0
    if iv == "s":
        return delta.total_seconds()
    raise FormulaError(f"Unsupported DateDiff interval '{interval}'.")


def _date_part(interval: str, dt_val: Any) -> int:
    dt = _parse_date(dt_val)
    if dt is None:
        return 0
    iv = interval.strip().lower()
    if iv == "yyyy":
        return dt.year
    if iv == "q":
        return ((dt.month - 1) // 3) + 1
    if iv == "m":
        return dt.month
    if iv == "d":
        return dt.day
    if iv == "y":
        return dt.timetuple().tm_yday
    if iv == "w":
        # VBA weekday: 1=Sun .. 7=Sat
        return ((dt.weekday() + 1) % 7) + 1
    if iv == "ww":
        return dt.isocalendar().week
    if iv == "h":
        return dt.hour
    if iv == "n":
        return dt.minute
    if iv == "s":
        return dt.second
    raise FormulaError(f"Unsupported DatePart interval '{interval}'.")


def _format_value(val: Any, fmt: str = "") -> str:
    if val is None:
        return ""
    if not fmt:
        return _to_str(val)
    fl = fmt.lower()
    if isinstance(val, (datetime, date)) or fl in ("short date", "long date", "general date") or any(k in fl for k in ("yyyy", "mm", "dd", "hh", "nn")):
        dt = _parse_date(val)
        if dt is None:
            return _to_str(val)
        if fl == "short date":
            return dt.strftime("%Y-%m-%d")
        if fl == "long date":
            return dt.strftime("%B %d, %Y")
        if fl == "general date":
            return dt.strftime("%Y-%m-%d %H:%M")
        # Convert common VBA date tokens to strftime
        py_fmt = fmt
        py_fmt = re.sub(r"yyyy", "%Y", py_fmt, flags=re.I)
        py_fmt = re.sub(r"yy", "%y", py_fmt, flags=re.I)
        py_fmt = re.sub(r"mmmm", "%B", py_fmt, flags=re.I)
        py_fmt = re.sub(r"mmm", "%b", py_fmt, flags=re.I)
        py_fmt = re.sub(r"mm", "%m", py_fmt)
        py_fmt = re.sub(r"dddd", "%A", py_fmt, flags=re.I)
        py_fmt = re.sub(r"ddd", "%a", py_fmt, flags=re.I)
        py_fmt = re.sub(r"dd", "%d", py_fmt, flags=re.I)
        py_fmt = re.sub(r"hh", "%H", py_fmt, flags=re.I)
        py_fmt = re.sub(r"nn", "%M", py_fmt, flags=re.I)
        py_fmt = re.sub(r"ss", "%S", py_fmt, flags=re.I)
        return dt.strftime(py_fmt)
    num = _to_num(val, 0.0)
    if fl == "percent" or fl.endswith("%"):
        dec = len(fl.split(".")[1].rstrip("%")) if "." in fl else 2
        return f"{num * 100:.{dec}f}%"
    if fl == "currency" or fl.startswith("$"):
        dec = len(fl.split(".")[1]) if "." in fl else 2
        return f"${num:,.{dec}f}"
    if fl in ("standard", "fixed"):
        return f"{num:,.2f}" if fl == "standard" else f"{num:.2f}"
    if "." in fmt:
        dec = len(fmt.split(".", 1)[1].replace("#", "0"))
        if "," in fmt:
            return f"{num:,.{dec}f}"
        return f"{num:.{dec}f}"
    if fl in ("0", "#"):
        return f"{int(round(num))}"
    return _to_str(val)


# ---------------------------------------------------------------------------
# Sandboxed Evaluator
# ---------------------------------------------------------------------------


_MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
_WEEKDAY_NAMES = ["", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


class _Evaluator:
    def __init__(
        self,
        task: Any,
        project: Any,
        calendar: Calendar,
        custom_field_map: Dict[str, CustomFieldDef],
        visiting: Optional[Set[str]] = None,
    ) -> None:
        self.task = task
        self.project = project
        self.calendar = calendar
        self.hpd = float(getattr(project, "hours_per_day", 8.0) or 8.0)
        self.dpw = 5
        self.custom_field_map = custom_field_map
        self.visiting: Set[str] = set(visiting or ())

    def resolve_field(self, raw_name: str) -> Any:
        key = raw_name.strip().lower()
        t = self.task
        p = self.project

        # Custom field reference (cycle-protected)
        if key in self.custom_field_map:
            cf = self.custom_field_map[key]
            if cf.field_id in self.visiting:
                raise FormulaError(f"Circular custom field reference involving '{cf.name}'.")
            if not cf.formula.strip():
                return None
            return evaluate_custom_field(cf, t, p, self.calendar, self.visiting | {cf.field_id})

        mpd = max(1, getattr(p, "minutes_per_day", int(self.hpd * 60)))
        if key == "id":
            return t.id
        if key in ("uid", "unique id"):
            return t.id
        if key == "wbs":
            return t.wbs
        if key in ("name", "task name"):
            return t.name
        if key == "duration":
            return float(t.effective_duration_minutes())
        if key == "duration days":
            return round(t.effective_duration_minutes() / mpd, 4)
        if key == "duration minutes":
            return float(t.effective_duration_minutes())
        if key == "baseline duration":
            return float(t.baseline_duration_minutes) if t.baseline_duration_minutes is not None else None
        if key == "start" or key == "early start":
            return t.early_start
        if key == "finish" or key == "early finish":
            return t.early_finish
        if key == "late start":
            return t.late_start
        if key == "late finish":
            return t.late_finish
        if key == "baseline start":
            return t.baseline_start
        if key == "baseline finish":
            return t.baseline_finish
        if key == "actual start":
            return t.early_start if t.percent_complete > 0 else None
        if key == "actual finish":
            return t.early_finish if t.percent_complete >= 100 else None
        if key == "deadline":
            return t.deadline
        if key in ("constraint", "constraint type"):
            return t.constraint_type.label
        if key == "constraint date":
            return t.constraint_date
        if key in ("slack", "total slack"):
            return float(t.total_slack_minutes)
        if key == "free slack":
            return float(t.free_slack_minutes)
        if key in ("% complete", "percent complete"):
            return float(t.percent_complete)
        if key == "predecessors":
            return ", ".join(f"{d.predecessor_id}{d.link_type.value}" for d in t.dependencies)
        if key == "priority":
            return float(t.priority)
        if key in ("resources", "resource names"):
            names: List[str] = []
            for asn in p.task_assignments(t.id):
                res = p.get_resource(asn.resource_id)
                if res:
                    pct = int(round(asn.units * 100))
                    names.append(f"{res.name} ({pct}%)" if pct != 100 else res.name)
            return ", ".join(names)
        if key == "work":
            return float(t.work_minutes)
        if key == "actual work":
            return round(t.work_minutes * (t.percent_complete / 100.0), 2)
        if key == "remaining work":
            return round(t.work_minutes * (1.0 - t.percent_complete / 100.0), 2)
        if key == "fixed cost":
            return float(t.fixed_cost)
        if key == "cost":
            labor = 0.0
            for asn in p.task_assignments(t.id):
                res = p.get_resource(asn.resource_id)
                if res:
                    hours = (t.effective_duration_minutes() / 60.0) * asn.units
                    labor += hours * res.standard_rate + res.cost_per_use
            return round(float(t.fixed_cost) + labor, 2)
        if key == "notes":
            return t.notes
        if key == "outline level":
            return float(t.outline_level)
        if key == "summary":
            return bool(t.summary)
        if key == "milestone":
            return bool(t.milestone)
        if key == "critical":
            return bool(t.critical)
        if key == "missed deadline":
            return bool(t.missed_deadline)
        if key == "leveling delay":
            return float(t.leveling_delay_minutes)
        if key == "schedule mode":
            return t.schedule_mode.value
        if key == "effort driven":
            return bool(t.effort_driven)
        if key in ("project", "project name", "title"):
            return p.title
        if key == "project start":
            return p.start_date
        if key == "project finish":
            finishes = [tk.early_finish for tk in p.tasks if tk.early_finish is not None]
            return max(finishes) if finishes else p.start_date
        if key == "status date":
            return p.status_date
        if key == "hours per day":
            return float(self.hpd)
        if key == "minutes per day":
            return float(mpd)
        raise FormulaError(f"Unknown field '[{raw_name}]'.")

    def eval(self, node: Any) -> Any:
        kind = node[0]
        if kind == "lit":
            return node[1]
        if kind == "field":
            return self.resolve_field(node[1])
        if kind == "unop":
            op, arg = node[1], self.eval(node[2])
            if op == "+":
                return _to_num(arg)
            if op == "-":
                return -_to_num(arg)
            if op == "not":
                return not _to_bool(arg)
            raise FormulaError(f"Unknown unary operator '{op}'.")
        if kind == "binop":
            op, lnode, rnode = node[1], node[2], node[3]
            if op == "and":
                return _to_bool(self.eval(lnode)) and _to_bool(self.eval(rnode))
            if op == "or":
                return _to_bool(self.eval(lnode)) or _to_bool(self.eval(rnode))
            if op == "xor":
                return _to_bool(self.eval(lnode)) != _to_bool(self.eval(rnode))
            lv = self.eval(lnode)
            rv = self.eval(rnode)
            if op == "&":
                return _to_str(lv) + _to_str(rv)
            if op == "+":
                if isinstance(lv, (datetime, date)) and not isinstance(rv, (datetime, date)):
                    return _parse_date(lv) + timedelta(days=_to_num(rv))  # type: ignore[operator]
                if isinstance(lv, str) and isinstance(rv, str) and not (_is_numeric(lv) and _is_numeric(rv)):
                    return lv + rv
                return _to_num(lv) + _to_num(rv)
            if op == "-":
                ld = _parse_date(lv) if isinstance(lv, (datetime, date)) else None
                rd = _parse_date(rv) if isinstance(rv, (datetime, date)) else None
                if ld is not None and rd is not None:
                    return (ld - rd).total_seconds() / 86400.0
                if ld is not None and not isinstance(rv, (datetime, date)):
                    return ld - timedelta(days=_to_num(rv))
                return _to_num(lv) - _to_num(rv)
            if op == "*":
                return _to_num(lv) * _to_num(rv)
            if op == "/":
                denom = _to_num(rv)
                if denom == 0:
                    raise FormulaError("Division by zero.")
                return _to_num(lv) / denom
            if op == "\\":
                denom = int(round(_to_num(rv)))
                if denom == 0:
                    raise FormulaError("Integer division by zero.")
                return int(round(_to_num(lv))) // denom
            if op == "mod":
                denom = _to_num(rv)
                if denom == 0:
                    raise FormulaError("Modulo by zero.")
                return _to_num(lv) % denom
            if op == "^":
                return math.pow(_to_num(lv), _to_num(rv))
            cmp_res = _compare_values(lv, rv)
            if op == "=":
                return cmp_res == 0
            if op in ("<>", "!="):
                return cmp_res != 0
            if op == "<":
                return cmp_res < 0
            if op == "<=":
                return cmp_res <= 0
            if op == ">":
                return cmp_res > 0
            if op == ">=":
                return cmp_res >= 0
            raise FormulaError(f"Unknown operator '{op}'.")
        if kind == "call":
            return self._call(node[1], node[2])
        raise FormulaError(f"Unsupported AST node '{kind}'.")

    def _call(self, fn: str, arg_nodes: List[Any]) -> Any:
        # Short-circuit conditional functions
        if fn == "iif":
            if len(arg_nodes) != 3:
                raise FormulaError("IIf() expects exactly 3 arguments: IIf(condition, truePart, falsePart).")
            return self.eval(arg_nodes[1]) if _to_bool(self.eval(arg_nodes[0])) else self.eval(arg_nodes[2])
        if fn == "switch":
            if len(arg_nodes) < 2 or len(arg_nodes) % 2 != 0:
                raise FormulaError("Switch() expects pairs of (expression, value) arguments.")
            for i in range(0, len(arg_nodes), 2):
                if _to_bool(self.eval(arg_nodes[i])):
                    return self.eval(arg_nodes[i + 1])
            return None
        if fn == "choose":
            if len(arg_nodes) < 2:
                raise FormulaError("Choose() expects an index and at least one choice.")
            idx = int(round(_to_num(self.eval(arg_nodes[0]))))
            if 1 <= idx <= len(arg_nodes) - 1:
                return self.eval(arg_nodes[idx])
            return None
        if fn == "nz":
            val = self.eval(arg_nodes[0]) if arg_nodes else None
            if val is None or val == "":
                return self.eval(arg_nodes[1]) if len(arg_nodes) > 1 else ""
            return val

        args = [self.eval(a) for a in arg_nodes]

        def need(n: int) -> None:
            if len(args) < n:
                raise FormulaError(f"{fn}() expects at least {n} argument(s).")

        # --- Conversion Functions ---
        if fn == "asc":
            need(1)
            s = _to_str(args[0])
            return ord(s[0]) if s else 0
        if fn == "chr":
            need(1)
            return chr(max(0, int(_to_num(args[0]))))
        if fn == "cbool":
            need(1)
            return _to_bool(args[0])
        if fn == "cbyte":
            need(1)
            return max(0, min(255, int(round(_to_num(args[0])))))
        if fn in ("ccur", "cdbl", "cdec", "csng", "cvar"):
            need(1)
            return round(_to_num(args[0]), 4) if fn == "ccur" else _to_num(args[0])
        if fn in ("cint", "clng"):
            need(1)
            return int(round(_to_num(args[0])))
        if fn == "cdate":
            need(1)
            return _parse_date(args[0])
        if fn in ("cstr", "str"):
            need(1)
            return _to_str(args[0])
        if fn == "val":
            need(1)
            m = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)", _to_str(args[0]))
            return float(m.group(1)) if m else 0.0
        if fn == "hex":
            need(1)
            return format(int(round(_to_num(args[0]))), "X")
        if fn == "oct":
            need(1)
            return format(int(round(_to_num(args[0]))), "o")
        if fn == "isdate":
            need(1)
            return _parse_date(args[0]) is not None
        if fn in ("isnull", "isempty"):
            need(1)
            return args[0] is None or (fn == "isempty" and args[0] == "")
        if fn == "isnumeric":
            need(1)
            return _is_numeric(args[0])
        if fn == "iserror":
            return False

        # --- Project & Date/Time Functions ---
        if fn == "projdatediff":
            need(2)
            d1, d2 = _parse_date(args[0]), _parse_date(args[1])
            if d1 is None or d2 is None:
                return 0.0
            if d1 <= d2:
                return float(self.calendar.working_minutes_between(d1, d2))
            return -float(self.calendar.working_minutes_between(d2, d1))
        if fn == "projdateadd":
            need(2)
            dt = _parse_date(args[0])
            if dt is None:
                return None
            mins = int(round(_parse_duration_minutes(args[1], self.hpd, self.dpw)))
            if mins >= 0:
                return self.calendar.add_working_minutes(dt, mins)
            return self.calendar.subtract_working_minutes(dt, -mins)
        if fn == "projdatesub":
            need(2)
            dt = _parse_date(args[0])
            if dt is None:
                return None
            mins = int(round(_parse_duration_minutes(args[1], self.hpd, self.dpw)))
            if mins >= 0:
                return self.calendar.subtract_working_minutes(dt, mins)
            return self.calendar.add_working_minutes(dt, -mins)
        if fn == "projdateconv":
            need(1)
            dt = _parse_date(args[0])
            return _format_value(dt, "yyyy-mm-dd") if dt else ""
        if fn == "projdurvalue":
            need(1)
            return _parse_duration_minutes(args[0], self.hpd, self.dpw)
        if fn == "projdurconv":
            need(2)
            mins = _parse_duration_minutes(args[0], self.hpd, self.dpw)
            unit = _to_str(args[1]).strip().lower()
            mpd = max(1.0, self.hpd * 60.0)
            if unit in ("m", "min", "minutes", "3", "4", "35"):
                return f"{mins:g}m"
            if unit in ("h", "hr", "hours", "5", "6", "37"):
                return f"{mins / 60.0:g}h"
            if unit in ("w", "wk", "weeks", "9", "10", "41"):
                return f"{mins / (mpd * self.dpw):g}w"
            return f"{mins / mpd:g}d"
        if fn == "dateadd":
            need(3)
            return _date_add(_to_str(args[0]), _to_num(args[1]), args[2])
        if fn == "datediff":
            need(3)
            return _date_diff(_to_str(args[0]), args[1], args[2])
        if fn == "datepart":
            need(2)
            return _date_part(_to_str(args[0]), args[1])
        if fn == "dateserial":
            need(3)
            return datetime(int(_to_num(args[0])), int(_to_num(args[1])), int(_to_num(args[2])))
        if fn == "datevalue":
            need(1)
            dt = _parse_date(args[0])
            return datetime(dt.year, dt.month, dt.day) if dt else None
        if fn == "timeserial":
            need(3)
            return datetime(1900, 1, 1, int(_to_num(args[0])) % 24, int(_to_num(args[1])) % 60, int(_to_num(args[2])) % 60)
        if fn == "timevalue":
            need(1)
            dt = _parse_date(args[0])
            return dt.strftime("%H:%M:%S") if dt else "00:00:00"
        if fn == "year":
            need(1)
            dt = _parse_date(args[0])
            return dt.year if dt else 0
        if fn == "month":
            need(1)
            dt = _parse_date(args[0])
            return dt.month if dt else 0
        if fn == "day":
            need(1)
            dt = _parse_date(args[0])
            return dt.day if dt else 0
        if fn == "hour":
            need(1)
            dt = _parse_date(args[0])
            return dt.hour if dt else 0
        if fn == "minute":
            need(1)
            dt = _parse_date(args[0])
            return dt.minute if dt else 0
        if fn == "second":
            need(1)
            dt = _parse_date(args[0])
            return dt.second if dt else 0
        if fn == "weekday":
            need(1)
            dt = _parse_date(args[0])
            if dt is None:
                return 0
            first_day = int(_to_num(args[1])) if len(args) > 1 else 1
            vba_sun1 = ((dt.weekday() + 1) % 7) + 1
            return ((vba_sun1 - first_day) % 7) + 1
        if fn == "weekdayname":
            need(1)
            idx = int(_to_num(args[0]))
            abbrev = _to_bool(args[1]) if len(args) > 1 else False
            if 1 <= idx <= 7:
                return _WEEKDAY_NAMES[idx][:3] if abbrev else _WEEKDAY_NAMES[idx]
            return ""
        if fn == "monthname":
            need(1)
            idx = int(_to_num(args[0]))
            abbrev = _to_bool(args[1]) if len(args) > 1 else False
            if 1 <= idx <= 12:
                return _MONTH_NAMES[idx][:3] if abbrev else _MONTH_NAMES[idx]
            return ""
        if fn == "date":
            now = datetime.now()
            return datetime(now.year, now.month, now.day)
        if fn == "now":
            return datetime.now()
        if fn == "time":
            return datetime.now().strftime("%H:%M:%S")
        if fn == "timer":
            now = datetime.now()
            return now.hour * 3600 + now.minute * 60 + now.second

        # --- Math Functions ---
        if fn == "abs":
            need(1)
            return abs(_to_num(args[0]))
        if fn == "atn":
            need(1)
            return math.atan(_to_num(args[0]))
        if fn == "cos":
            need(1)
            return math.cos(_to_num(args[0]))
        if fn == "sin":
            need(1)
            return math.sin(_to_num(args[0]))
        if fn == "tan":
            need(1)
            return math.tan(_to_num(args[0]))
        if fn == "exp":
            need(1)
            return math.exp(_to_num(args[0]))
        if fn == "fix":
            need(1)
            return math.trunc(_to_num(args[0]))
        if fn == "int":
            need(1)
            return math.floor(_to_num(args[0]))
        if fn == "log":
            need(1)
            v = _to_num(args[0])
            if v <= 0:
                raise FormulaError("Log() requires a positive number.")
            return math.log(v)
        if fn == "rnd":
            return random.random()
        if fn == "round":
            need(1)
            dec = int(_to_num(args[1])) if len(args) > 1 else 0
            return round(_to_num(args[0]), dec)
        if fn == "sgn":
            need(1)
            v = _to_num(args[0])
            return 1 if v > 0 else (-1 if v < 0 else 0)
        if fn == "sqr":
            need(1)
            v = _to_num(args[0])
            if v < 0:
                raise FormulaError("Sqr() requires a non-negative number.")
            return math.sqrt(v)
        if fn == "min":
            return min(_to_num(a) for a in args) if args else 0.0
        if fn == "max":
            return max(_to_num(a) for a in args) if args else 0.0

        # --- Text Functions ---
        if fn == "len":
            need(1)
            return len(_to_str(args[0]))
        if fn == "mid":
            need(2)
            s = _to_str(args[0])
            start = max(1, int(_to_num(args[1]))) - 1
            if len(args) >= 3:
                length = max(0, int(_to_num(args[2])))
                return s[start : start + length]
            return s[start:]
        if fn == "left":
            need(2)
            s = _to_str(args[0])
            n = max(0, int(_to_num(args[1])))
            return s[:n]
        if fn == "right":
            need(2)
            s = _to_str(args[0])
            n = max(0, int(_to_num(args[1])))
            return s[-n:] if n > 0 else ""
        if fn == "trim":
            need(1)
            return _to_str(args[0]).strip()
        if fn == "ltrim":
            need(1)
            return _to_str(args[0]).lstrip()
        if fn == "rtrim":
            need(1)
            return _to_str(args[0]).rstrip()
        if fn == "ucase":
            need(1)
            return _to_str(args[0]).upper()
        if fn == "lcase":
            need(1)
            return _to_str(args[0]).lower()
        if fn == "instr":
            need(2)
            if isinstance(args[0], (int, float)) and len(args) >= 3:
                start = max(1, int(_to_num(args[0]))) - 1
                hay, needle = _to_str(args[1]), _to_str(args[2])
                cmp_mode = int(_to_num(args[3])) if len(args) >= 4 else 1
            else:
                start = 0
                hay, needle = _to_str(args[0]), _to_str(args[1])
                cmp_mode = int(_to_num(args[2])) if len(args) >= 3 else 1
            if cmp_mode == 1:
                idx = hay.lower().find(needle.lower(), start)
            else:
                idx = hay.find(needle, start)
            return idx + 1 if idx >= 0 else 0
        if fn == "instrrev":
            need(2)
            hay, needle = _to_str(args[0]), _to_str(args[1])
            start = int(_to_num(args[2])) if len(args) >= 3 and _to_num(args[2]) > 0 else len(hay)
            idx = hay.lower().rfind(needle.lower(), 0, start)
            return idx + 1 if idx >= 0 else 0
        if fn == "replace":
            need(3)
            s, find, repl = _to_str(args[0]), _to_str(args[1]), _to_str(args[2])
            if not find:
                return s
            start = max(1, int(_to_num(args[3]))) - 1 if len(args) >= 4 else 0
            count = int(_to_num(args[4])) if len(args) >= 5 else -1
            target = s[start:]
            return target.replace(find, repl, count) if count >= 0 else target.replace(find, repl)
        if fn == "strcomp":
            need(2)
            s1, s2 = _to_str(args[0]), _to_str(args[1])
            cmp_mode = int(_to_num(args[2])) if len(args) >= 3 else 0
            if cmp_mode == 1:
                s1, s2 = s1.lower(), s2.lower()
            return -1 if s1 < s2 else (1 if s1 > s2 else 0)
        if fn == "strconv":
            need(2)
            s = _to_str(args[0])
            conv = int(_to_num(args[1]))
            if conv == 1:
                return s.upper()
            if conv == 2:
                return s.lower()
            if conv == 3:
                return s.title()
            return s
        if fn == "strreverse":
            need(1)
            return _to_str(args[0])[::-1]
        if fn == "space":
            need(1)
            return " " * max(0, int(_to_num(args[0])))
        if fn == "string":
            need(2)
            n = max(0, int(_to_num(args[0])))
            ch = chr(int(_to_num(args[1]))) if isinstance(args[1], (int, float)) else (_to_str(args[1])[:1] or " ")
            return ch * n
        if fn == "format":
            need(1)
            return _format_value(args[0], _to_str(args[1]) if len(args) > 1 else "")

        raise FormulaError(f"Unknown function '{fn}'.")


def evaluate_custom_field(
    cf: CustomFieldDef,
    task: Any,
    project: Any,
    calendar: Optional[Calendar] = None,
    visiting: Optional[Set[str]] = None,
) -> Any:
    """Evaluate a custom field formula for a single task and return its raw value."""
    if not cf.formula.strip():
        return None
    cal = calendar or project.calendars.get(getattr(project, "default_calendar_id", "standard"))
    if not isinstance(cal, Calendar):
        cal = default_standard_calendar()
    cf_map: Dict[str, CustomFieldDef] = {
        c.name.strip().lower(): c for c in getattr(project, "custom_fields", [])
    }
    ast = parse_formula(cf.formula)
    ev = _Evaluator(task, project, cal, cf_map, visiting or {cf.field_id})
    return ev.eval(ast)


def format_custom_field_value(
    cf: CustomFieldDef,
    raw_value: Any,
    duration_unit: str = "days",
    hours_per_day: float = 8.0,
    days_per_week: int = 5,
) -> str:
    """Format an evaluated custom field value according to its declared Field Type."""
    if raw_value is None or raw_value == "":
        return "No" if cf.field_type == CustomFieldType.FLAG else ""
    if cf.field_type == CustomFieldType.FLAG:
        return "Yes" if _to_bool(raw_value) else "No"
    if cf.field_type == CustomFieldType.DATE:
        dt = _parse_date(raw_value)
        if dt is None:
            return _to_str(raw_value)
        return dt.strftime("%Y-%m-%d") if (dt.hour == 0 and dt.minute == 0) else dt.strftime("%Y-%m-%d %H:%M")
    if cf.field_type == CustomFieldType.DURATION:
        mins = _parse_duration_minutes(raw_value, hours_per_day, days_per_week)
        hpd = max(0.5, hours_per_day)
        if duration_unit == "minutes":
            return f"{mins:g}m"
        if duration_unit == "hours":
            return f"{mins / 60.0:.1f}h".replace(".0h", "h")
        if duration_unit == "weeks":
            return f"{mins / (hpd * 60.0 * max(1, days_per_week)):.2f}".rstrip("0").rstrip(".") + "w"
        return f"{mins / (hpd * 60.0):.2f}".rstrip("0").rstrip(".") + "d"
    if cf.field_type == CustomFieldType.NUMBER:
        num = _to_num(raw_value)
        if float(num).is_integer():
            return str(int(num))
        return f"{num:.2f}".rstrip("0").rstrip(".")
    return _to_str(raw_value)


def _descendant_leaf_tasks(summary_task: Any, project: Any) -> List[Any]:
    """Return non-summary descendant tasks under a summary task using outline_level."""
    tasks = list(getattr(project, "tasks", []))
    try:
        idx = next(i for i, tk in enumerate(tasks) if tk.id == summary_task.id)
    except StopIteration:
        return []
    base_level = getattr(summary_task, "outline_level", 0)
    desc: List[Any] = []
    for tk in tasks[idx + 1 :]:
        if getattr(tk, "outline_level", 0) <= base_level:
            break
        if not getattr(tk, "summary", False):
            desc.append(tk)
    return desc


def evaluate_summary_rollup(
    cf: CustomFieldDef,
    subtasks: Sequence[Any],
    project: Any,
    duration_unit: str = "days",
    hours_per_day: float = 8.0,
    days_per_week: int = 5,
    calendar: Optional[Calendar] = None,
) -> str:
    """Compute and format a summary row value across the given leaf subtasks."""
    action = cf.summary_action
    if action == SummaryRowAction.NONE:
        return ""
    if not cf.formula.strip() and action != SummaryRowAction.COUNT:
        return ""
    if not subtasks:
        return "0" if action == SummaryRowAction.COUNT else ""

    raw_vals: List[Any] = []
    for st in subtasks:
        if not cf.formula.strip():
            continue
        try:
            val = evaluate_custom_field(cf, st, project, calendar=calendar)
        except FormulaError:
            return "#ERR"
        if val is not None and val != "":
            raw_vals.append(val)

    if action == SummaryRowAction.COUNT:
        if not cf.formula.strip():
            return str(len(subtasks))
        return str(len(raw_vals))

    if not raw_vals:
        return ""

    if action == SummaryRowAction.ANY_YES:
        return "Yes" if any(_to_bool(v) for v in raw_vals) else "No"
    if action == SummaryRowAction.ALL_YES:
        return "Yes" if all(_to_bool(v) for v in raw_vals) else "No"

    # Date rollup for Min / Max / Average
    if cf.field_type == CustomFieldType.DATE:
        dates = [d for d in (_parse_date(v) for v in raw_vals) if d is not None]
        if not dates:
            return ""
        if action == SummaryRowAction.MIN:
            return format_custom_field_value(cf, min(dates), duration_unit, hours_per_day, days_per_week)
        if action == SummaryRowAction.MAX:
            return format_custom_field_value(cf, max(dates), duration_unit, hours_per_day, days_per_week)
        if action == SummaryRowAction.AVERAGE:
            avg_ts = sum(d.timestamp() for d in dates) / len(dates)
            return format_custom_field_value(
                cf, datetime.fromtimestamp(avg_ts), duration_unit, hours_per_day, days_per_week
            )
        return ""

    # Duration rollup (convert every value to minutes first)
    if cf.field_type == CustomFieldType.DURATION:
        mins_list = [_parse_duration_minutes(v, hours_per_day, days_per_week) for v in raw_vals]
        if not mins_list:
            return ""
        if action == SummaryRowAction.SUM:
            res = sum(mins_list)
        elif action == SummaryRowAction.AVERAGE:
            res = sum(mins_list) / len(mins_list)
        elif action == SummaryRowAction.MIN:
            res = min(mins_list)
        elif action == SummaryRowAction.MAX:
            res = max(mins_list)
        else:
            return ""
        return format_custom_field_value(cf, res, duration_unit, hours_per_day, days_per_week)

    # Numeric / Text / Flag numeric fallback
    nums: List[float] = []
    for v in raw_vals:
        if isinstance(v, bool):
            nums.append(1.0 if v else 0.0)
        elif _is_numeric(v):
            nums.append(_to_num(v))
    if action in (SummaryRowAction.SUM, SummaryRowAction.AVERAGE):
        if not nums:
            return ""
        res_num = sum(nums) if action == SummaryRowAction.SUM else (sum(nums) / len(nums))
        if cf.field_type == CustomFieldType.NUMBER:
            return format_custom_field_value(cf, res_num, duration_unit, hours_per_day, days_per_week)
        return str(int(res_num)) if float(res_num).is_integer() else f"{res_num:.2f}".rstrip("0").rstrip(".")

    if action in (SummaryRowAction.MIN, SummaryRowAction.MAX):
        if nums and len(nums) == len(raw_vals):
            res_num = min(nums) if action == SummaryRowAction.MIN else max(nums)
            if cf.field_type == CustomFieldType.NUMBER:
                return format_custom_field_value(cf, res_num, duration_unit, hours_per_day, days_per_week)
            return str(int(res_num)) if float(res_num).is_integer() else f"{res_num:.2f}".rstrip("0").rstrip(".")
        strs = [_to_str(v) for v in raw_vals]
        return min(strs) if action == SummaryRowAction.MIN else max(strs)

    return ""


def evaluate_and_format_custom_field(
    cf: CustomFieldDef,
    task: Any,
    project: Any,
    duration_unit: str = "days",
    hours_per_day: float = 8.0,
    days_per_week: int = 5,
    calendar: Optional[Calendar] = None,
) -> str:
    """Safely evaluate and format a custom field, honoring Summary Row actions on summary tasks."""
    if getattr(task, "summary", False):
        if cf.summary_action == SummaryRowAction.NONE:
            return ""
        if cf.summary_action != SummaryRowAction.FORMULA:
            return evaluate_summary_rollup(
                cf,
                _descendant_leaf_tasks(task, project),
                project,
                duration_unit=duration_unit,
                hours_per_day=hours_per_day,
                days_per_week=days_per_week,
                calendar=calendar,
            )
    if not cf.formula.strip():
        return "No" if cf.field_type == CustomFieldType.FLAG else ""
    try:
        raw = evaluate_custom_field(cf, task, project, calendar=calendar)
        return format_custom_field_value(cf, raw, duration_unit, hours_per_day, days_per_week)
    except FormulaError:
        return "#ERR"
