"""Command-stack based Undo/Redo engine (no full project snapshots)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List, Optional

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


class CommandStack:
    """Bounded undo/redo command history with observer hooks."""

    def __init__(self, limit: int = 100) -> None:
        self._limit = limit
        self._undo_stack: List[Command] = []
        self._redo_stack: List[Command] = []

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

    def push(self, command: Command, project: Project) -> None:
        command.execute(project)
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
