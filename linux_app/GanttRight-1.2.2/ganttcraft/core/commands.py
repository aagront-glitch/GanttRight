"""Command-stack based Undo/Redo engine (no full project snapshots)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Any, Iterator, List, Optional, Tuple

from .models import Assignment, Dependency, Project, Resource, Task


class Command(ABC):
    """Atomic reversible project editing command."""

    description: str = "Edit"

    @abstractmethod
    def execute(self, project: Project) -> None:
        ...

    @abstractmethod
    def undo(self, project: Project) -> None:
        ...


class CompoundCommand(Command):
    """Composite command grouping multiple atomic edits into a single undo/redo step."""

    def __init__(self, description: str, commands: Optional[List[Command]] = None) -> None:
        self.description = description
        self.commands: List[Command] = list(commands) if commands else []

    @property
    def sub_count(self) -> int:
        total = 0
        for cmd in self.commands:
            total += cmd.sub_count if isinstance(cmd, CompoundCommand) else 1
        return total

    def execute(self, project: Project) -> None:
        for cmd in self.commands:
            cmd.execute(project)

    def undo(self, project: Project) -> None:
        for cmd in reversed(self.commands):
            cmd.undo(project)


class CommandStack:
    """Bounded undo/redo command history supporting nested multi-level undo groups."""

    def __init__(self, limit: int = 100) -> None:
        self._limit = limit
        self._undo_stack: List[Command] = []
        self._redo_stack: List[Command] = []
        self._group_stack: List[Tuple[str, List[Command]]] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def undo_label(self) -> str:
        return self._undo_stack[-1].description if self._undo_stack else ""

    @property
    def redo_label(self) -> str:
        return self._redo_stack[-1].description if self._redo_stack else ""

    @property
    def group_depth(self) -> int:
        return len(self._group_stack)

    @property
    def undo_history(self) -> List[str]:
        """Return undo descriptions from most recent to oldest."""
        return [cmd.description for cmd in reversed(self._undo_stack)]

    @property
    def redo_history(self) -> List[str]:
        """Return redo descriptions from next-to-redo onward."""
        return [cmd.description for cmd in reversed(self._redo_stack)]

    def begin_group(self, description: str) -> None:
        """Start a new undo group (may be nested inside an existing group)."""
        self._group_stack.append((description, []))

    def end_group(self, description: Optional[str] = None) -> Optional[CompoundCommand]:
        """Close the active undo group and push it onto the outer group or undo stack."""
        if not self._group_stack:
            return None
        label, collected = self._group_stack.pop()
        if not collected:
            return None
        compound = CompoundCommand(description or label, collected)
        if self._group_stack:
            self._group_stack[-1][1].append(compound)
        else:
            self._undo_stack.append(compound)
            if len(self._undo_stack) > self._limit:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
        return compound

    def cancel_group(self, project: Project) -> int:
        """Abort the active undo group and roll back all commands executed inside it."""
        if not self._group_stack:
            return 0
        _, collected = self._group_stack.pop()
        for cmd in reversed(collected):
            cmd.undo(project)
        return len(collected)

    @contextmanager
    def group(self, description: str, project: Project) -> Iterator[None]:
        """Context manager grouping edits atomically; rolls back on exception."""
        self.begin_group(description)
        try:
            yield
        except Exception:
            self.cancel_group(project)
            raise
        else:
            self.end_group()

    def push(self, command: Command, project: Project) -> None:
        command.execute(project)
        if self._group_stack:
            self._group_stack[-1][1].append(command)
            return
        self._undo_stack.append(command)
        if len(self._undo_stack) > self._limit:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self, project: Project) -> Optional[Command]:
        if not self._undo_stack:
            return None
        cmd = self._undo_stack.pop()
        cmd.undo(project)
        self._redo_stack.append(cmd)
        return cmd

    def undo_steps(self, project: Project, count: int) -> List[Command]:
        """Undo up to ``count`` top-level (single or grouped) history entries."""
        undone: List[Command] = []
        for _ in range(max(0, count)):
            cmd = self.undo(project)
            if cmd is None:
                break
            undone.append(cmd)
        return undone

    def redo(self, project: Project) -> Optional[Command]:
        if not self._redo_stack:
            return None
        cmd = self._redo_stack.pop()
        cmd.execute(project)
        self._undo_stack.append(cmd)
        return cmd

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._group_stack.clear()


class AddTaskCommand(Command):
    def __init__(self, task: Task, index: Optional[int] = None) -> None:
        self.task = task
        self.index = index
        self.description = f"Add task '{task.name}'"

    def execute(self, project: Project) -> None:
        if self.index is None or self.index >= len(project.tasks):
            project.tasks.append(self.task)
        else:
            project.tasks.insert(max(0, self.index), self.task)

    def undo(self, project: Project) -> None:
        project.tasks = [t for t in project.tasks if t.id != self.task.id]


class DeleteTaskCommand(Command):
    def __init__(self, task_id: int) -> None:
        self.task_id = task_id
        self._task: Optional[Task] = None
        self._index: int = -1
        self._removed_deps: List[tuple[int, Dependency]] = []
        self._removed_assignments: List[Assignment] = []
        self.description = "Delete task"

    def execute(self, project: Project) -> None:
        for idx, t in enumerate(project.tasks):
            if t.id == self.task_id:
                self._task = t
                self._index = idx
                self.description = f"Delete task '{t.name}'"
                break
        if self._task is None:
            return
        project.tasks.pop(self._index)
        self._removed_deps = []
        for t in project.tasks:
            kept = []
            for d in t.dependencies:
                if d.predecessor_id == self.task_id:
                    self._removed_deps.append((t.id, d))
                else:
                    kept.append(d)
            t.dependencies = kept
        self._removed_assignments = [a for a in project.assignments if a.task_id == self.task_id]
        project.assignments = [a for a in project.assignments if a.task_id != self.task_id]

    def undo(self, project: Project) -> None:
        if self._task is None:
            return
        project.tasks.insert(max(0, self._index), self._task)
        for tid, dep in self._removed_deps:
            target = project.get_task(tid)
            if target is not None:
                target.dependencies.append(dep)
        project.assignments.extend(self._removed_assignments)


class EditTaskFieldCommand(Command):
    def __init__(self, task_id: int, field_name: str, new_value: Any) -> None:
        self.task_id = task_id
        self.field_name = field_name
        self.new_value = new_value
        self._old_value: Any = None
        self.description = f"Edit {field_name.replace('_', ' ')}"

    def execute(self, project: Project) -> None:
        task = project.get_task(self.task_id)
        if task is None:
            return
        self._old_value = getattr(task, self.field_name)
        setattr(task, self.field_name, self.new_value)

    def undo(self, project: Project) -> None:
        task = project.get_task(self.task_id)
        if task is None:
            return
        setattr(task, self.field_name, self._old_value)


class AddDependencyCommand(Command):
    def __init__(self, successor_id: int, dependency: Dependency) -> None:
        self.successor_id = successor_id
        self.dependency = dependency
        self.description = f"Link task {dependency.predecessor_id} → {successor_id} ({dependency.link_type.value})"

    def execute(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is None:
            return
        if not any(d.predecessor_id == self.dependency.predecessor_id for d in succ.dependencies):
            succ.dependencies.append(self.dependency)

    def undo(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is None:
            return
        succ.dependencies = [
            d for d in succ.dependencies if d.predecessor_id != self.dependency.predecessor_id
        ]


class RemoveDependencyCommand(Command):
    def __init__(self, successor_id: int, predecessor_id: int) -> None:
        self.successor_id = successor_id
        self.predecessor_id = predecessor_id
        self._removed: Optional[Dependency] = None
        self.description = f"Unlink task {predecessor_id} → {successor_id}"

    def execute(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is None:
            return
        for d in succ.dependencies:
            if d.predecessor_id == self.predecessor_id:
                self._removed = d
                break
        succ.dependencies = [d for d in succ.dependencies if d.predecessor_id != self.predecessor_id]

    def undo(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is not None and self._removed is not None:
            succ.dependencies.append(self._removed)


class EditDependencyCommand(Command):
    def __init__(
        self,
        successor_id: int,
        old_predecessor_id: int,
        new_predecessor_id: Optional[int] = None,
        new_link_type: Any = None,
        new_lag_minutes: Optional[int] = None,
    ) -> None:
        self.successor_id = successor_id
        self.old_predecessor_id = old_predecessor_id
        self.new_predecessor_id = new_predecessor_id
        self.new_link_type = new_link_type
        self.new_lag_minutes = new_lag_minutes
        self._old_dep: Optional[Dependency] = None
        self._index: int = -1
        self.description = f"Edit predecessor on task {successor_id}"

    def execute(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is None:
            return
        for idx, d in enumerate(succ.dependencies):
            if d.predecessor_id == self.old_predecessor_id:
                self._old_dep = Dependency(
                    predecessor_id=d.predecessor_id,
                    link_type=d.link_type,
                    lag_minutes=d.lag_minutes,
                )
                self._index = idx
                succ.dependencies[idx] = Dependency(
                    predecessor_id=self.new_predecessor_id if self.new_predecessor_id is not None else d.predecessor_id,
                    link_type=self.new_link_type if self.new_link_type is not None else d.link_type,
                    lag_minutes=self.new_lag_minutes if self.new_lag_minutes is not None else d.lag_minutes,
                )
                break

    def undo(self, project: Project) -> None:
        succ = project.get_task(self.successor_id)
        if succ is None or self._old_dep is None:
            return
        target_pred = self.new_predecessor_id if self.new_predecessor_id is not None else self.old_predecessor_id
        for idx, d in enumerate(succ.dependencies):
            if d.predecessor_id == target_pred:
                succ.dependencies[idx] = self._old_dep
                return
        succ.dependencies.insert(max(0, min(self._index, len(succ.dependencies))), self._old_dep)


class AddResourceCommand(Command):
    def __init__(self, resource: Resource) -> None:
        self.resource = resource
        self.description = f"Add resource '{resource.name}'"

    def execute(self, project: Project) -> None:
        project.resources.append(self.resource)

    def undo(self, project: Project) -> None:
        project.resources = [r for r in project.resources if r.id != self.resource.id]


class AssignResourceCommand(Command):
    def __init__(self, assignment: Assignment) -> None:
        self.assignment = assignment
        self.description = "Assign resource"

    def execute(self, project: Project) -> None:
        project.assignments.append(self.assignment)
        task = project.get_task(self.assignment.task_id)
        if task is not None:
            project.recalculate_task_effort(task)

    def undo(self, project: Project) -> None:
        project.assignments = [a for a in project.assignments if a.id != self.assignment.id]
        task = project.get_task(self.assignment.task_id)
        if task is not None:
            project.recalculate_task_effort(task)


class EditAssignmentCommand(Command):
    def __init__(
        self,
        assignment_id: int,
        new_resource_id: Optional[int] = None,
        new_units: Optional[float] = None,
    ) -> None:
        self.assignment_id = assignment_id
        self.new_resource_id = new_resource_id
        self.new_units = new_units
        self._old_resource_id: Optional[int] = None
        self._old_units: Optional[float] = None
        self._task_id: Optional[int] = None
        self.description = "Edit resource assignment"

    def execute(self, project: Project) -> None:
        for asn in project.assignments:
            if asn.id == self.assignment_id:
                self._task_id = asn.task_id
                self._old_resource_id = asn.resource_id
                self._old_units = asn.units
                if self.new_resource_id is not None:
                    asn.resource_id = self.new_resource_id
                if self.new_units is not None:
                    asn.units = self.new_units
                task = project.get_task(asn.task_id)
                if task is not None:
                    project.recalculate_task_effort(task)
                break

    def undo(self, project: Project) -> None:
        for asn in project.assignments:
            if asn.id == self.assignment_id:
                if self._old_resource_id is not None:
                    asn.resource_id = self._old_resource_id
                if self._old_units is not None:
                    asn.units = self._old_units
                task = project.get_task(asn.task_id)
                if task is not None:
                    project.recalculate_task_effort(task)
                break


class RemoveAssignmentCommand(Command):
    def __init__(self, assignment_id: int) -> None:
        self.assignment_id = assignment_id
        self._removed: Optional[Assignment] = None
        self._index: int = -1
        self.description = "Remove resource assignment"

    def execute(self, project: Project) -> None:
        for idx, asn in enumerate(project.assignments):
            if asn.id == self.assignment_id:
                self._removed = asn
                self._index = idx
                break
        if self._removed is None:
            return
        project.assignments.pop(self._index)
        task = project.get_task(self._removed.task_id)
        if task is not None:
            project.recalculate_task_effort(task)

    def undo(self, project: Project) -> None:
        if self._removed is None:
            return
        project.assignments.insert(max(0, self._index), self._removed)
        task = project.get_task(self._removed.task_id)
        if task is not None:
            project.recalculate_task_effort(task)


class EditAssignmentWorkCommand(Command):
    """Undoable edit for an assignment's remaining_work_by_day and synced task % complete."""

    def __init__(
        self,
        assignment_id: int,
        task_id: int,
        new_remaining_by_day: dict[str, int],
        new_percent_complete: int,
        label: str = "Edit usage work",
    ) -> None:
        self.assignment_id = assignment_id
        self.task_id = task_id
        self.new_remaining_by_day = dict(new_remaining_by_day)
        self.new_percent_complete = int(new_percent_complete)
        self._old_remaining_by_day: dict[str, int] = {}
        self._old_percent_complete: int = 0
        self.description = label

    def execute(self, project: Project) -> None:
        asn = next((a for a in project.assignments if a.id == self.assignment_id), None)
        task = project.get_task(self.task_id)
        if asn is not None:
            self._old_remaining_by_day = dict(asn.remaining_work_by_day or {})
            asn.remaining_work_by_day = dict(self.new_remaining_by_day)
        if task is not None:
            self._old_percent_complete = int(task.percent_complete)
            task.percent_complete = self.new_percent_complete

    def undo(self, project: Project) -> None:
        asn = next((a for a in project.assignments if a.id == self.assignment_id), None)
        task = project.get_task(self.task_id)
        if asn is not None:
            asn.remaining_work_by_day = dict(self._old_remaining_by_day)
        if task is not None:
            task.percent_complete = self._old_percent_complete


