"""Sample starter project demonstrating WBS, dependencies, lag, calendars, and resources."""

from __future__ import annotations

from datetime import date, datetime

from ..core.calendar import default_standard_calendar
from ..core.models import (
    Assignment,
    ContourType,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    Task,
)
from ..core.scheduler import Scheduler


def create_blank_project() -> Project:
    """Create an empty starter schedule with a default standard calendar."""
    cal = default_standard_calendar()
    today_start = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    project = Project(
        title="Untitled Project",
        start_date=today_start,
        calendars={cal.calendar_id: cal},
    )
    Scheduler(project).schedule()
    return project


def create_sample_project() -> Project:
    cal = default_standard_calendar()
    cal.add_holiday("Winter Break", date(2026, 1, 19))

    project = Project(
        title="Platform 2.0 Linux Launch",
        author="GanttRight Team",
        company="Open Desktop Lab",
        start_date=datetime(2026, 1, 5, 9, 0),
        status_date=datetime(2026, 1, 16, 18, 0),
        calendars={cal.calendar_id: cal},
    )

    # Resources
    r_arch = Resource(id=1, name="Elena Novak", initials="EN", resource_type=ResourceType.WORK, standard_rate=115.0, group="Architecture")
    r_dev = Resource(id=2, name="Marcus Reid", initials="MR", resource_type=ResourceType.WORK, standard_rate=105.0, group="Engineering")
    r_qa = Resource(id=3, name="Priya Patel", initials="PP", resource_type=ResourceType.WORK, standard_rate=95.0, group="Quality")
    r_cloud = Resource(id=4, name="Build Runner Nodes", initials="BN", resource_type=ResourceType.MATERIAL, standard_rate=40.0, group="Infra")
    project.resources = [r_arch, r_dev, r_qa, r_cloud]
    project.next_resource_id = 5

    # Tasks (duration_minutes: 480 = 1 working day)
    project.tasks = [
        Task(id=1, name="Discovery & Planning", outline_level=0, notes="Initial scope and architecture sign-off"),
        Task(id=2, name="Requirements Workshop", duration_minutes=960, outline_level=1, percent_complete=100, priority=800),
        Task(id=3, name="Architecture Spec", duration_minutes=1440, outline_level=1, percent_complete=80, dependencies=[Dependency(2, LinkType.FS)], priority=850),
        Task(id=4, name="Design Freeze", duration_minutes=0, outline_level=1, milestone=True, dependencies=[Dependency(3, LinkType.FS)]),
        Task(id=5, name="Core Implementation", outline_level=0),
        Task(id=6, name="Scheduling Engine", duration_minutes=2400, outline_level=1, percent_complete=45, dependencies=[Dependency(4, LinkType.FS)], priority=900),
        Task(id=7, name="XML & MPX Parser", duration_minutes=1440, outline_level=1, percent_complete=30, dependencies=[Dependency(4, LinkType.FS, lag_minutes=480)], priority=600),
        Task(id=8, name="Fluent Ribbon UI", duration_minutes=1920, outline_level=1, percent_complete=20, dependencies=[Dependency(6, LinkType.SS, lag_minutes=960)], priority=700),
        Task(id=9, name="Verification & Release", outline_level=0),
        Task(id=10, name="Regression & Load Tests", duration_minutes=1440, outline_level=1, dependencies=[Dependency(6, LinkType.FS), Dependency(7, LinkType.FS)], priority=850),
        Task(id=11, name="AppImage Packaging", duration_minutes=960, outline_level=1, dependencies=[Dependency(8, LinkType.FS), Dependency(10, LinkType.FF)], priority=750),
        Task(id=12, name="Public 2.0 Release", duration_minutes=0, outline_level=1, milestone=True, deadline=datetime(2026, 2, 4, 18, 0), dependencies=[Dependency(11, LinkType.FS)]),
    ]
    project.next_task_id = 13

    project.assignments = [
        Assignment(id=1, task_id=2, resource_id=1, units=1.0),
        Assignment(id=2, task_id=3, resource_id=1, units=1.0),
        Assignment(id=3, task_id=6, resource_id=2, units=1.0, contour=ContourType.FRONT_LOADED),
        Assignment(id=4, task_id=7, resource_id=2, units=0.5),
        Assignment(id=5, task_id=8, resource_id=1, units=0.75, contour=ContourType.BELL),
        Assignment(id=6, task_id=10, resource_id=3, units=1.0),
        Assignment(id=7, task_id=11, resource_id=3, units=0.5),
        Assignment(id=8, task_id=11, resource_id=4, units=1.0),
    ]
    project.next_assignment_id = 9

    for task in project.tasks:
        project.recalculate_task_effort(task)

    Scheduler(project).schedule()
    return project
