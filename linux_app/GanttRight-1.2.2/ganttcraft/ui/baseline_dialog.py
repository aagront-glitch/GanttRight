"""Save Baseline dialog managing the Main Baseline plus 9 additional baselines with timestamps."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..core.models import BASELINE_SLOT_COUNT, Project, get_baseline_label


def _fmt_ts(record) -> str:
    if record is None:
        return "Not saved yet"
    return record.saved_at.strftime("%b %d, %Y  %I:%M %p").replace("  0", "  ")


class SaveBaselineDialog(QDialog):
    """Popup for saving, clearing, and selecting Main Baseline or Baseline 1..9."""

    def __init__(self, project: Project, selected_task_id: Optional[int] = None, parent=None) -> None:
        super().__init__(parent)
        self.project = project
        self.selected_task_id = selected_task_id
        self.selected_slot = project.active_baseline_slot if 0 <= project.active_baseline_slot < BASELINE_SLOT_COUNT else 0
        self.setWindowTitle("Save Baseline")
        self.resize(620, 460)
        self._build_ui()
        self._refresh_table()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        subtitle = QLabel("Save the Main Baseline or up to 9 additional baseline snapshots and view when each was last saved.")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self.table = QTableWidget(BASELINE_SLOT_COUNT, 4)
        self.table.setHorizontalHeaderLabels(["Baseline", "Last Saved", "Tasks", "Gantt Display"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.currentCellChanged.connect(self._on_row_changed)
        root.addWidget(self.table, 1)

        scope_row = QHBoxLayout()
        scope_row.addWidget(QLabel("Save for:"))
        self.scope_all = QRadioButton(f"Entire project ({len(self.project.tasks)} tasks)")
        self.scope_all.setChecked(True)
        sel_task = self.project.get_task(self.selected_task_id) if self.selected_task_id is not None else None
        sel_label = f"Selected task ({sel_task.name})" if sel_task else "Selected task"
        self.scope_one = QRadioButton(sel_label)
        self.scope_one.setEnabled(sel_task is not None)
        scope_row.addWidget(self.scope_all)
        scope_row.addWidget(self.scope_one)
        scope_row.addStretch()
        self.show_chk = QCheckBox("Display on Gantt chart")
        self.show_chk.setChecked(True)
        scope_row.addWidget(self.show_chk)
        root.addLayout(scope_row)

        footer = QHBoxLayout()
        self.clear_btn = QPushButton("Clear Baseline")
        self.clear_btn.clicked.connect(self._clear_selected)
        self.show_btn = QPushButton("Show on Gantt")
        self.show_btn.clicked.connect(self._show_selected)
        footer.addWidget(self.clear_btn)
        footer.addWidget(self.show_btn)
        footer.addStretch()

        cancel_btn = QPushButton("Close")
        cancel_btn.clicked.connect(self.accept)
        self.save_btn = QPushButton("Save Baseline")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._save_selected)
        footer.addWidget(cancel_btn)
        footer.addWidget(self.save_btn)
        root.addLayout(footer)

    def _refresh_table(self) -> None:
        self.table.blockSignals(True)
        for slot in range(BASELINE_SLOT_COUNT):
            rec = self.project.baselines.get(slot)
            name_item = QTableWidgetItem(get_baseline_label(slot))
            ts_item = QTableWidgetItem(_fmt_ts(rec))
            cnt_item = QTableWidgetItem(str(len(rec.tasks)) if rec else "—")
            cnt_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            disp_item = QTableWidgetItem("Showing" if self.project.active_baseline_slot == slot else "")
            disp_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(slot, 0, name_item)
            self.table.setItem(slot, 1, ts_item)
            self.table.setItem(slot, 2, cnt_item)
            self.table.setItem(slot, 3, disp_item)
        self.table.selectRow(self.selected_slot)
        self.table.blockSignals(False)
        self._update_buttons()

    def _on_row_changed(self, row: int) -> None:
        if 0 <= row < BASELINE_SLOT_COUNT:
            self.selected_slot = row
            self._update_buttons()

    def _update_buttons(self) -> None:
        rec = self.project.baselines.get(self.selected_slot)
        label = get_baseline_label(self.selected_slot)
        self.clear_btn.setEnabled(rec is not None)
        self.clear_btn.setText(f"Clear {label}")
        self.show_btn.setEnabled(rec is not None and self.project.active_baseline_slot != self.selected_slot)
        self.save_btn.setText(f"Overwrite {label}" if rec is not None else f"Save {label}")

    def _save_selected(self) -> None:
        task_ids = [self.selected_task_id] if (self.scope_one.isChecked() and self.selected_task_id is not None) else None
        self.project.save_baseline(self.selected_slot, task_ids=task_ids, set_active=self.show_chk.isChecked())
        self.accept()

    def _clear_selected(self) -> None:
        self.project.clear_baseline(self.selected_slot)
        self._refresh_table()

    def _show_selected(self) -> None:
        if self.selected_slot in self.project.baselines:
            self.project.active_baseline_slot = self.selected_slot
            self._refresh_table()
