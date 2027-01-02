"""Clean-room MS Project XML (MSPDI 2007 / mspdi_pj12.xsd) importer and exporter."""

from __future__ import annotations

import base64
import json
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from ..core.calendar import Calendar, CalendarException, STANDARD_SHIFTS, TimeRange, default_standard_calendar
from ..core.custom_fields import (
    CustomFieldDef,
    CustomFieldType,
    MAX_CUSTOM_FIELDS,
    SummaryRowAction,
    evaluate_custom_field,
)
from ..core.models import (
    Assignment,
    BaselineRecord,
    BaselineTaskSnapshot,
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

MSP_NS = "http://schemas.microsoft.com/project"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
MSP_SCHEMA_LOCATION = f"{MSP_NS} http://schemas.microsoft.com/project/2007/mspdi_pj12.xsd"

# MSPDI LinkType integers: 0=FF, 1=FS, 2=SF, 3=SS
INT_TO_LINK = {0: LinkType.FF, 1: LinkType.FS, 2: LinkType.SF, 3: LinkType.SS}
LINK_TO_INT = {v: k for k, v in INT_TO_LINK.items()}

# MSPDI ConstraintType integers (0..7)
INT_TO_CONSTRAINT = {
    0: ConstraintType.ASAP,
    1: ConstraintType.ALAP,
    2: ConstraintType.MSO,
    3: ConstraintType.MFO,
    4: ConstraintType.SNET,
    5: ConstraintType.SNLT,
    6: ConstraintType.FNET,
    7: ConstraintType.FNLT,
}
CONSTRAINT_TO_INT = {v: k for k, v in INT_TO_CONSTRAINT.items()}

# MSPDI Task Type: 0=Fixed Units, 1=Fixed Duration, 2=Fixed Work
INT_TO_MODE = {
    0: ScheduleMode.FIXED_UNITS,
    1: ScheduleMode.FIXED_DURATION,
    2: ScheduleMode.FIXED_WORK,
}
MODE_TO_INT = {v: k for k, v in INT_TO_MODE.items()}

# MSPDI Resource Type: 0=Material, 1=Work, 2=Cost
INT_TO_RES_TYPE = {0: ResourceType.MATERIAL, 1: ResourceType.WORK, 2: ResourceType.COST}
RES_TYPE_TO_INT = {v: k for k, v in INT_TO_RES_TYPE.items()}

# MSPDI Assignment WorkContour: 0=Flat, 1=Back Loaded, 2=Front Loaded, 6=Bell
INT_TO_CONTOUR = {
    0: ContourType.FLAT,
    1: ContourType.BACK_LOADED,
    2: ContourType.FRONT_LOADED,
    6: ContourType.BELL,
}
CONTOUR_TO_INT = {v: k for k, v in INT_TO_CONTOUR.items()}

# MSPDI DurationFormat: 3=m, 5=h, 7=d, 9=w, 11=mo
UNIT_TO_DURATION_FORMAT = {"minutes": 3, "hours": 5, "days": 7, "weeks": 9}

# MSPDI DayType: 1=Sun, 2=Mon, 3=Tue, 4=Wed, 5=Thu, 6=Fri, 7=Sat (0=Exception)
def _py_weekday_to_msp_daytype(py_weekday: int) -> int:
    return 1 if py_weekday == 6 else py_weekday + 2


def _msp_daytype_to_py_weekday(day_type: int) -> Optional[int]:
    if day_type == 1:
        return 6
    if 2 <= day_type <= 7:
        return day_type - 2
    return None


_ISO_DUR_RE = re.compile(
    r"^(-)?P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$"
)
_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_GP_CF_PI_RE = re.compile(r"<\?ganttpath-custom-fields\s+([A-Za-z0-9+/=\s]+)\?>")

# Official Microsoft Project PjField / MSPDI FieldIDs for Task Custom Fields
_MSP_TEXT_FIELDS: List[Tuple[int, str]] = [
    (188743731, "Text1"),
    (188743734, "Text2"),
    (188743737, "Text3"),
    (188743740, "Text4"),
    (188743743, "Text5"),
    (188743746, "Text6"),
    (188743747, "Text7"),
    (188743748, "Text8"),
    (188743749, "Text9"),
    (188743750, "Text10"),
    *[(188743997 + i, f"Text{11 + i}") for i in range(20)],
]
_MSP_NUMBER_FIELDS: List[Tuple[int, str]] = [
    *[(188743767 + i, f"Number{1 + i}") for i in range(5)],
    *[(188743982 + i, f"Number{6 + i}") for i in range(15)],
]
_MSP_DATE_FIELDS: List[Tuple[int, str]] = [
    *[(188743945 + i, f"Date{1 + i}") for i in range(10)],
]
_MSP_DURATION_FIELDS: List[Tuple[int, str]] = [
    *[(188743783 + i, f"Duration{1 + i}") for i in range(3)],
    *[(188743955 + i, f"Duration{4 + i}") for i in range(7)],
]
_MSP_FLAG_FIELDS: List[Tuple[int, str]] = [
    *[(188743752 + i, f"Flag{1 + i}") for i in range(10)],
    *[(188743972 + i, f"Flag{11 + i}") for i in range(10)],
]

_MSP_FIELD_POOLS: Dict[CustomFieldType, List[Tuple[int, str]]] = {
    CustomFieldType.TEXT: _MSP_TEXT_FIELDS,
    CustomFieldType.NUMBER: _MSP_NUMBER_FIELDS,
    CustomFieldType.DATE: _MSP_DATE_FIELDS,
    CustomFieldType.DURATION: _MSP_DURATION_FIELDS,
    CustomFieldType.FLAG: _MSP_FLAG_FIELDS,
}

# MSPDI ExtendedAttribute CalculationType: 0=None, 1=Rollup, 2=Calculation
# MSPDI ExtendedAttribute RollupType: 0=Max/OR, 1=Min/AND, 2=CountAll, 3=Sum, 4=Avg
_SUMMARY_TO_MSP_ROLLUP: Dict[SummaryRowAction, Tuple[int, int]] = {
    SummaryRowAction.NONE: (0, 0),
    SummaryRowAction.FORMULA: (2, 0),
    SummaryRowAction.SUM: (1, 3),
    SummaryRowAction.AVERAGE: (1, 4),
    SummaryRowAction.MIN: (1, 1),
    SummaryRowAction.MAX: (1, 0),
    SummaryRowAction.COUNT: (1, 2),
    SummaryRowAction.ANY_YES: (1, 0),
    SummaryRowAction.ALL_YES: (1, 1),
}


def _clean_xml_text(value: str) -> str:
    """Strip illegal XML 1.0 control characters so MS Project never rejects text fields."""
    return _XML_CTRL_RE.sub("", value or "")


def _allocate_msp_custom_fields(
    custom_fields: List[CustomFieldDef],
) -> List[Tuple[CustomFieldDef, int, str, CustomFieldType]]:
    """Assign each GanttPath custom field a unique, official MS Project Task FieldID."""
    used_ids: set[int] = set()
    allocated: List[Tuple[CustomFieldDef, int, str, CustomFieldType]] = []
    for cf in custom_fields[:MAX_CUSTOM_FIELDS]:
        assigned: Optional[Tuple[int, str, CustomFieldType]] = None
        for fid, fname in _MSP_FIELD_POOLS.get(cf.field_type, _MSP_TEXT_FIELDS):
            if fid not in used_ids:
                assigned = (fid, fname, cf.field_type)
                break
        if assigned is None:
            # Overflow beyond MS Project's native slot count (e.g. >10 Dates) maps to Text1..Text30
            for fid, fname in _MSP_TEXT_FIELDS:
                if fid not in used_ids:
                    assigned = (fid, fname, CustomFieldType.TEXT)
                    break
        if assigned is not None:
            used_ids.add(assigned[0])
            allocated.append((cf, assigned[0], assigned[1], assigned[2]))
    return allocated


def _format_msp_cf_value(val: Any, msp_type: CustomFieldType) -> Optional[str]:
    """Format an evaluated GanttPath custom field value for MS Project MSPDI XML."""
    if val is None or val == "":
        return None
    s = _clean_xml_text(str(val))
    if s.startswith("#"):
        return None
    if msp_type == CustomFieldType.FLAG:
        if isinstance(val, bool):
            return "1" if val else "0"
        return "1" if s.strip().lower() in ("1", "true", "yes", "y") else "0"
    if msp_type == CustomFieldType.DATE:
        if isinstance(val, datetime):
            return _fmt_dt(val)
        if isinstance(val, date):
            return f"{val.isoformat()}T09:00:00"
        parsed = _parse_dt(s)
        return _fmt_dt(parsed) if parsed else None
    if msp_type == CustomFieldType.DURATION:
        if isinstance(val, (int, float)):
            return format_iso_duration(int(round(float(val))))
        if _ISO_DUR_RE.match(s):
            return s
        return format_iso_duration(parse_iso_duration_minutes(s))
    if msp_type == CustomFieldType.NUMBER:
        try:
            num = float(val)
            return str(int(num)) if num.is_integer() else f"{num:.6f}".rstrip("0").rstrip(".")
        except (TypeError, ValueError):
            return None
    if isinstance(val, datetime):
        return _fmt_dt(val)
    if isinstance(val, bool):
        return "Yes" if val else "No"
    return s


def _encode_cf_pi(custom_fields: List[CustomFieldDef]) -> str:
    payload = [
        {
            "id": cf.field_id,
            "name": cf.name,
            "type": cf.field_type.value,
            "summary": cf.summary_action.value,
            "formula": cf.formula,
        }
        for cf in custom_fields[:MAX_CUSTOM_FIELDS]
    ]
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def _decode_cf_pi(xml_text: str) -> List[CustomFieldDef]:
    match = _GP_CF_PI_RE.search(xml_text)
    if not match:
        return []
    try:
        data = json.loads(base64.b64decode("".join(match.group(1).split())).decode("utf-8"))
        if not isinstance(data, list):
            return []
        result: List[CustomFieldDef] = []
        for item in data:
            if len(result) >= MAX_CUSTOM_FIELDS or not isinstance(item, dict):
                break
            fid = str(item.get("id") or "").strip()
            fname = str(item.get("name") or "").strip()
            if not fid or not fname:
                continue
            try:
                ftype = CustomFieldType(str(item.get("type") or "text").strip().lower())
            except ValueError:
                ftype = CustomFieldType.TEXT
            try:
                sact = SummaryRowAction(str(item.get("summary") or "none").strip().lower())
            except ValueError:
                sact = SummaryRowAction.NONE
            result.append(
                CustomFieldDef(
                    field_id=fid,
                    name=fname,
                    field_type=ftype,
                    formula=str(item.get("formula") or ""),
                    summary_action=sact,
                )
            )
        return result
    except (ValueError, UnicodeDecodeError, TypeError):
        return []


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _child_text(elem: ET.Element, name: str, default: str = "") -> str:
    for child in elem:
        if _local_tag(child.tag) == name and child.text is not None:
            return child.text.strip()
    return default


def _child_elem(elem: ET.Element, name: str) -> Optional[ET.Element]:
    for child in elem:
        if _local_tag(child.tag) == name:
            return child
    return None


def parse_iso_duration_minutes(raw: str) -> int:
    """Parse an ISO-8601 duration (PT8H0M0S, P1DT2H, -PT30M, etc.) into minutes."""
    if not raw:
        return 0
    match = _ISO_DUR_RE.match(raw.strip())
    if not match:
        return 0
    sign = -1 if match.group(1) else 1
    days = int(match.group(2) or 0)
    hours = int(match.group(3) or 0)
    minutes = int(match.group(4) or 0)
    seconds = float(match.group(5) or 0.0)
    total = days * 1440 + hours * 60 + minutes + (1 if seconds >= 30.0 else 0)
    return sign * total


def format_iso_duration(minutes: int) -> str:
    """Format minutes into MSPDI xsd:duration (PT{H}H{M}M0S)."""
    total = max(0, int(round(minutes)))
    hours, mins = divmod(total, 60)
    return f"PT{hours}H{mins}M0S"


def _parse_dt(raw: str) -> Optional[datetime]:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", ""))
    except ValueError:
        return None


def _fmt_dt(dt: Optional[datetime]) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S") if dt else ""


def _fmt_time(hour: int, minute: int = 0) -> str:
    return f"{hour:02d}:{minute:02d}:00"


def _safe_int(raw: str, default: int = 0) -> int:
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return default


def _safe_float(raw: str, default: float = 0.0) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _compute_outline_number(wbs: str, outline_level: int, fallback_id: int) -> str:
    return wbs if wbs else str(fallback_id)


def import_msp_xml(xml_text: str) -> Project:
    """Parse an MS Project XML (MSPDI 2007) document into a GanttPath Project."""
    root = ET.fromstring(xml_text)
    pi_custom_fields = _decode_cf_pi(xml_text)
    project = Project(
        title=_child_text(root, "Title") or _child_text(root, "Name") or "Imported Project",
        author=_child_text(root, "Author"),
        company=_child_text(root, "Company"),
        start_date=_parse_dt(_child_text(root, "StartDate")) or datetime(2026, 1, 5, 9, 0),
        status_date=_parse_dt(_child_text(root, "StatusDate")),
        schedule_from_start=_child_text(root, "ScheduleFromStart", "1") != "0",
        notes=_child_text(root, "Notes"),
    )
    std = default_standard_calendar()
    project.calendars[std.calendar_id] = std

    minutes_per_day = max(60, _safe_int(_child_text(root, "MinutesPerDay"), 480))
    project.minutes_per_day = minutes_per_day
    project.hours_per_day = minutes_per_day / 60.0
    project.critical_slack_threshold_minutes = _safe_int(
        _child_text(root, "CriticalSlackLimit"), 0
    ) // 10

    cal_uid_to_id: Dict[str, str] = {"1": std.calendar_id}

    # Parse sections
    for section in root:
        sname = _local_tag(section.tag)

        if sname == "Calendars":
            for c_el in section:
                if _local_tag(c_el.tag) != "Calendar":
                    continue
                cal_uid = _child_text(c_el, "UID")
                cal_name = _child_text(c_el, "Name") or f"Calendar {cal_uid}"
                if not cal_uid:
                    continue
                is_base = _child_text(c_el, "IsBaseCalendar", "1") == "1"
                cal_id = "standard" if (cal_uid == "1" or cal_name.lower() == "standard") else f"cal_{cal_uid}"
                cal = Calendar(calendar_id=cal_id, name=cal_name)
                cal.weekly_ranges = {d: list(STANDARD_SHIFTS) for d in range(5)}
                cal_uid_to_id[cal_uid] = cal_id

                wdays_el = _child_elem(c_el, "WeekDays")
                if wdays_el is not None:
                    for wd_el in wdays_el:
                        if _local_tag(wd_el.tag) != "WeekDay":
                            continue
                        day_type = _safe_int(_child_text(wd_el, "DayType"), -1)
                        is_working = _child_text(wd_el, "DayWorking", "1") == "1"
                        if day_type == 0:
                            # Exception date range (holiday)
                            tp_el = _child_elem(wd_el, "TimePeriod")
                            if tp_el is not None and not is_working:
                                fdt = _parse_dt(_child_text(tp_el, "FromDate"))
                                tdt = _parse_dt(_child_text(tp_el, "ToDate")) or fdt
                                if fdt:
                                    cal.exceptions.append(
                                        CalendarException(
                                            name="Holiday",
                                            start_date=fdt.date(),
                                            end_date=tdt.date() if tdt else fdt.date(),
                                            working=False,
                                        )
                                    )
                                    if fdt.date() not in project.custom_holidays:
                                        project.custom_holidays.append(fdt.date())
                        else:
                            py_wd = _msp_daytype_to_py_weekday(day_type)
                            if py_wd is not None:
                                if is_working:
                                    parsed_ranges = []
                                    wt_list = _child_elem(wd_el, "WorkingTimes")
                                    if wt_list is not None:
                                        for wt_el in wt_list:
                                            if _local_tag(wt_el.tag) != "WorkingTime":
                                                continue
                                            ft = _child_text(wt_el, "FromTime")
                                            tt = _child_text(wt_el, "ToTime")
                                            try:
                                                fp = [int(x) for x in ft.split(":")[:2]]
                                                tp = [int(x) for x in tt.split(":")[:2]]
                                                from datetime import time as _time
                                                parsed_ranges.append(TimeRange(_time(fp[0], fp[1]), _time(tp[0], tp[1])))
                                            except (ValueError, IndexError):
                                                pass
                                    cal.weekly_ranges[py_wd] = parsed_ranges if parsed_ranges else list(STANDARD_SHIFTS)
                                else:
                                    cal.weekly_ranges[py_wd] = []
                # Also parse MSPDI 2007 <Exceptions><Exception> blocks
                excs_el = _child_elem(c_el, "Exceptions")
                if excs_el is not None:
                    for ex_el in excs_el:
                        if _local_tag(ex_el.tag) != "Exception":
                            continue
                        is_working = _child_text(ex_el, "DayWorking", "0") == "1"
                        if is_working:
                            continue
                        tp_el = _child_elem(ex_el, "TimePeriod")
                        if tp_el is None:
                            continue
                        fdt = _parse_dt(_child_text(tp_el, "FromDate"))
                        tdt = _parse_dt(_child_text(tp_el, "ToDate")) or fdt
                        if fdt:
                            ex_name = _child_text(ex_el, "Name") or "Holiday"
                            cal.exceptions.append(
                                CalendarException(
                                    name=ex_name,
                                    start_date=fdt.date(),
                                    end_date=tdt.date() if tdt else fdt.date(),
                                    working=False,
                                )
                            )
                            if fdt.date() not in project.custom_holidays:
                                project.custom_holidays.append(fdt.date())
                if is_base:
                    project.calendars[cal_id] = cal

        elif sname == "Tasks":
            for t_el in section:
                if _local_tag(t_el.tag) != "Task":
                    continue
                uid_raw = _child_text(t_el, "UID")
                if not uid_raw:
                    continue
                uid = _safe_int(uid_raw, -1)
                if uid < 0:
                    continue
                # MSPDI UID 0 holds the synthetic project summary task (and project-level Notes)
                if uid == 0:
                    summary_notes = _child_text(t_el, "Notes")
                    if summary_notes and not project.notes:
                        project.notes = summary_notes
                    if not project.title or project.title == "Imported Project":
                        t0_name = _child_text(t_el, "Name")
                        if t0_name:
                            project.title = t0_name
                    continue

                deps = []
                for child in t_el:
                    cname = _local_tag(child.tag)
                    if cname == "PredecessorLink":
                        pred_uid = _safe_int(_child_text(child, "PredecessorUID"), 0)
                        ltype_int = _safe_int(_child_text(child, "Type"), 1)
                        # MSPDI LinkLag is in tenths of a minute
                        lag_tenths = _safe_int(_child_text(child, "LinkLag"), 0)
                        if pred_uid > 0:
                            deps.append(
                                Dependency(
                                    predecessor_id=pred_uid,
                                    link_type=INT_TO_LINK.get(ltype_int, LinkType.FS),
                                    lag_minutes=int(round(lag_tenths / 10.0)),
                                )
                            )

                ctype = INT_TO_CONSTRAINT.get(_safe_int(_child_text(t_el, "ConstraintType"), 0), ConstraintType.ASAP)
                mode = INT_TO_MODE.get(_safe_int(_child_text(t_el, "Type"), 1), ScheduleMode.FIXED_DURATION)
                cal_uid = _child_text(t_el, "CalendarUID")
                cal_id = cal_uid_to_id.get(cal_uid) if (cal_uid and cal_uid != "-1") else None
                lvl_delay_tenths = _safe_int(_child_text(t_el, "LevelingDelay"), 0)

                task = Task(
                    id=uid,
                    name=_child_text(t_el, "Name") or f"Task {uid}",
                    duration_minutes=parse_iso_duration_minutes(_child_text(t_el, "Duration") or "PT8H0M0S"),
                    work_minutes=parse_iso_duration_minutes(_child_text(t_el, "Work") or "PT0H0M0S"),
                    percent_complete=_safe_int(_child_text(t_el, "PercentComplete"), 0),
                    outline_level=max(0, _safe_int(_child_text(t_el, "OutlineLevel"), 1) - 1),
                    milestone=_child_text(t_el, "Milestone") == "1",
                    summary=_child_text(t_el, "Summary") == "1",
                    effort_driven=_child_text(t_el, "EffortDriven") == "1",
                    schedule_mode=mode,
                    constraint_type=ctype,
                    constraint_date=_parse_dt(_child_text(t_el, "ConstraintDate")),
                    deadline=_parse_dt(_child_text(t_el, "Deadline")),
                    priority=_safe_int(_child_text(t_el, "Priority"), 500),
                    notes=_child_text(t_el, "Notes"),
                    calendar_id=cal_id,
                    dependencies=deps,
                    leveling_delay_minutes=max(0, int(round(lvl_delay_tenths / 10.0))),
                    fixed_cost=_safe_float(_child_text(t_el, "FixedCost"), 0.0),
                    wbs=_child_text(t_el, "WBS"),
                )

                # Import MSPDI Baseline elements (slots 0..9)
                for child in t_el:
                    if _local_tag(child.tag) == "Baseline":
                        slot = _safe_int(_child_text(child, "Number"), 0)
                        if 0 <= slot <= 9:
                            b_start = _parse_dt(_child_text(child, "Start"))
                            b_finish = _parse_dt(_child_text(child, "Finish"))
                            b_dur = parse_iso_duration_minutes(_child_text(child, "Duration"))
                            rec = project.baselines.get(slot)
                            if rec is None:
                                rec = BaselineRecord(slot=slot, saved_at=datetime.now())
                                project.baselines[slot] = rec
                            rec.tasks[uid] = BaselineTaskSnapshot(
                                start=b_start,
                                finish=b_finish,
                                duration_minutes=b_dur,
                            )
                            if slot == 0:
                                task.baseline_start = b_start
                                task.baseline_finish = b_finish
                                task.baseline_duration_minutes = b_dur

                project.tasks.append(task)
                project.next_task_id = max(project.next_task_id, uid + 1)

        elif sname == "Resources":
            for r_el in section:
                if _local_tag(r_el.tag) != "Resource":
                    continue
                uid_raw = _child_text(r_el, "UID")
                if not uid_raw:
                    continue
                uid = _safe_int(uid_raw, -1)
                if uid <= 0:
                    continue
                cal_uid = _child_text(r_el, "CalendarUID")
                res = Resource(
                    id=uid,
                    name=_child_text(r_el, "Name") or f"Resource {uid}",
                    initials=_child_text(r_el, "Initials"),
                    resource_type=INT_TO_RES_TYPE.get(_safe_int(_child_text(r_el, "Type"), 1), ResourceType.WORK),
                    max_units=_safe_float(_child_text(r_el, "MaxUnits"), 1.0),
                    standard_rate=_safe_float(_child_text(r_el, "StandardRate"), 0.0),
                    overtime_rate=_safe_float(_child_text(r_el, "OvertimeRate"), 0.0),
                    cost_per_use=_safe_float(_child_text(r_el, "CostPerUse"), 0.0),
                    group=_child_text(r_el, "Group"),
                    email=_child_text(r_el, "EmailAddress"),
                    calendar_id=cal_uid_to_id.get(cal_uid, "standard"),
                    notes=_child_text(r_el, "Notes"),
                )
                project.resources.append(res)
                project.next_resource_id = max(project.next_resource_id, uid + 1)

        elif sname == "Assignments":
            for a_el in section:
                if _local_tag(a_el.tag) != "Assignment":
                    continue
                uid = _safe_int(_child_text(a_el, "UID"), project.allocate_assignment_id())
                tid = _safe_int(_child_text(a_el, "TaskUID"), 0)
                rid = _safe_int(_child_text(a_el, "ResourceUID"), 0)
                if tid <= 0 or rid <= 0:
                    continue
                contour_int = _safe_int(_child_text(a_el, "WorkContour"), 0)
                work_raw = _child_text(a_el, "Work")
                asn = Assignment(
                    id=uid,
                    task_id=tid,
                    resource_id=rid,
                    units=_safe_float(_child_text(a_el, "Units"), 1.0),
                    work_minutes=parse_iso_duration_minutes(work_raw) if work_raw else None,
                    contour=INT_TO_CONTOUR.get(contour_int, ContourType.FLAT),
                    fixed_cost=_safe_float(_child_text(a_el, "Cost"), 0.0),
                )
                project.assignments.append(asn)
                project.next_assignment_id = max(project.next_assignment_id, uid + 1)

        elif sname == "GanttPathCustomFields":
            for cf_el in section:
                if _local_tag(cf_el.tag) != "CustomField":
                    continue
                if len(project.custom_fields) >= MAX_CUSTOM_FIELDS:
                    break
                fid = (cf_el.attrib.get("id") or "").strip()
                fname = (cf_el.attrib.get("name") or "").strip()
                ftype_raw = (cf_el.attrib.get("type") or "text").strip().lower()
                if not fid or not fname:
                    continue
                try:
                    ftype = CustomFieldType(ftype_raw)
                except ValueError:
                    ftype = CustomFieldType.TEXT
                sact_raw = (cf_el.attrib.get("summary") or "none").strip().lower()
                try:
                    sact = SummaryRowAction(sact_raw)
                except ValueError:
                    sact = SummaryRowAction.NONE
                formula_el = _child_elem(cf_el, "Formula")
                formula = formula_el.text if (formula_el is not None and formula_el.text is not None) else ""
                project.custom_fields.append(
                    CustomFieldDef(
                        field_id=fid,
                        name=fname,
                        field_type=ftype,
                        formula=formula,
                        summary_action=sact,
                    )
                )

    if pi_custom_fields:
        # Prefer lossless XML processing instruction metadata when present
        project.custom_fields = pi_custom_fields[:MAX_CUSTOM_FIELDS]

    Scheduler(project).schedule()
    return project


def export_msp_xml(project: Project, duration_unit: str = "days") -> str:
    """Serialize a GanttPath Project into strict MS Project 2007 XML (mspdi_pj12.xsd)."""
    result = Scheduler(project).schedule()
    ET.register_namespace("", MSP_NS)
    ET.register_namespace("xsi", XSI_NS)
    root = ET.Element(
        f"{{{MSP_NS}}}Project",
        {f"{{{XSI_NS}}}schemaLocation": MSP_SCHEMA_LOCATION},
    )

    def sub(parent: ET.Element, tag: str, text: str) -> ET.Element:
        el = ET.SubElement(parent, f"{{{MSP_NS}}}{tag}")
        el.text = _clean_xml_text(text)
        return el

    dur_fmt = str(UNIT_TO_DURATION_FORMAT.get(duration_unit, 7))
    now_str = _fmt_dt(datetime.now())
    mins_per_day = max(60, int(project.minutes_per_day))
    cal = project.calendars.get(project.default_calendar_id) or default_standard_calendar()
    days_per_week = max(1, sum(1 for d in range(7) if cal.weekly_ranges.get(d)))
    mins_per_week = mins_per_day * days_per_week

    # Strict MSPDI 2007 Project element ordering
    sub(root, "SaveVersion", "12")
    sub(root, "Name", f"{project.title}.xml")
    sub(root, "Title", project.title)
    if project.company:
        sub(root, "Company", project.company)
    if project.author:
        sub(root, "Author", project.author)
    sub(root, "CreationDate", now_str)
    sub(root, "LastSaved", now_str)
    sub(root, "ScheduleFromStart", "1" if project.schedule_from_start else "0")
    sub(root, "StartDate", _fmt_dt(project.start_date))
    sub(root, "FinishDate", _fmt_dt(result.project_finish))
    sub(root, "FYStartDate", "1")
    sub(root, "CriticalSlackLimit", str(int(project.critical_slack_threshold_minutes) * 10))
    sub(root, "CurrencyDigits", "2")
    sub(root, "CurrencySymbol", "$")
    sub(root, "CalendarUID", "1")
    sub(root, "DefaultStartTime", "09:00:00")
    sub(root, "DefaultFinishTime", "18:00:00")
    sub(root, "MinutesPerDay", str(mins_per_day))
    sub(root, "MinutesPerWeek", str(mins_per_week))
    sub(root, "DaysPerMonth", "20")
    sub(root, "DefaultTaskType", "1")
    sub(root, "DurationFormat", dur_fmt)
    sub(root, "WorkFormat", "2")
    sub(root, "EditableActualCosts", "0")
    sub(root, "HonorConstraints", "0")
    if project.status_date:
        sub(root, "StatusDate", _fmt_dt(project.status_date))

    # Allocate valid MS Project Task Custom Field IDs (up to 30) and emit <ExtendedAttributes>
    # strictly before <Calendars> per mspdi_pj12.xsd
    allocated_cfs = _allocate_msp_custom_fields(project.custom_fields)
    if allocated_cfs:
        eas_el = ET.SubElement(root, f"{{{MSP_NS}}}ExtendedAttributes")
        for cf, fid, fname, _msp_type in allocated_cfs:
            calc_type, rollup_type = _SUMMARY_TO_MSP_ROLLUP.get(cf.summary_action, (0, 0))
            ea_el = ET.SubElement(eas_el, f"{{{MSP_NS}}}ExtendedAttribute")
            sub(ea_el, "FieldID", str(fid))
            sub(ea_el, "FieldName", fname)
            sub(ea_el, "Alias", cf.name)
            sub(ea_el, "RollupType", str(rollup_type))
            sub(ea_el, "CalculationType", str(calc_type))

    # Calendars section (must follow ExtendedAttributes and precede Tasks in mspdi_pj12.xsd)
    cal_id_to_uid: Dict[str, str] = {}
    cals_el = ET.SubElement(root, f"{{{MSP_NS}}}Calendars")
    cal_list = list(project.calendars.values()) or [default_standard_calendar()]
    for idx, c in enumerate(cal_list, start=1):
        c_uid = str(idx)
        cal_id_to_uid[c.calendar_id] = c_uid
        c_el = ET.SubElement(cals_el, f"{{{MSP_NS}}}Calendar")
        sub(c_el, "UID", c_uid)
        sub(c_el, "Name", c.name)
        sub(c_el, "IsBaseCalendar", "1")
        sub(c_el, "BaseCalendarUID", "-1")
        wdays_el = ET.SubElement(c_el, f"{{{MSP_NS}}}WeekDays")
        # MSPDI DayType 1=Sun, 2=Mon .. 7=Sat
        for msp_day in range(1, 8):
            py_wd = _msp_daytype_to_py_weekday(msp_day)
            day_ranges = c.weekly_ranges.get(py_wd, []) if py_wd is not None else []
            is_work = bool(day_ranges)
            wd_el = ET.SubElement(wdays_el, f"{{{MSP_NS}}}WeekDay")
            sub(wd_el, "DayType", str(msp_day))
            sub(wd_el, "DayWorking", "1" if is_work else "0")
            if is_work:
                wt_list = ET.SubElement(wd_el, f"{{{MSP_NS}}}WorkingTimes")
                for rng in day_ranges:
                    wt_el = ET.SubElement(wt_list, f"{{{MSP_NS}}}WorkingTime")
                    sub(wt_el, "FromTime", _fmt_time(rng.start.hour, rng.start.minute))
                    sub(wt_el, "ToTime", _fmt_time(rng.end.hour, rng.end.minute))
        # Export holiday exceptions using MSPDI 2007 <Exceptions><Exception> block
        exc_entries: List[Tuple[str, date, date]] = []
        seen_exc_dates: set[date] = set()
        for exc in c.exceptions:
            if not exc.working:
                exc_entries.append((exc.name or "Holiday", exc.start_date, exc.end_date))
                seen_exc_dates.add(exc.start_date)
        for hol in sorted(set(project.custom_holidays)):
            if hol not in seen_exc_dates:
                exc_entries.append(("Holiday", hol, hol))
        if exc_entries:
            excs_el = ET.SubElement(c_el, f"{{{MSP_NS}}}Exceptions")
            for exc_name, s_dt, e_dt in exc_entries:
                ex_el = ET.SubElement(excs_el, f"{{{MSP_NS}}}Exception")
                sub(ex_el, "EnteredByOccurrences", "0")
                tp_el = ET.SubElement(ex_el, f"{{{MSP_NS}}}TimePeriod")
                sub(tp_el, "FromDate", f"{s_dt.isoformat()}T00:00:00")
                sub(tp_el, "ToDate", f"{e_dt.isoformat()}T23:59:00")
                sub(ex_el, "Occurrences", "1")
                sub(ex_el, "Name", exc_name)
                sub(ex_el, "Type", "1")
                sub(ex_el, "Period", "1")
                sub(ex_el, "DaysOfWeek", "0")
                sub(ex_el, "MonthItem", "0")
                sub(ex_el, "MonthPosition", "0")
                sub(ex_el, "Month", "0")
                sub(ex_el, "MonthDay", "0")
                sub(ex_el, "DayWorking", "0")

    # Tasks section (strict mspdi_pj12.xsd child ordering)
    tasks_el = ET.SubElement(root, f"{{{MSP_NS}}}Tasks")

    # Synthetic UID 0 project summary task (stores project-level Notes per MSPDI 2007)
    leaf_tasks = [t for t in project.tasks if not t.summary and not t.milestone]
    tot_dur = sum(t.effective_duration_minutes() for t in leaf_tasks)
    proj_pct = (
        int(round(sum(t.percent_complete * t.effective_duration_minutes() for t in leaf_tasks) / tot_dur))
        if tot_dur > 0
        else 0
    )
    proj_span = max(0, cal.working_minutes_between(project.start_date, result.project_finish))
    t0 = ET.SubElement(tasks_el, f"{{{MSP_NS}}}Task")
    sub(t0, "UID", "0")
    sub(t0, "ID", "0")
    sub(t0, "Name", project.title)
    sub(t0, "Type", "1")
    sub(t0, "IsNull", "0")
    sub(t0, "WBS", "0")
    sub(t0, "OutlineNumber", "0")
    sub(t0, "OutlineLevel", "0")
    sub(t0, "Priority", "500")
    sub(t0, "Start", _fmt_dt(project.start_date))
    sub(t0, "Finish", _fmt_dt(result.project_finish))
    sub(t0, "Duration", format_iso_duration(proj_span))
    sub(t0, "DurationFormat", dur_fmt)
    sub(t0, "Work", format_iso_duration(sum(t.work_minutes for t in leaf_tasks)))
    sub(t0, "EffortDriven", "0")
    sub(t0, "Milestone", "0")
    sub(t0, "Summary", "1")
    sub(t0, "Critical", "1")
    sub(t0, "PercentComplete", str(proj_pct))
    if project.notes:
        sub(t0, "Notes", project.notes)

    valid_task_uids = {t.id for t in project.tasks if t.id > 0}
    prev_outline_level = 0
    for idx, task in enumerate(project.tasks, start=1):
        t_el = ET.SubElement(tasks_el, f"{{{MSP_NS}}}Task")
        sub(t_el, "UID", str(task.id))
        sub(t_el, "ID", str(idx))
        sub(t_el, "Name", task.name)
        sub(t_el, "Type", str(MODE_TO_INT.get(task.schedule_mode, 1)))
        sub(t_el, "IsNull", "0")
        sub(t_el, "WBS", task.wbs)
        sub(t_el, "OutlineNumber", _compute_outline_number(task.wbs, task.outline_level, idx))
        # MS Project requires OutlineLevel >= 1 and rejects jumps > +1 from previous task
        msp_outline_level = max(1, min(task.outline_level + 1, prev_outline_level + 1))
        prev_outline_level = msp_outline_level
        sub(t_el, "OutlineLevel", str(msp_outline_level))
        sub(t_el, "Priority", str(max(0, min(1000, int(task.priority)))))
        t_start = task.early_start or project.start_date
        t_finish = t_start if task.milestone else (task.early_finish or t_start)
        if t_finish < t_start:
            t_finish = t_start
        sub(t_el, "Start", _fmt_dt(t_start))
        sub(t_el, "Finish", _fmt_dt(t_finish))
        sub(t_el, "Duration", format_iso_duration(0 if task.milestone else task.effective_duration_minutes()))
        sub(t_el, "DurationFormat", dur_fmt)
        sub(t_el, "Work", format_iso_duration(task.work_minutes))
        sub(t_el, "EffortDriven", "1" if task.effort_driven else "0")
        sub(t_el, "Milestone", "1" if task.milestone else "0")
        sub(t_el, "Summary", "1" if task.summary else "0")
        sub(t_el, "Critical", "1" if task.critical else "0")
        if task.early_start:
            sub(t_el, "EarlyStart", _fmt_dt(task.early_start))
        if task.early_finish:
            sub(t_el, "EarlyFinish", _fmt_dt(task.early_finish))
        if task.late_start:
            sub(t_el, "LateStart", _fmt_dt(task.late_start))
        if task.late_finish:
            sub(t_el, "LateFinish", _fmt_dt(task.late_finish))
        sub(t_el, "FreeSlack", str(int(task.free_slack_minutes) * 10))
        sub(t_el, "TotalSlack", str(int(task.total_slack_minutes) * 10))
        sub(t_el, "FixedCost", f"{task.fixed_cost:.2f}")
        sub(t_el, "PercentComplete", str(max(0, min(100, int(task.percent_complete)))))
        sub(t_el, "ConstraintType", str(CONSTRAINT_TO_INT.get(task.constraint_type, 0)))
        sub(t_el, "CalendarUID", cal_id_to_uid.get(task.calendar_id or "", "-1"))
        if task.constraint_type not in (ConstraintType.ASAP, ConstraintType.ALAP):
            c_date = task.constraint_date or t_start
            sub(t_el, "ConstraintDate", _fmt_dt(c_date))
        if task.deadline:
            sub(t_el, "Deadline", _fmt_dt(task.deadline))
        if task.leveling_delay_minutes:
            sub(t_el, "LevelingDelay", str(int(task.leveling_delay_minutes) * 10))
            sub(t_el, "LevelingDelayFormat", dur_fmt)
        if task.notes:
            sub(t_el, "Notes", task.notes)
        for dep in task.dependencies:
            if dep.predecessor_id not in valid_task_uids or dep.predecessor_id == task.id:
                continue
            link_el = ET.SubElement(t_el, f"{{{MSP_NS}}}PredecessorLink")
            sub(link_el, "PredecessorUID", str(dep.predecessor_id))
            sub(link_el, "Type", str(LINK_TO_INT.get(dep.link_type, 1)))
            sub(link_el, "CrossProject", "0")
            sub(link_el, "LinkLag", str(int(dep.lag_minutes) * 10))
            sub(link_el, "LagFormat", dur_fmt)
        # Export computed task custom field values as valid MSPDI <ExtendedAttribute> elements
        for cf, fid, _fname, msp_type in allocated_cfs:
            try:
                raw_val = evaluate_custom_field(cf, task, project)
            except Exception:
                continue
            formatted = _format_msp_cf_value(raw_val, msp_type)
            if formatted is None:
                continue
            ea_el = ET.SubElement(t_el, f"{{{MSP_NS}}}ExtendedAttribute")
            sub(ea_el, "FieldID", str(fid))
            sub(ea_el, "Value", formatted)
            if msp_type == CustomFieldType.DURATION:
                sub(ea_el, "DurationFormat", dur_fmt)
        # Export saved Baselines 0..9 in MSPDI format
        for slot in sorted(project.baselines.keys()):
            snap = project.baselines[slot].tasks.get(task.id)
            if snap is None:
                continue
            b_el = ET.SubElement(t_el, f"{{{MSP_NS}}}Baseline")
            sub(b_el, "Number", str(slot))
            if snap.start:
                sub(b_el, "Start", _fmt_dt(snap.start))
            if snap.finish:
                sub(b_el, "Finish", _fmt_dt(snap.finish))
            sub(b_el, "Duration", format_iso_duration(snap.duration_minutes))
            sub(b_el, "DurationFormat", dur_fmt)

    # Resources section (strict mspdi_pj12.xsd child ordering)
    res_el = ET.SubElement(root, f"{{{MSP_NS}}}Resources")
    for idx, res in enumerate(project.resources, start=1):
        r_el = ET.SubElement(res_el, f"{{{MSP_NS}}}Resource")
        sub(r_el, "UID", str(res.id))
        sub(r_el, "ID", str(idx))
        sub(r_el, "Name", res.name)
        sub(r_el, "Type", str(RES_TYPE_TO_INT.get(res.resource_type, 1)))
        sub(r_el, "IsNull", "0")
        if res.initials:
            sub(r_el, "Initials", res.initials)
        if res.group:
            sub(r_el, "Group", res.group)
        if res.email:
            sub(r_el, "EmailAddress", res.email)
        sub(r_el, "MaxUnits", f"{res.max_units:.2f}")
        sub(r_el, "StandardRate", f"{res.standard_rate:.2f}")
        sub(r_el, "StandardRateFormat", "2")
        sub(r_el, "OvertimeRate", f"{res.overtime_rate:.2f}")
        sub(r_el, "OvertimeRateFormat", "2")
        sub(r_el, "CostPerUse", f"{res.cost_per_use:.2f}")
        sub(r_el, "CalendarUID", cal_id_to_uid.get(res.calendar_id, "1"))
        if res.notes:
            sub(r_el, "Notes", res.notes)

    # Assignments section (final element inside <Project> per mspdi_pj12.xsd)
    valid_res_uids = {r.id for r in project.resources if r.id > 0}
    asn_el = ET.SubElement(root, f"{{{MSP_NS}}}Assignments")
    for asn in project.assignments:
        if asn.task_id not in valid_task_uids or asn.resource_id not in valid_res_uids:
            continue
        a_el = ET.SubElement(asn_el, f"{{{MSP_NS}}}Assignment")
        sub(a_el, "UID", str(asn.id))
        sub(a_el, "TaskUID", str(asn.task_id))
        sub(a_el, "ResourceUID", str(asn.resource_id))
        # mspdi_pj12.xsd requires <Cost> before <Units>, <Work>, and <WorkContour>
        if asn.fixed_cost:
            sub(a_el, "Cost", f"{asn.fixed_cost:.2f}")
        sub(a_el, "Units", f"{asn.units:.2f}")
        if asn.work_minutes is not None:
            sub(a_el, "Work", format_iso_duration(asn.work_minutes))
        sub(a_el, "WorkContour", str(CONTOUR_TO_INT.get(asn.contour, 0)))

    ET.indent(root, space="  ")
    header = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    # Store lossless GanttPath custom field metadata in an XML processing instruction
    # (ignored by Microsoft Project, 100% compliant with mspdi_pj12.xsd).
    if project.custom_fields:
        header += f"<?ganttpath-custom-fields {_encode_cf_pi(project.custom_fields)}?>\n"
    return header + ET.tostring(root, encoding="unicode")
