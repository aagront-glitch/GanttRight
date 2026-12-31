"""Floating, moveable, modeless Task Details window for Usage views."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QVBoxLayout

from ..core.models import Project, Task
from ..io.config_store import FileSettingsConfig
from .task_inspector import TaskInspectorPane
from .themes import get_palette


class _HeaderDragFilter(QObject):
    """Allows dragging the floating dialog by its inner header bar as well as its title bar."""

    def __init__(self, dialog: QDialog) -> None:
        super().__init__(dialog)
        self._dialog = dialog
        self._drag_offset: Optional[QPoint] = None

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # type: ignore[override]
        et = event.type()
        if et == QEvent.Type.MouseButtonPress and getattr(event, "button", None):
            if event.button() == Qt.MouseButton.LeftButton:  # type: ignore[attr-defined]
                gpos = event.globalPosition().toPoint()  # type: ignore[attr-defined]
                self._drag_offset = gpos - self._dialog.frameGeometry().topLeft()
                return True
        elif et == QEvent.Type.MouseMove and self._drag_offset is not None:
            gpos = event.globalPosition().toPoint()  # type: ignore[attr-defined]
            self._dialog.move(gpos - self._drag_offset)
            return True
        elif et == QEvent.Type.MouseButtonRelease:
            self._drag_offset = None
        return super().eventFilter(obj, event)


class TaskDetailsDialog(QDialog):
    """Floating, moveable, non-modal Task Details window wrapping TaskInspectorPane.

    Stays above the main window while allowing users to reposition it freely and
    inspect or edit the Usage View underneath without closing the dialog.
    """

    field_edited = pyqtSignal(int, str, object)
    duration_edited = pyqtSignal(int, int, bool)
    add_link_requested = pyqtSignal(int, int, str, float)
    update_link_requested = pyqtSignal(int, int, int, str, float)
    remove_link_requested = pyqtSignal(int, int)
    assign_resource_requested = pyqtSignal(int, int, float)
    update_assignment_requested = pyqtSignal(int, int, float)
    remove_assignment_requested = pyqtSignal(int)

    def __init__(
        self,
        task: Task,
        project: Project,
        file_settings: FileSettingsConfig,
        theme: str = "colorful",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Task Information — #{task.id} {task.name}")
        # Modeless floating tool window: freely moveable & never blocks the Usage View underneath
        self.setModal(False)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setMinimumSize(400, 520)
        self.resize(450, 620)
        self._theme = theme

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.pane = TaskInspectorPane(theme=theme)
        self.pane.setMinimumWidth(0)
        self.pane.setMaximumWidth(16777215)
        self.pane.set_task(task, project, file_settings)
        self.pane.field_edited.connect(self.field_edited.emit)
        self.pane.duration_edited.connect(self.duration_edited.emit)
        self.pane.add_link_requested.connect(self.add_link_requested.emit)
        self.pane.update_link_requested.connect(self.update_link_requested.emit)
        self.pane.remove_link_requested.connect(self.remove_link_requested.emit)
        self.pane.assign_resource_requested.connect(self.assign_resource_requested.emit)
        self.pane.update_assignment_requested.connect(self.update_assignment_requested.emit)
        self.pane.remove_assignment_requested.connect(self.remove_assignment_requested.emit)
        self.pane.close_requested.connect(self.close)
        layout.addWidget(self.pane, 1)

        # Allow moving the window by dragging the inner header strip too
        self._drag_filter = _HeaderDragFilter(self)
        self.pane._header_wrap.setCursor(Qt.CursorShape.SizeAllCursor)
        self.pane._header_wrap.setToolTip("Drag to move Task Information window")
        self.pane._header_wrap.installEventFilter(self._drag_filter)

        self._task_id = task.id
        self.apply_theme(theme)

    @property
    def task_id(self) -> int:
        return self._task_id

    def apply_theme(self, theme: str) -> None:
        self._theme = theme
        pal = get_palette(theme)
        self.setStyleSheet(
            f"QDialog {{ background-color: {pal.surface}; color: {pal.text}; }}"
        )
        self.pane.apply_theme(theme)

    def refresh_task(
        self,
        task: Optional[Task],
        project: Project,
        file_settings: FileSettingsConfig,
    ) -> None:
        if task is None:
            return
        self._task_id = task.id
        self.setWindowTitle(f"Task Information — #{task.id} {task.name}")
        self.pane.set_task(task, project, file_settings)
