"""Dialog for creating and managing up to 30 Task Custom Fields with MS Project formulas."""

from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.custom_fields import (
    MAX_CUSTOM_FIELDS,
    CustomFieldDef,
    CustomFieldType,
    SummaryRowAction,
    evaluate_and_format_custom_field,
    next_custom_field_id,
    validate_custom_field_name,
    validate_formula_syntax,
)
from ..core.models import Project, Task

_INSERT_FIELDS: List[str] = [
    "[ID]",
    "[WBS]",
    "[Task Name]",
    "[Duration]",
    "[Start]",
    "[Finish]",
    "[% Complete]",
    "[Priority]",
    "[Total Slack]",
    "[Free Slack]",
    "[Work]",
    "[Resources]",
    "[Critical]",
    "[Milestone]",
    "[Summary]",
    "[Deadline]",
    "[Baseline Start]",
    "[Baseline Finish]",
    "[Baseline Duration]",
    "[Fixed Cost]",
    "[Cost]",
    "[Notes]",
    "[Project Start]",
    "[Project Finish]",
    "[Status Date]",
]

_INSERT_FUNCTIONS: List[tuple[str, List[str]]] = [
    (
        "Conditional",
        [
            "IIf(cond, true_val, false_val)",
            "Switch(cond1, val1, cond2, val2)",
            "Choose(index, val1, val2)",
            "Nz(value, fallback)",
        ],
    ),
    (
        "Project & Date/Time",
        [
            "ProjDateDiff([Start], [Finish])",
            'ProjDateAdd([Start], "2d")',
            'ProjDateSub([Finish], "1d")',
            "ProjDateConv([Start])",
            "ProjDurValue([Duration])",
            'ProjDurConv([Duration], "h")',
            'DateDiff("d", [Start], [Finish])',
            'DateAdd("d", 5, [Start])',
            'DatePart("m", [Start])',
            "DateSerial(2026, 1, 5)",
            'DateValue("2026-01-05")',
            "Year([Start])",
            "Month([Start])",
            "Day([Start])",
            "Weekday([Start])",
            "WeekdayName(Weekday([Start]))",
            "MonthName(Month([Start]))",
            "Date()",
            "Now()",
            "Time()",
        ],
    ),
    (
        "Conversion",
        [
            "CInt(x)",
            "CLng(x)",
            "CDbl(x)",
            "CSng(x)",
            "CCur(x)",
            "CDec(x)",
            "CStr(x)",
            "CDate(x)",
            "CBool(x)",
            "CByte(x)",
            "Val(s)",
            "Str(x)",
            "Hex(n)",
            "Oct(n)",
            "Asc(s)",
            "Chr(n)",
            "IsDate(x)",
            "IsNull(x)",
            "IsNumeric(x)",
            "IsEmpty(x)",
        ],
    ),
    (
        "Math",
        [
            "Abs(x)",
            "Round(x, 2)",
            "Int(x)",
            "Fix(x)",
            "Sgn(x)",
            "Sqr(x)",
            "Log(x)",
            "Exp(x)",
            "Sin(x)",
            "Cos(x)",
            "Tan(x)",
            "Atn(x)",
            "Rnd()",
            "Min(a, b)",
            "Max(a, b)",
        ],
    ),
    (
        "Text",
        [
            "Len(s)",
            "Left(s, n)",
            "Right(s, n)",
            "Mid(s, start, length)",
            "Trim(s)",
            "LTrim(s)",
            "RTrim(s)",
            "UCase(s)",
            "LCase(s)",
            "InStr(s, sub)",
            "InStrRev(s, sub)",
            'Replace(s, "old", "new")',
            "StrComp(s1, s2)",
            "StrConv(s, 3)",
            "StrReverse(s)",
            "Space(n)",
            'String(n, "-")',
            'Format(x, "0.00")',
        ],
    ),
]


