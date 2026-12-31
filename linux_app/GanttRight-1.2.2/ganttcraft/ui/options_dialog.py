"""Options dialog featuring theme switching and full Ribbon & Menus customization."""

from __future__ import annotations

from copy import deepcopy

from typing import Callable, Optional

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..io.config_store import (
    AppConfig,
    RibbonGroupConfig,
    RibbonItemConfig,
    RibbonTabConfig,
    default_ribbon_config,
)
from .ribbon import COMMAND_LABELS


class OptionsDialog(QDialog):
    def __init__(
        self,
        config: AppConfig,
        parent: QWidget | None = None,
        on_open_recovery: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("GanttRight Options")
        self.resize(740, 520)
        self.config = deepcopy(config)
        self._on_open_recovery = on_open_recovery

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), "General & Theme")
        tabs.addTab(self._build_ribbon_tab(), "Customize Ribbon")
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        row = QHBoxLayout()
        row.addWidget(QLabel("Application Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Light", "light")
        self.theme_combo.addItem("Dark", "dark")
        self.theme_combo.addItem("Colorful Accent", "colorful")
        idx = self.theme_combo.findData(self.config.theme)
        self.theme_combo.setCurrentIndex(max(0, idx))
        self.theme_combo.currentIndexChanged.connect(
            lambda: setattr(self.config, "theme", self.theme_combo.currentData())
        )
        row.addWidget(self.theme_combo)
        row.addStretch()
        layout.addLayout(row)

        recovery_box = QGroupBox("Auto Save && Crash Recovery")
        rv = QVBoxLayout(recovery_box)
        rv.setSpacing(10)

        self.autosave_chk = QCheckBox("Enable automatic recovery snapshots in the background")
        self.autosave_chk.setChecked(bool(self.config.autosave_enabled))
        self.autosave_chk.toggled.connect(self._on_autosave_toggled)
        rv.addWidget(self.autosave_chk)

        interval_row = QHBoxLayout()
        interval_row.addWidget(QLabel("Save recovery snapshot every:"))
        self.interval_combo = QComboBox()
        for mins in (1, 2, 5, 10, 15):
            self.interval_combo.addItem(f"{mins} minute{'s' if mins != 1 else ''}", mins)
        i_idx = self.interval_combo.findData(self.config.autosave_interval_minutes)
        self.interval_combo.setCurrentIndex(i_idx if i_idx >= 0 else 1)
        self.interval_combo.currentIndexChanged.connect(
            lambda: setattr(self.config, "autosave_interval_minutes", int(self.interval_combo.currentData() or 2))
        )
        interval_row.addWidget(self.interval_combo)
        interval_row.addStretch()
        rv.addLayout(interval_row)

        keep_row = QHBoxLayout()
        keep_row.addWidget(QLabel("Keep rolling recovery backups:"))
        self.keep_spin = QSpinBox()
        self.keep_spin.setRange(1, 30)
        self.keep_spin.setValue(int(self.config.autosave_keep_backups))
        self.keep_spin.valueChanged.connect(
            lambda val: setattr(self.config, "autosave_keep_backups", int(val))
        )
        keep_row.addWidget(self.keep_spin)
        keep_row.addStretch()
        rv.addLayout(keep_row)

        self.interval_combo.setEnabled(bool(self.config.autosave_enabled))
        self.keep_spin.setEnabled(bool(self.config.autosave_enabled))

        hint = QLabel(
            "Snapshots are written atomically to ~/.config/ganttcraft/recovery/ and never overwrite "
            "your project file until you explicitly click Save."
        )
        hint.setWordWrap(True)
        rv.addWidget(hint)

        if self._on_open_recovery is not None:
            browse_row = QHBoxLayout()
            browse_btn = QPushButton("View Recovery Snapshots...")
            browse_btn.clicked.connect(self._on_open_recovery)
            browse_row.addWidget(browse_btn)
            browse_row.addStretch()
            rv.addLayout(browse_row)

        layout.addWidget(recovery_box)
        layout.addStretch()
        return page

    def _on_autosave_toggled(self, checked: bool) -> None:
        self.config.autosave_enabled = bool(checked)
        self.interval_combo.setEnabled(bool(checked))
        self.keep_spin.setEnabled(bool(checked))

    def _build_ribbon_tab(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # Available commands column
        left = QVBoxLayout()
        left.addWidget(QLabel("Available Commands"))
        self.cmd_list = QListWidget()
        for cid, label in sorted(COMMAND_LABELS.items(), key=lambda kv: kv[1]):
            item = QListWidgetItem(label)
            item.setData(256, cid)
            self.cmd_list.addItem(item)
        left.addWidget(self.cmd_list, 1)
        layout.addLayout(left, 1)

        # Middle transfer buttons
        mid = QVBoxLayout()
        mid.addStretch()
        add_btn = QPushButton("Add →")
        add_btn.clicked.connect(self._add_command)
        rem_btn = QPushButton("← Remove")
        rem_btn.clicked.connect(self._remove_command)
        size_btn = QPushButton("Toggle Icon Size")
        size_btn.clicked.connect(self._toggle_icon_size)
        mid.addWidget(add_btn)
        mid.addWidget(rem_btn)
        mid.addWidget(size_btn)
        mid.addStretch()
        layout.addLayout(mid)

        # Ribbon tabs & groups column
        right = QVBoxLayout()
        right.addWidget(QLabel("Ribbon Tabs & Commands"))
        self.tab_list = QListWidget()
        self.tab_list.currentRowChanged.connect(self._refresh_tab_details)
        right.addWidget(self.tab_list, 1)

        tab_btns = QHBoxLayout()
        self.visible_chk = QCheckBox("Show selected tab")
        self.visible_chk.toggled.connect(self._toggle_tab_visibility)
        tab_btns.addWidget(self.visible_chk)
        new_tab_btn = QPushButton("New Tab")
        new_tab_btn.clicked.connect(self._create_custom_tab)
        tab_btns.addWidget(new_tab_btn)
        up_btn = QPushButton("Up")
        up_btn.clicked.connect(lambda: self._move_tab(-1))
        down_btn = QPushButton("Down")
        down_btn.clicked.connect(lambda: self._move_tab(1))
        tab_btns.addWidget(up_btn)
        tab_btns.addWidget(down_btn)
        right.addLayout(tab_btns)

        self.group_items_list = QListWidget()
        right.addWidget(self.group_items_list, 1)

        reset_btn = QPushButton("Reset Ribbon to Defaults")
        reset_btn.clicked.connect(self._reset_defaults)
        right.addWidget(reset_btn)

        layout.addLayout(right, 2)
        self._reload_tabs()
        return page

    def _reload_tabs(self) -> None:
        self.tab_list.clear()
        for tab in self.config.ribbon.tabs:
            suffix = "" if tab.visible else " (hidden)"
            self.tab_list.addItem(f"{tab.label}{suffix}")
        if self.config.ribbon.tabs:
            self.tab_list.setCurrentRow(0)

    def _refresh_tab_details(self, row: int) -> None:
        self.group_items_list.clear()
        if not (0 <= row < len(self.config.ribbon.tabs)):
            return
        tab = self.config.ribbon.tabs[row]
        self.visible_chk.blockSignals(True)
        self.visible_chk.setChecked(tab.visible)
        self.visible_chk.blockSignals(False)
        for g in tab.groups:
            for item in g.items:
                label = COMMAND_LABELS.get(item.command_id, item.command_id)
                self.group_items_list.addItem(f"[{g.label}] {label} ({item.size})")

    def _toggle_tab_visibility(self, checked: bool) -> None:
        row = self.tab_list.currentRow()
        if 0 <= row < len(self.config.ribbon.tabs):
            self.config.ribbon.tabs[row].visible = checked
            self.tab_list.item(row).setText(
                self.config.ribbon.tabs[row].label + ("" if checked else " (hidden)")
            )

    def _move_tab(self, delta: int) -> None:
        row = self.tab_list.currentRow()
        target = row + delta
        tabs = self.config.ribbon.tabs
        if 0 <= row < len(tabs) and 0 <= target < len(tabs):
            tabs[row], tabs[target] = tabs[target], tabs[row]
            self._reload_tabs()
            self.tab_list.setCurrentRow(target)

    def _create_custom_tab(self) -> None:
        name, ok = QInputDialog.getText(self, "New Custom Tab", "Tab label:")
        if ok and name.strip():
            slug = name.strip().lower().replace(" ", "_")
            self.config.ribbon.tabs.append(
                RibbonTabConfig(
                    tab_id=f"custom_{slug}",
                    label=name.strip(),
                    keytip=name.strip()[0].upper(),
                    custom=True,
                    groups=[RibbonGroupConfig(group_id=f"grp_{slug}", label="Custom Group")],
                )
            )
            self._reload_tabs()
            self.tab_list.setCurrentRow(len(self.config.ribbon.tabs) - 1)

    def _add_command(self) -> None:
        cmd_item = self.cmd_list.currentItem()
        t_row = self.tab_list.currentRow()
        if cmd_item is None or not (0 <= t_row < len(self.config.ribbon.tabs)):
            return
        cid = cmd_item.data(256)
        tab = self.config.ribbon.tabs[t_row]
        if not tab.groups:
            tab.groups.append(RibbonGroupConfig(group_id=f"{tab.tab_id}_grp", label="Commands"))
        tab.groups[0].items.append(RibbonItemConfig(command_id=cid, size="large"))
        self._refresh_tab_details(t_row)

    def _remove_command(self) -> None:
        t_row = self.tab_list.currentRow()
        i_row = self.group_items_list.currentRow()
        if not (0 <= t_row < len(self.config.ribbon.tabs)) or i_row < 0:
            return
        cursor = 0
        for g in self.config.ribbon.tabs[t_row].groups:
            if i_row < cursor + len(g.items):
                g.items.pop(i_row - cursor)
                break
            cursor += len(g.items)
        self._refresh_tab_details(t_row)

    def _toggle_icon_size(self) -> None:
        t_row = self.tab_list.currentRow()
        i_row = self.group_items_list.currentRow()
        if not (0 <= t_row < len(self.config.ribbon.tabs)) or i_row < 0:
            return
        cursor = 0
        for g in self.config.ribbon.tabs[t_row].groups:
            if i_row < cursor + len(g.items):
                item = g.items[i_row - cursor]
                item.size = "small" if item.size == "large" else "large"
                break
            cursor += len(g.items)
        self._refresh_tab_details(t_row)

    def _reset_defaults(self) -> None:
        self.config.ribbon = default_ribbon_config()
        self._reload_tabs()
