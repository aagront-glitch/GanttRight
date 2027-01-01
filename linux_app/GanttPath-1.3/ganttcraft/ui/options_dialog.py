"""Options dialog featuring theme switching, language selector, and Ribbon customization."""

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

from ..core.i18n import available_languages, t, tr_command, tr_group, tr_tab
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
        self.setWindowTitle(t("options.title", "GanttPath Options"))
        self.resize(740, 560)
        self.config = deepcopy(config)
        self._on_open_recovery = on_open_recovery

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), t("options.tab_general", "General & Theme"))
        tabs.addTab(self._build_ribbon_tab(), t("options.tab_ribbon", "Customize Ribbon"))
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if ok_btn:
            ok_btn.setText(t("common.ok", "OK"))
        if cancel_btn:
            cancel_btn.setText(t("common.cancel", "Cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        row = QHBoxLayout()
        row.addWidget(QLabel(t("options.theme_label", "Application Theme:")))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem(t("options.theme_light", "Light"), "light")
        self.theme_combo.addItem(t("options.theme_dark", "Dark"), "dark")
        self.theme_combo.addItem(t("options.theme_colorful", "Colorful Accent"), "colorful")
        idx = self.theme_combo.findData(self.config.theme)
        self.theme_combo.setCurrentIndex(max(0, idx))
        self.theme_combo.currentIndexChanged.connect(
            lambda: setattr(self.config, "theme", self.theme_combo.currentData())
        )
        row.addWidget(self.theme_combo)
        row.addStretch()
        layout.addLayout(row)

        lang_row = QHBoxLayout()
        lang_row.addWidget(QLabel(t("options.lang_label", "Language:")))
        self.lang_combo = QComboBox()
        self.lang_combo.setMinimumWidth(260)
        self.lang_combo.addItem(t("options.lang_auto", "Auto-detect (System Language)"), "auto")
        for entry in available_languages():
            code = entry["code"]
            native = entry["native_name"]
            eng = entry["english_name"]
            label = native if native == eng else f"{native} ({eng})"
            if entry["source"] == "user":
                label = f"{label} [{t('cli.lang_user', 'user pack')}]"
            self.lang_combo.addItem(label, code)
        lang_idx = self.lang_combo.findData(self.config.language or "auto")
        self.lang_combo.setCurrentIndex(max(0, lang_idx))
        self.lang_combo.currentIndexChanged.connect(
            lambda: setattr(self.config, "language", str(self.lang_combo.currentData() or "auto"))
        )
        lang_row.addWidget(self.lang_combo)
        lang_row.addStretch()
        layout.addLayout(lang_row)

        lang_hint = QLabel(
            t(
                "options.lang_hint",
                "All 8 languages are built in (no download needed). Custom JSON packs can also be placed "
                "in ~/.config/ganttcraft/locales/ or installed via `ganttpath lang install <file.json>`. "
                "Changes apply immediately; some dialogs update fully after restart.",
            )
        )
        lang_hint.setWordWrap(True)
        lang_hint.setStyleSheet("font-size: 11px; opacity: 0.85;")
        layout.addWidget(lang_hint)

        recovery_box = QGroupBox(t("options.autosave_group", "Auto Save & Crash Recovery").replace("&", "&&"))
        rv = QVBoxLayout(recovery_box)
        rv.setSpacing(10)

        self.autosave_chk = QCheckBox(
            t("options.autosave_enable", "Enable automatic recovery snapshots in the background")
        )
        self.autosave_chk.setChecked(bool(self.config.autosave_enabled))
        self.autosave_chk.toggled.connect(self._on_autosave_toggled)
        rv.addWidget(self.autosave_chk)

        interval_row = QHBoxLayout()
        interval_row.addWidget(QLabel(t("options.autosave_interval", "Save recovery snapshot every:")))
        self.interval_combo = QComboBox()
        for mins in (1, 2, 5, 10, 15):
            lbl = (
                t("options.minute_one", "{n} minute", n=mins)
                if mins == 1
                else t("options.minute_many", "{n} minutes", n=mins)
            )
            self.interval_combo.addItem(lbl, mins)
        i_idx = self.interval_combo.findData(self.config.autosave_interval_minutes)
        self.interval_combo.setCurrentIndex(i_idx if i_idx >= 0 else 1)
        self.interval_combo.currentIndexChanged.connect(
            lambda: setattr(self.config, "autosave_interval_minutes", int(self.interval_combo.currentData() or 2))
        )
        interval_row.addWidget(self.interval_combo)
        interval_row.addStretch()
        rv.addLayout(interval_row)

        keep_row = QHBoxLayout()
        keep_row.addWidget(QLabel(t("options.autosave_keep", "Keep rolling recovery backups:")))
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
            t(
                "options.autosave_hint",
                "Snapshots are written atomically to ~/.local/share/GanttPath/recovery/ and never overwrite "
                "your project file until you explicitly click Save.",
            )
        )
        hint.setWordWrap(True)
        rv.addWidget(hint)

        if self._on_open_recovery is not None:
            browse_row = QHBoxLayout()
            browse_btn = QPushButton(t("options.view_recovery", "View Recovery Snapshots..."))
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
        left.addWidget(QLabel(t("options.available_commands", "Available Commands")))
        self.cmd_list = QListWidget()
        for cid, label in sorted(
            ((k, tr_command(k, v)) for k, v in COMMAND_LABELS.items()),
            key=lambda kv: kv[1],
        ):
            item = QListWidgetItem(label)
            item.setData(256, cid)
            self.cmd_list.addItem(item)
        left.addWidget(self.cmd_list, 1)
        layout.addLayout(left, 1)

        # Middle transfer buttons
        mid = QVBoxLayout()
        mid.addStretch()
        add_btn = QPushButton(t("options.add", "Add →"))
        add_btn.clicked.connect(self._add_command)
        rem_btn = QPushButton(t("options.remove", "← Remove"))
        rem_btn.clicked.connect(self._remove_command)
        size_btn = QPushButton(t("options.toggle_icon_size", "Toggle Icon Size"))
        size_btn.clicked.connect(self._toggle_icon_size)
        mid.addWidget(add_btn)
        mid.addWidget(rem_btn)
        mid.addWidget(size_btn)
        mid.addStretch()
        layout.addLayout(mid)

        # Ribbon tabs & groups column
        right = QVBoxLayout()
        right.addWidget(QLabel(t("options.ribbon_tabs_commands", "Ribbon Tabs & Commands")))
        self.tab_list = QListWidget()
        self.tab_list.currentRowChanged.connect(self._refresh_tab_details)
        right.addWidget(self.tab_list, 1)

        tab_btns = QHBoxLayout()
        self.visible_chk = QCheckBox(t("options.show_selected_tab", "Show selected tab"))
        self.visible_chk.toggled.connect(self._toggle_tab_visibility)
        tab_btns.addWidget(self.visible_chk)
        new_tab_btn = QPushButton(t("options.new_tab", "New Tab"))
        new_tab_btn.clicked.connect(self._create_custom_tab)
        tab_btns.addWidget(new_tab_btn)
        up_btn = QPushButton(t("options.up", "Up"))
        up_btn.clicked.connect(lambda: self._move_tab(-1))
        down_btn = QPushButton(t("options.down", "Down"))
        down_btn.clicked.connect(lambda: self._move_tab(1))
        tab_btns.addWidget(up_btn)
        tab_btns.addWidget(down_btn)
        right.addLayout(tab_btns)

        self.group_items_list = QListWidget()
        right.addWidget(self.group_items_list, 1)

        reset_btn = QPushButton(t("options.reset_ribbon", "Reset Ribbon to Defaults"))
        reset_btn.clicked.connect(self._reset_defaults)
        right.addWidget(reset_btn)

        layout.addLayout(right, 2)
        self._reload_tabs()
        return page

    def _reload_tabs(self) -> None:
        self.tab_list.clear()
        for tab in self.config.ribbon.tabs:
            suffix = "" if tab.visible else t("options.hidden_suffix", " (hidden)")
            self.tab_list.addItem(f"{tr_tab(tab.tab_id, tab.label)}{suffix}")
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
            g_label = tr_group(g.group_id, g.label)
            for item in g.items:
                label = tr_command(item.command_id, COMMAND_LABELS.get(item.command_id, item.command_id))
                self.group_items_list.addItem(f"[{g_label}] {label} ({item.size})")

    def _toggle_tab_visibility(self, checked: bool) -> None:
        row = self.tab_list.currentRow()
        if 0 <= row < len(self.config.ribbon.tabs):
            tab = self.config.ribbon.tabs[row]
            tab.visible = checked
            suffix = "" if checked else t("options.hidden_suffix", " (hidden)")
            self.tab_list.item(row).setText(f"{tr_tab(tab.tab_id, tab.label)}{suffix}")

    def _move_tab(self, delta: int) -> None:
        row = self.tab_list.currentRow()
        target = row + delta
        tabs = self.config.ribbon.tabs
        if 0 <= row < len(tabs) and 0 <= target < len(tabs):
            tabs[row], tabs[target] = tabs[target], tabs[row]
            self._reload_tabs()
            self.tab_list.setCurrentRow(target)

    def _create_custom_tab(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            t("options.new_custom_tab", "New Custom Tab"),
            t("options.tab_label_prompt", "Tab label:"),
        )
        if ok and name.strip():
            slug = name.strip().lower().replace(" ", "_")
            self.config.ribbon.tabs.append(
                RibbonTabConfig(
                    tab_id=f"custom_{slug}",
                    label=name.strip(),
                    keytip=name.strip()[0].upper(),
                    custom=True,
                    groups=[
                        RibbonGroupConfig(
                            group_id=f"grp_{slug}",
                            label=t("options.custom_group", "Custom Group"),
                        )
                    ],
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
            tab.groups.append(
                RibbonGroupConfig(
                    group_id=f"{tab.tab_id}_grp",
                    label=t("options.commands_group", "Commands"),
                )
            )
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