class CustomFieldsDialog(QDialog):
    """Manage up to 30 task-only Custom Fields with MS Project formula validation and live preview."""

    def __init__(
        self,
        project: Project,
        preview_task: Optional[Task] = None,
        duration_unit: str = "days",
        hours_per_day: float = 8.0,
        days_per_week: int = 5,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Custom Fields (Tasks)")
        self.resize(860, 560)
        self._project = project
        self._preview_task = preview_task or (project.tasks[0] if project.tasks else None)
        self._duration_unit = duration_unit
        self._hours_per_day = hours_per_day
        self._days_per_week = days_per_week

        # Work on a local copy until the user clicks OK / Save
        self.fields: List[CustomFieldDef] = [
            CustomFieldDef(
                field_id=cf.field_id,
                name=cf.name,
                field_type=cf.field_type,
                formula=cf.formula,
                summary_action=cf.summary_action,
            )
            for cf in project.custom_fields
        ]
        self.added_field_ids: List[str] = []
        self.removed_field_ids: List[str] = []
        self._orig_ids = {cf.field_id for cf in self.fields}
        self._editing_id: Optional[str] = None

        root = QVBoxLayout(self)
        root.setSpacing(10)

        intro = QLabel(
            f"Create up to {MAX_CUSTOM_FIELDS} task-only Custom Fields for this project "
            "(not applied to resources). Formulas support standard math, comparison, logic, "
            "text operators, and Microsoft Project custom field functions. A leading '=' is optional."
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        split = QSplitter(Qt.Orientation.Horizontal)

        # Left pane: list of defined custom fields
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 6, 0)
        left_layout.setSpacing(6)

        self.count_label = QLabel()
        self.count_label.setStyleSheet("font-weight: 600;")
        left_layout.addWidget(self.count_label)

        self.field_list = QListWidget()
        self.field_list.currentRowChanged.connect(self._on_list_row_changed)
        left_layout.addWidget(self.field_list, 1)

        list_btns = QHBoxLayout()
        self.new_btn = QPushButton("New Field")
        self.new_btn.clicked.connect(self._start_new_field)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.clicked.connect(self._delete_selected)
        list_btns.addWidget(self.new_btn)
        list_btns.addWidget(self.delete_btn)
        left_layout.addLayout(list_btns)

        split.addWidget(left)

        # Right pane: field editor
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        form = QFormLayout()
        form.setSpacing(8)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g., Risk Score, Schedule Status, Target Date")
        self.name_edit.setMaxLength(50)
        self.name_edit.textChanged.connect(self._update_validation_and_preview)
        form.addRow("Custom Field Name:", self.name_edit)

        self.summary_combo = QComboBox()
        for sa in SummaryRowAction:
            self.summary_combo.addItem(sa.label, sa.value)
        self.summary_combo.setCurrentIndex(self.summary_combo.findData(SummaryRowAction.NONE.value))
        self.summary_combo.setToolTip(
            "Choose what to display on Summary (parent) rows for this custom field."
        )
        self.summary_combo.currentIndexChanged.connect(self._update_validation_and_preview)
        form.addRow("Summary Rows:", self.summary_combo)

        self.type_combo = QComboBox()
        for ft in CustomFieldType:
            self.type_combo.addItem(ft.label, ft.value)
        self.type_combo.currentIndexChanged.connect(self._update_validation_and_preview)
        form.addRow("Field Type:", self.type_combo)
        right_layout.addLayout(form)

        self.name_error_label = QLabel()
        self.name_error_label.setStyleSheet("color: #C62828; font-size: 11px;")
        self.name_error_label.setWordWrap(True)
        self.name_error_label.setVisible(False)
        right_layout.addWidget(self.name_error_label)

        formula_hdr = QHBoxLayout()
        formula_lbl = QLabel("Field Formula (leading '=' optional):")
        formula_lbl.setStyleSheet("font-weight: 600;")
        formula_hdr.addWidget(formula_lbl)
        formula_hdr.addStretch(1)

        insert_field_btn = QPushButton("Insert Field ▾")
        field_menu = QMenu(insert_field_btn)
        for token in _INSERT_FIELDS:
            field_menu.addAction(token, lambda tok=token: self._insert_text(tok))
        other_cfs = [cf for cf in self.fields]
        if other_cfs:
            field_menu.addSeparator()
            for cf in other_cfs:
                tok = f"[{cf.name}]"
                field_menu.addAction(tok, lambda t=tok: self._insert_text(t))
        insert_field_btn.setMenu(field_menu)
        formula_hdr.addWidget(insert_field_btn)

        insert_fn_btn = QPushButton("Insert Function ▾")
        fn_menu = QMenu(insert_fn_btn)
        for cat, items in _INSERT_FUNCTIONS:
            sub = fn_menu.addMenu(cat)
            for snippet in items:
                sub.addAction(snippet, lambda s=snippet: self._insert_text(s))
        insert_fn_btn.setMenu(fn_menu)
        formula_hdr.addWidget(insert_fn_btn)
        right_layout.addLayout(formula_hdr)

        self.formula_edit = QPlainTextEdit()
        mono = QFont("Monospace")
        mono.setStyleHint(QFont.StyleHint.TypeWriter)
        mono.setPointSize(10)
        self.formula_edit.setFont(mono)
        self.formula_edit.setMinimumHeight(180)
        self.formula_edit.setPlaceholderText(
            'Example:\nIIf([% Complete] = 100, "Done", IIf([Critical], "At Risk", "On Track"))\n\n'
            "Or with leading = (ignored during computation):\n=ProjDateDiff([Start], [Finish]) / [Minutes Per Day]"
        )
        self.formula_edit.textChanged.connect(self._update_validation_and_preview)
        right_layout.addWidget(self.formula_edit, 1)

        self.formula_status_label = QLabel()
        self.formula_status_label.setWordWrap(True)
        right_layout.addWidget(self.formula_status_label)

        save_field_row = QHBoxLayout()
        self.apply_field_btn = QPushButton("Add / Update Field")
        self.apply_field_btn.clicked.connect(self._save_current_field)
        save_field_row.addWidget(self.apply_field_btn)
        save_field_row.addStretch(1)
        right_layout.addLayout(save_field_row)

        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 2)
        root.addWidget(split, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setText("Save Changes")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._refresh_list()
        if self.fields:
            self.field_list.setCurrentRow(0)
        else:
            self._start_new_field()

    def _insert_text(self, snippet: str) -> None:
        self.formula_edit.insertPlainText(snippet)
        self.formula_edit.setFocus()

    def _refresh_list(self) -> None:
        self.field_list.blockSignals(True)
        self.field_list.clear()
        for cf in self.fields:
            item = QListWidgetItem(f"{cf.name}  ({cf.field_type.label})")
            item.setData(Qt.ItemDataRole.UserRole, cf.field_id)
            self.field_list.addItem(item)
        self.field_list.blockSignals(False)
        self.count_label.setText(f"Project Custom Fields ({len(self.fields)} / {MAX_CUSTOM_FIELDS})")
        self.new_btn.setEnabled(len(self.fields) < MAX_CUSTOM_FIELDS)

    def _on_list_row_changed(self, row: int) -> None:
        if 0 <= row < len(self.fields):
            cf = self.fields[row]
            self._editing_id = cf.field_id
            self.name_edit.setText(cf.name)
            sa_idx = self.summary_combo.findData(cf.summary_action.value)
            self.summary_combo.setCurrentIndex(max(0, sa_idx))
            idx = self.type_combo.findData(cf.field_type.value)
            if idx >= 0:
                self.type_combo.setCurrentIndex(idx)
            self.formula_edit.setPlainText(cf.formula)
            self.apply_field_btn.setText("Update Field")
            self.delete_btn.setEnabled(True)
            self._update_validation_and_preview()
        else:
            self.delete_btn.setEnabled(False)

    def _start_new_field(self) -> None:
        if len(self.fields) >= MAX_CUSTOM_FIELDS:
            QMessageBox.information(
                self,
                "Limit Reached",
                f"Projects can have up to {MAX_CUSTOM_FIELDS} Custom Fields.",
            )
            return
        self.field_list.clearSelection()
        self.field_list.setCurrentRow(-1)
        self._editing_id = None
        self.name_edit.clear()
        self.summary_combo.setCurrentIndex(self.summary_combo.findData(SummaryRowAction.NONE.value))
        self.type_combo.setCurrentIndex(self.type_combo.findData(CustomFieldType.TEXT.value))
        self.formula_edit.clear()
        self.apply_field_btn.setText("Add Field")
        self.delete_btn.setEnabled(False)
        self._update_validation_and_preview()
        self.name_edit.setFocus()

    def _delete_selected(self) -> None:
        row = self.field_list.currentRow()
        if not (0 <= row < len(self.fields)):
            return
        removed = self.fields.pop(row)
        if removed.field_id in self._orig_ids and removed.field_id not in self.removed_field_ids:
            self.removed_field_ids.append(removed.field_id)
        if removed.field_id in self.added_field_ids:
            self.added_field_ids.remove(removed.field_id)
        self._refresh_list()
        if self.fields:
            self.field_list.setCurrentRow(min(row, len(self.fields) - 1))
        else:
            self._start_new_field()

    def _update_validation_and_preview(self) -> None:
        raw_name = self.name_edit.text()
        name_err = (
            validate_custom_field_name(raw_name, self.fields, editing_id=self._editing_id)
            if raw_name.strip() or self._editing_id is not None
            else None
        )
        if name_err:
            self.name_error_label.setText(name_err)
            self.name_error_label.setVisible(True)
        else:
            self.name_error_label.setVisible(False)

        formula = self.formula_edit.toPlainText().strip()
        if not formula:
            self.formula_status_label.setStyleSheet("color: #607068; font-size: 11px;")
            self.formula_status_label.setText("Formula is blank (optional). Column displays empty/No values.")
            return

        syntax_err = validate_formula_syntax(formula)
        if syntax_err:
            self.formula_status_label.setStyleSheet("color: #C62828; font-size: 11px;")
            self.formula_status_label.setText(f"Formula error: {syntax_err}")
            return

        if self._preview_task is not None:
            ftype = CustomFieldType(str(self.type_combo.currentData() or "text"))
            sact = SummaryRowAction(str(self.summary_combo.currentData() or "none"))
            temp_cf = CustomFieldDef(
                field_id=self._editing_id or "__preview__",
                name=raw_name.strip() or "Preview",
                field_type=ftype,
                formula=formula,
                summary_action=sact,
            )
            val = evaluate_and_format_custom_field(
                temp_cf,
                self._preview_task,
                self._project,
                duration_unit=self._duration_unit,
                hours_per_day=self._hours_per_day,
                days_per_week=self._days_per_week,
            )
            self.formula_status_label.setStyleSheet("color: #1D6F42; font-size: 11px;")
            self.formula_status_label.setText(
                f"Valid formula · Preview on '{self._preview_task.name}': {val or '(blank)'}"
            )
        else:
            self.formula_status_label.setStyleSheet("color: #1D6F42; font-size: 11px;")
            self.formula_status_label.setText("Valid formula syntax.")

    def _save_current_field(self) -> bool:
        cleaned_name = self.name_edit.text().strip()
        name_err = validate_custom_field_name(cleaned_name, self.fields, editing_id=self._editing_id)
        if name_err:
            self.name_error_label.setText(name_err)
            self.name_error_label.setVisible(True)
            self.name_edit.setFocus()
            return False

        formula = self.formula_edit.toPlainText().strip()
        if formula:
            syntax_err = validate_formula_syntax(formula)
            if syntax_err:
                self.formula_status_label.setStyleSheet("color: #C62828; font-size: 11px;")
                self.formula_status_label.setText(f"Formula error: {syntax_err}")
                self.formula_edit.setFocus()
                return False

        ftype = CustomFieldType(str(self.type_combo.currentData() or "text"))
        sact = SummaryRowAction(str(self.summary_combo.currentData() or "none"))
        if self._editing_id is not None:
            for i, cf in enumerate(self.fields):
                if cf.field_id == self._editing_id:
                    self.fields[i] = CustomFieldDef(
                        field_id=cf.field_id,
                        name=cleaned_name,
                        field_type=ftype,
                        formula=formula,
                        summary_action=sact,
                    )
                    self._refresh_list()
                    self.field_list.setCurrentRow(i)
                    return True
        else:
            if len(self.fields) >= MAX_CUSTOM_FIELDS:
                QMessageBox.warning(
                    self,
                    "Limit Reached",
                    f"Projects can have at most {MAX_CUSTOM_FIELDS} Custom Fields.",
                )
                return False
            new_id = next_custom_field_id(self.fields)
            self.fields.append(
                CustomFieldDef(
                    field_id=new_id,
                    name=cleaned_name,
                    field_type=ftype,
                    formula=formula,
                    summary_action=sact,
                )
            )
            self.added_field_ids.append(new_id)
            self._editing_id = new_id
            self._refresh_list()
            self.field_list.setCurrentRow(len(self.fields) - 1)
            return True
        return False

    def _on_accept(self) -> None:
        # Commit any pending edits typed in the form before closing
        has_input = bool(self.name_edit.text().strip() or self.formula_edit.toPlainText().strip())
        if has_input:
            current = next((c for c in self.fields if c.field_id == self._editing_id), None)
            dirty = (
                current is None
                or current.name != self.name_edit.text().strip()
                or current.field_type.value != str(self.type_combo.currentData() or "text")
                or current.summary_action.value != str(self.summary_combo.currentData() or "none")
                or current.formula != self.formula_edit.toPlainText().strip()
            )
            if dirty and not self._save_current_field():
                return
        self.accept()
