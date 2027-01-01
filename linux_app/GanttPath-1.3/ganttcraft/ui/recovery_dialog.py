"""Crash Recovery prompt and Recovery Snapshots browser dialogs."""

from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.i18n import t
from ..io.recovery import RecoverySnapshot


class CrashRecoveryDialog(QDialog):
    """Startup prompt shown when GanttPath detects an unclean exit with unsaved auto-saved work."""

    ACTION_RECOVER = "recover"
    ACTION_DISCARD = "discard"
    ACTION_BROWSE = "browse"

    def __init__(
        self,
        snapshot: RecoverySnapshot,
        all_snapshots: List[RecoverySnapshot],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("rec.title", "Recover Unsaved Work — GanttPath"))
        self.setMinimumWidth(480)
        self.setModal(True)
        self.action: str = self.ACTION_DISCARD
        self.selected_snapshot: RecoverySnapshot = snapshot

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)

        heading = QLabel(t("rec.heading", "GanttPath found an auto-saved schedule from your last session."))
        h_font = QFont()
        h_font.setBold(True)
        h_font.setPointSize(11)
        heading.setFont(h_font)
        heading.setWordWrap(True)
        layout.addWidget(heading)

        desc = QLabel(
            t(
                "rec.desc",
                "It looks like the app closed before your latest changes were saved. "
                "You can recover the auto-saved snapshot or discard it and start fresh.",
            )
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        src_line = snapshot.source_file if snapshot.source_file else t("rec.unsaved", "Unsaved new project")
        details = QLabel(
            f"{t('rec.project', 'Project')}:  {snapshot.title}\n"
            f"{t('rec.tasks', 'Tasks')}:  {snapshot.task_count}\n"
            f"{t('rec.autosaved', 'Auto-saved')}:  {snapshot.formatted_time()}\n"
            f"{t('rec.source', 'Source file')}:  {src_line}"
        )
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        details.setStyleSheet("padding: 10px; border: 1px solid rgba(128,128,128,0.35); border-radius: 6px;")
        layout.addWidget(details)

        btn_row = QHBoxLayout()
        if len(all_snapshots) > 1:
            browse_btn = QPushButton(t("rec.view_all", "View All Backups ({count})", count=len(all_snapshots)))
            browse_btn.clicked.connect(self._on_browse)
            btn_row.addWidget(browse_btn)
        btn_row.addStretch(1)

        discard_btn = QPushButton(t("rec.discard", "Discard"))
        discard_btn.clicked.connect(self._on_discard)
        btn_row.addWidget(discard_btn)

        recover_btn = QPushButton(t("rec.recover", "Recover Schedule"))
        recover_btn.setDefault(True)
        recover_btn.clicked.connect(self._on_recover)
        btn_row.addWidget(recover_btn)
        layout.addLayout(btn_row)

    def _on_recover(self) -> None:
        self.action = self.ACTION_RECOVER
        self.accept()

    def _on_discard(self) -> None:
        self.action = self.ACTION_DISCARD
        self.reject()

    def _on_browse(self) -> None:
        self.action = self.ACTION_BROWSE
        self.accept()


class RecoverySnapshotsDialog(QDialog):
    """Browse, restore, or delete rolling auto-save recovery snapshots."""

    def __init__(
        self,
        snapshots: List[RecoverySnapshot],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("rec.browser_title", "Auto-Save & Recovery Snapshots"))
        self.resize(560, 360)
        self._snapshots = list(snapshots)
        self.selected_snapshot: Optional[RecoverySnapshot] = None
        self.deleted_ids: List[str] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        intro = QLabel(
            t(
                "rec.browser_intro",
                "Select a rolling auto-save backup to restore into the workspace. "
                "Restoring keeps your original file untouched until you explicitly Save.",
            )
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _it: self._on_restore())
        layout.addWidget(self.list_widget, 1)
        self._populate()

        btn_row = QHBoxLayout()
        self.delete_btn = QPushButton(t("rec.delete_selected", "Delete Selected"))
        self.delete_btn.clicked.connect(self._on_delete)
        btn_row.addWidget(self.delete_btn)
        btn_row.addStretch(1)

        close_btn = QPushButton(t("common.close", "Close"))
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)

        self.restore_btn = QPushButton(t("rec.restore_selected", "Restore Selected"))
        self.restore_btn.setDefault(True)
        self.restore_btn.clicked.connect(self._on_restore)
        btn_row.addWidget(self.restore_btn)
        layout.addLayout(btn_row)

    def _populate(self) -> None:
        self.list_widget.clear()
        for snap in self._snapshots:
            src = snap.source_file or t("rec.unsaved", "Unsaved project")
            item = QListWidgetItem(
                f"{snap.title}  —  {snap.formatted_time()}  ({snap.task_count} {t('rec.tasks', 'tasks').lower()})\n    {src}"
            )
            item.setData(Qt.ItemDataRole.UserRole, snap.snapshot_id)
            self.list_widget.addItem(item)
        if self._snapshots:
            self.list_widget.setCurrentRow(0)
        has_items = bool(self._snapshots)
        self.restore_btn.setEnabled(has_items)
        self.delete_btn.setEnabled(has_items)

    def _on_delete(self) -> None:
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self._snapshots)):
            return
        snap = self._snapshots.pop(row)
        self.deleted_ids.append(snap.snapshot_id)
        self._populate()

    def _on_restore(self) -> None:
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self._snapshots)):
            return
        self.selected_snapshot = self._snapshots[row]
        self.accept()
