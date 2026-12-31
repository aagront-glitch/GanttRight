"""Focused dialog for selecting visible columns in table-based views."""

from __future__ import annotations

from typing import List, Set, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class TableColumnsDialog(QDialog):
    """Checkbox picker for toggling visible columns in a view's Table Area."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        columns: List[Tuple[str, str, bool]],  # (col_id, label, locked)
        hidden_ids: List[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        self._locked_ids: Set[str] = {cid for cid, _, locked in columns if locked}
        self.reset_requested: bool = False

        root = QVBoxLayout(self)
        root.setSpacing(10)

        header = QLabel(subtitle)
        header.setWordWrap(True)
        root.addWidget(header)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Select columns to display:"))
        top_row.addStretch(1)
        show_all_btn = QPushButton("Show All")
        show_all_btn.clicked.connect(self._show_all)
        top_row.addWidget(show_all_btn)
        root.addLayout(top_row)

        self.list_widget = QListWidget()
        hidden_set = set(hidden_ids)
        for cid, label, locked in columns:
            text = f"{label} (always shown)" if locked else label
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, cid)
            flags = item.flags()
            if locked:
                flags &= ~Qt.ItemFlag.ItemIsEnabled
                item.setCheckState(Qt.CheckState.Checked)
            else:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
                item.setCheckState(
                    Qt.CheckState.Unchecked if cid in hidden_set else Qt.CheckState.Checked
                )
            item.setFlags(flags)
            self.list_widget.addItem(item)
        root.addWidget(self.list_widget, 1)

        footer = QHBoxLayout()
        reset_btn = QPushButton("Reset Columns to Default")
        reset_btn.clicked.connect(self._on_reset_defaults)
        footer.addWidget(reset_btn)
        footer.addStretch(1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setText("Apply Columns")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        footer.addWidget(buttons)
        root.addLayout(footer)

    def _on_reset_defaults(self) -> None:
        self.reset_requested = True
        self._show_all()
        self.accept()

    def _show_all(self) -> None:
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item is not None:
                item.setCheckState(Qt.CheckState.Checked)

    def hidden_column_ids(self) -> List[str]:
        hidden: List[str] = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item is None:
                continue
            cid = str(item.data(Qt.ItemDataRole.UserRole) or "")
            if cid and cid not in self._locked_ids and item.checkState() != Qt.CheckState.Checked:
                hidden.append(cid)
        return hidden
