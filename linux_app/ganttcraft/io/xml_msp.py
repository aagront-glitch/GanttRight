"""Clean-room MS Project XML (MSPDI) importer and exporter."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, Optional

from ..core.calendar import default_standard_calendar
from ..core.models import (
    Assignment,
    ConstraintType,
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

# MSPDI LinkType integers: 0=FF, 1=FS, 2=SF, 3=SS
INT_TO_LINK = {0: LinkType.FF, 1: LinkType.FS, 2: LinkType.SF, 3: LinkType.SS}
LINK_TO_INT = {v: k for k, v in INT_TO_LINK.items()}

# MSPDI ConstraintType integers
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

_ISO_DUR_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _child_text(elem: ET.Element, name: str, default: str = "") -> str:
    for child in elem:
        if _local_tag(child.tag) == name and child.text is not None:
            return child.text.strip()
    return default


def parse_iso_duration_minutes(raw: str) -> int:
    match = _ISO_DUR_RE.match(raw.strip())
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 60 + minutes + (1 if seconds >= 30 else 0)


def format_iso_duration(minutes: int) -> str:
    total = max(0, int(minutes))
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


def import_msp_xml(xml_text: str) -> Project:
    """Parse an MS Project XML (MSPDI) document into a GanttRight Project."""
    root = ET.fromstring(xml_text)
    project = Project(
        title=_child_text(root, "Title") or _child_text(root, "Name") or "Imported Project",
        author=_child_text(root, "Author"),
        company=_child_text(root, "Company"),
        start_date=_parse_dt(_child_text(root, "StartDate")) or datetime(2026, 1, 5, 9, 0),
        status_date=_parse_dt(_child_text(root, "StatusDate")),
        notes=_child_text(root, "Notes"),
    )
    std = default_standard_calendar()
    project.calendars[std.calendar_id] = std

    minutes_per_day = int(_child_text(root, "MinutesPerDay") or "480")
    project.minutes_per_day = minutes_per_day
    project.hours_per_day = minutes_per_day / 60.0

    # Parse Tasks
    for section in root:
        sname = _local_tag(section.tag)
        if sname == "Tasks":
            for t_el in section:
                if _local_tag(t_el.tag) != "Task":
                    continue
                uid_raw = _child_text(t_el, "UID")
                if not uid_raw:
                    continue
                uid = int(uid_raw)
                # Skip MSPDI synthetic project summary row (UID 0)
                if uid == 0:
                    continue
                deps = []
                for child in t_el:
                    if _local_tag(child.tag) == "PredecessorLink":
                        pred_uid = int(_child_text(child, "PredecessorUID") or "0")
                        ltype_int = int(_child_text(child, "Type") or "1")
                        # MSPDI LinkLag is in tenths of a minute
                        lag_tenths = int(_child_text(child, "LinkLag") or "0")
                        if pred_uid > 0:
                            deps.append(
                                Dependency(
                                    predecessor_id=pred_uid,
                                    link_type=INT_TO_LINK.get(ltype_int, LinkType.FS),
                                    lag_minutes=lag_tenths // 10,
                                )
                            )
                ctype = INT_TO_CONSTRAINT.get(int(_child_text(t_el, "ConstraintType") or "0"), ConstraintType.ASAP)
                mode = INT_TO_MODE.get(int(_child_text(t_el, "Type") or "1"), ScheduleMode.FIXED_DURATION)
                task = Task(
                    id=uid,
                    name=_child_text(t_el, "Name") or f"Task {uid}",
                    duration_minutes=parse_iso_duration_minutes(_child_text(t_el, "Duration") or "PT8H0M0S"),
                    work_minutes=parse_iso_duration_minutes(_child_text(t_el, "Work") or "PT0H0M0S"),
                    percent_complete=int(_child_text(t_el, "PercentComplete") or "0"),
                    outline_level=max(0, int(_child_text(t_el, "OutlineLevel") or "1") - 1),
                    milestone=_child_text(t_el, "Milestone") == "1",
                    summary=_child_text(t_el, "Summary") == "1",
                    effort_driven=_child_text(t_el, "EffortDriven") == "1",
                    schedule_mode=mode,
                    constraint_type=ctype,
                    constraint_date=_parse_dt(_child_text(t_el, "ConstraintDate")),
                    deadline=_parse_dt(_child_text(t_el, "Deadline")),
                    priority=int(_child_text(t_el, "Priority") or "500"),
                    notes=_child_text(t_el, "Notes"),
                    dependencies=deps,
                    fixed_cost=float(_child_text(t_el, "FixedCost") or "0"),
                )
                project.tasks.append(task)
                project.next_task_id = max(project.next_task_id, uid + 1)

        elif sname == "Resources":
            for r_el in section:
                if _local_tag(r_el.tag) != "Resource":
                    continue
                uid_raw = _child_text(r_el, "UID")
                if not uid_raw:
                    continue
                uid = int(uid_raw)
                if uid == 0:
                    continue
                res = Resource(
                    id=uid,
                    name=_child_text(r_el, "Name") or f"Resource {uid}",
                    initials=_child_text(r_el, "Initials"),
                    resource_type=INT_TO_RES_TYPE.get(int(_child_text(r_el, "Type") or "1"), ResourceType.WORK),
                    max_units=float(_child_text(r_el, "MaxUnits") or "1.0"),
                    standard_rate=float(_child_text(r_el, "StandardRate") or "0.0"),
                    overtime_rate=float(_child_text(r_el, "OvertimeRate") or "0.0"),
                    cost_per_use=float(_child_text(r_el, "CostPerUse") or "0.0"),
                    group=_child_text(r_el, "Group"),
                    email=_child_text(r_el, "EmailAddress"),
                    notes=_child_text(r_el, "Notes"),
                )
                project.resources.append(res)
                project.next_resource_id = max(project.next_resource_id, uid + 1)

        elif sname == "Assignments":
            for a_el in section:
                if _local_tag(a_el.tag) != "Assignment":
                    continue
                uid = int(_child_text(a_el, "UID") or str(project.allocate_assignment_id()))
                tid = int(_child_text(a_el, "TaskUID") or "0")
                rid = int(_child_text(a_el, "ResourceUID") or "0")
                if tid <= 0 or rid <= 0:
                    continue
                asn = Assignment(
                    id=uid,
                    task_id=tid,
                    resource_id=rid,
                    units=float(_child_text(a_el, "Units") or "1.0"),
                    work_minutes=parse_iso_duration_minutes(_child_text(a_el, "Work") or "") or None,
                )
                project.assignments.append(asn)
                project.next_assignment_id = max(project.next_assignment_id, uid + 1)

    Scheduler(project).schedule()
    return project


def export_msp_xml(project: Project) -> str:
    """Serialize a GanttRight Project into clean MS Project XML (MSPDI)."""
    Scheduler(project).schedule()
    ET.register_namespace("", MSP_NS)
    root = ET.Element(f"{{{MSP_NS}}}Project")

    def sub(parent: ET.Element, tag: str, text: str) -> ET.Element:
        el = ET.SubElement(parent, f"{{{MSP_NS}}}{tag}")
        el.text = text
        return el

    sub(root, "Title", project.title)
    sub(root, "Author", project.author)
    sub(root, "Company", project.company)
    sub(root, "StartDate", _fmt_dt(project.start_date))
    if project.status_date:
        sub(root, "StatusDate", _fmt_dt(project.status_date))
    sub(root, "MinutesPerDay", str(project.minutes_per_day))
    sub(root, "Notes", project.notes)

    tasks_el = ET.SubElement(root, f"{{{MSP_NS}}}Tasks")
    for idx, task in enumerate(project.tasks, start=1):
        t_el = ET.SubElement(tasks_el, f"{{{MSP_NS}}}Task")
        sub(t_el, "UID", str(task.id))
        sub(t_el, "ID", str(idx))
        sub(t_el, "Name", task.name)
        sub(t_el, "Type", str(MODE_TO_INT.get(task.schedule_mode, 1)))
        sub(t_el, "OutlineLevel", str(task.outline_level + 1))
        sub(t_el, "WBS", task.wbs)
        sub(t_el, "Priority", str(task.priority))
        sub(t_el, "Start", _fmt_dt(task.early_start))
        sub(t_el, "Finish", _fmt_dt(task.early_finish))
        sub(t_el, "Duration", format_iso_duration(task.effective_duration_minutes()))
        sub(t_el, "Work", format_iso_duration(task.work_minutes))
        sub(t_el, "Milestone", "1" if task.milestone else "0")
        sub(t_el, "Summary", "1" if task.summary else "0")
        sub(t_el, "EffortDriven", "1" if task.effort_driven else "0")
        sub(t_el, "PercentComplete", str(task.percent_complete))
        sub(t_el, "ConstraintType", str(CONSTRAINT_TO_INT.get(task.constraint_type, 0)))
        if task.constraint_date:
            sub(t_el, "ConstraintDate", _fmt_dt(task.constraint_date))
        if task.deadline:
            sub(t_el, "Deadline", _fmt_dt(task.deadline))
        sub(t_el, "Critical", "1" if task.critical else "0")
        sub(t_el, "TotalSlack", str(task.total_slack_minutes * 10))
        sub(t_el, "FreeSlack", str(task.free_slack_minutes * 10))
        sub(t_el, "FixedCost", f"{task.fixed_cost:.2f}")
        if task.notes:
            sub(t_el, "Notes", task.notes)
        for dep in task.dependencies:
            link_el = ET.SubElement(t_el, f"{{{MSP_NS}}}PredecessorLink")
            sub(link_el, "PredecessorUID", str(dep.predecessor_id))
            sub(link_el, "Type", str(LINK_TO_INT.get(dep.link_type, 1)))
            sub(link_el, "LinkLag", str(dep.lag_minutes * 10))

    res_el = ET.SubElement(root, f"{{{MSP_NS}}}Resources")
    for res in project.resources:
        r_el = ET.SubElement(res_el, f"{{{MSP_NS}}}Resource")
        sub(r_el, "UID", str(res.id))
        sub(r_el, "Name", res.name)
        sub(r_el, "Initials", res.initials)
        sub(r_el, "Type", str(RES_TYPE_TO_INT.get(res.resource_type, 1)))
        sub(r_el, "MaxUnits", f"{res.max_units:.2f}")
        sub(r_el, "StandardRate", f"{res.standard_rate:.2f}")
        sub(r_el, "OvertimeRate", f"{res.overtime_rate:.2f}")
        sub(r_el, "CostPerUse", f"{res.cost_per_use:.2f}")
        sub(r_el, "Group", res.group)
        if res.email:
            sub(r_el, "EmailAddress", res.email)
        if res.notes:
            sub(r_el, "Notes", res.notes)

    asn_el = ET.SubElement(root, f"{{{MSP_NS}}}Assignments")
    for asn in project.assignments:
        a_el = ET.SubElement(asn_el, f"{{{MSP_NS}}}Assignment")
        sub(a_el, "UID", str(asn.id))
        sub(a_el, "TaskUID", str(asn.task_id))
        sub(a_el, "ResourceUID", str(asn.resource_id))
        sub(a_el, "Units", f"{asn.units:.2f}")
        if asn.work_minutes is not None:
            sub(a_el, "Work", format_iso_duration(asn.work_minutes))

    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
