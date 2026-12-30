import type { ProjectConfig, ProjectFile } from '../../types/project';
import { getQtTokens, pyEsc } from './qtCompat';

export function buildDeskNotesFiles(config: ProjectConfig): ProjectFile[] {
  const qt = getQtTokens(config.qtBinding);
  const slug = config.packageSlug;

  const storagePy = `"""SQLite repository stored under the XDG data directory on Linux."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class NoteRecord:
    id: int
    title: str
    folder: str
    body: str
    pinned: bool
    updated_at: str


def default_db_path() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    app_dir = base / "${pyEsc(slug)}"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir / "notes.db"


class NoteStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_db_path()
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                folder TEXT NOT NULL DEFAULT 'Inbox',
                body TEXT NOT NULL DEFAULT '',
                pinned INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.conn.commit()
        count = self.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        if count == 0:
            self.create_note(
                title="Welcome to ${pyEsc(config.appName)}",
                folder="Inbox",
                body=(
                    "# Getting Started\\n\\n"
                    "All notes are saved locally in SQLite under:\\n"
                    f"\`{self.db_path}\`\\n\\n"
                    "- Use **Ctrl+N** to create a new note\\n"
                    "- Use **Ctrl+F** to filter notes instantly\\n"
                    "- Toggle **Preview** to render Markdown\\n"
                ),
                pinned=True,
            )

    def list_notes(self, query: str = "", folder: str = "All") -> list[NoteRecord]:
        sql = "SELECT * FROM notes WHERE 1=1"
        params: list[object] = []
        if folder != "All":
            sql += " AND folder = ?"
            params.append(folder)
        if query.strip():
            like = f"%{query.strip()}%"
            sql += " AND (title LIKE ? OR body LIKE ?)"
            params.extend([like, like])
        sql += " ORDER BY pinned DESC, updated_at DESC"
        rows = self.conn.execute(sql, params).fetchall()
        return [
            NoteRecord(
                id=row["id"],
                title=row["title"],
                folder=row["folder"],
                body=row["body"],
                pinned=bool(row["pinned"]),
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def create_note(self, title: str, folder: str = "Inbox", body: str = "", pinned: bool = False) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur = self.conn.execute(
            "INSERT INTO notes (title, folder, body, pinned, updated_at) VALUES (?, ?, ?, ?, ?)",
            (title, folder, body, int(pinned), now),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update_note(self, note_id: int, title: str, folder: str, body: str, pinned: bool) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            "UPDATE notes SET title = ?, folder = ?, body = ?, pinned = ?, updated_at = ? WHERE id = ?",
            (title, folder, body, int(pinned), now, note_id),
        )
        self.conn.commit()

    def delete_note(self, note_id: int) -> None:
        self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
`;

  const windowPy = `"""Main window for ${config.appName}."""

from __future__ import annotations

from ${qt.pkg}.QtCore import QTimer, Qt
from ${qt.pkg}.${qt.actionImport} import QAction
from ${qt.pkg}.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__
from .storage import NoteRecord, NoteStore


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Notes & Tasks")
        self.store = NoteStore()
        self.current_note_id: int | None = None
        self._loading = False

        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.setInterval(450)
        self.autosave_timer.timeout.connect(self.save_current_note)

        self._build_menu()
        self._build_ui()
        self.reload_list(select_first=True)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        new_action = QAction("New Note", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.create_note)
        file_menu.addAction(new_action)

        find_action = QAction("Find Notes", self)
        find_action.setShortcut("Ctrl+F")
        find_action.triggered.connect(lambda: self.search_input.setFocus())
        file_menu.addAction(find_action)

        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

    def _build_ui(self) -> None:
        splitter = QSplitter(${qt.horizontal})

        sidebar = QWidget()
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 14, 10, 14)
        side_layout.setSpacing(10)

        top_row = QHBoxLayout()
        app_label = QLabel("${pyEsc(config.appName)}")
        app_label.setObjectName("sectionTitle")
        top_row.addWidget(app_label)
        top_row.addStretch()
        new_btn = QPushButton("New")
        new_btn.setObjectName("primaryButton")
        new_btn.clicked.connect(self.create_note)
        top_row.addWidget(new_btn)
        side_layout.addLayout(top_row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search notes...")
        self.search_input.textChanged.connect(lambda: self.reload_list())
        side_layout.addWidget(self.search_input)

        self.folder_filter = QComboBox()
        self.folder_filter.addItems(["All", "Inbox", "Work", "Linux", "Archive"])
        self.folder_filter.currentTextChanged.connect(lambda: self.reload_list())
        side_layout.addWidget(self.folder_filter)

        self.notes_list = QListWidget()
        self.notes_list.currentItemChanged.connect(self._on_note_selected)
        side_layout.addWidget(self.notes_list)

        editor_panel = QWidget()
        edit_layout = QVBoxLayout(editor_panel)
        edit_layout.setContentsMargins(14, 14, 16, 14)
        edit_layout.setSpacing(10)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Note title")
        self.title_input.textChanged.connect(self._schedule_save)
        meta_row.addWidget(self.title_input, 1)

        self.folder_combo = QComboBox()
        self.folder_combo.addItems(["Inbox", "Work", "Linux", "Archive"])
        self.folder_combo.currentTextChanged.connect(self._schedule_save)
        meta_row.addWidget(self.folder_combo)

        self.pin_checkbox = QCheckBox("Pinned")
        self.pin_checkbox.stateChanged.connect(self._schedule_save)
        meta_row.addWidget(self.pin_checkbox)

        self.preview_btn = QPushButton("Preview Markdown")
        self.preview_btn.setCheckable(True)
        self.preview_btn.toggled.connect(self._toggle_preview)
        meta_row.addWidget(self.preview_btn)

        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("dangerButton")
        delete_btn.clicked.connect(self.delete_current_note)
        meta_row.addWidget(delete_btn)
        edit_layout.addLayout(meta_row)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Write in plain text or Markdown...")
        self.editor.textChanged.connect(self._schedule_save)
        edit_layout.addWidget(self.editor)

        self.preview = QTextBrowser()
        self.preview.setVisible(False)
        edit_layout.addWidget(self.preview)

        splitter.addWidget(sidebar)
        splitter.addWidget(editor_panel)
        splitter.setSizes([270, 780])

        self.setCentralWidget(splitter)
        self.statusBar().showMessage(f"Database: {self.store.db_path}")

    def reload_list(self, select_id: int | None = None, select_first: bool = False) -> None:
        query = self.search_input.text()
        folder = self.folder_filter.currentText()
        notes = self.store.list_notes(query=query, folder=folder)

        self._loading = True
        self.notes_list.clear()
        target_row = -1
        for idx, note in enumerate(notes):
            prefix = "[Pinned] " if note.pinned else ""
            item = QListWidgetItem(f"{prefix}{note.title}\\n{note.folder} · {note.updated_at}")
            item.setData(${config.qtBinding === 'PyQt6' ? 'Qt.ItemDataRole.UserRole' : 'Qt.UserRole'}, note)
            self.notes_list.addItem(item)
            if select_id is not None and note.id == select_id:
                target_row = idx
        self._loading = False

        if target_row >= 0:
            self.notes_list.setCurrentRow(target_row)
        elif select_first and self.notes_list.count() > 0:
            self.notes_list.setCurrentRow(0)

    def _on_note_selected(self, current: QListWidgetItem | None) -> None:
        if self._loading or current is None:
            return
        note: NoteRecord = current.data(${config.qtBinding === 'PyQt6' ? 'Qt.ItemDataRole.UserRole' : 'Qt.UserRole'})
        self._loading = True
        self.current_note_id = note.id
        self.title_input.setText(note.title)
        self.folder_combo.setCurrentText(note.folder)
        self.pin_checkbox.setChecked(note.pinned)
        self.editor.setPlainText(note.body)
        if self.preview_btn.isChecked():
            self.preview.setMarkdown(note.body)
        self._loading = False

    def _schedule_save(self) -> None:
        if not self._loading and self.current_note_id is not None:
            self.autosave_timer.start()

    def save_current_note(self) -> None:
        if self.current_note_id is None:
            return
        title = self.title_input.text().strip() or "Untitled Note"
        folder = self.folder_combo.currentText()
        body = self.editor.toPlainText()
        pinned = self.pin_checkbox.isChecked()
        self.store.update_note(self.current_note_id, title, folder, body, pinned)
        self.statusBar().showMessage(f"Saved · {title}")
        self.reload_list(select_id=self.current_note_id)

    def create_note(self) -> None:
        folder = self.folder_filter.currentText()
        if folder == "All":
            folder = "Inbox"
        new_id = self.store.create_note("Untitled Note", folder=folder, body="")
        self.reload_list(select_id=new_id)
        self.title_input.selectAll()
        self.title_input.setFocus()

    def delete_current_note(self) -> None:
        if self.current_note_id is None:
            return
        reply = QMessageBox.question(
            self,
            "Delete Note",
            "Delete the selected note permanently?",
            ${qt.msgYes} | ${qt.msgNo},
            ${qt.msgNo},
        )
        if reply != ${qt.msgYes}:
            return
        self.store.delete_note(self.current_note_id)
        self.current_note_id = None
        self.title_input.clear()
        self.editor.clear()
        self.preview.clear()
        self.reload_list(select_first=True)
        self.statusBar().showMessage("Note deleted")

    def _toggle_preview(self, show_preview: bool) -> None:
        self.editor.setVisible(not show_preview)
        self.preview.setVisible(show_preview)
        if show_preview:
            self.preview.setMarkdown(self.editor.toPlainText())

    def closeEvent(self, event) -> None:
        self.autosave_timer.stop()
        self.save_current_note()
        self.store.close()
        super().closeEvent(event)
`;

  return [
    {
      path: `${slug}/storage.py`,
      language: 'python',
      description: 'XDG-compliant SQLite storage layer with full CRUD and search filtering.',
      content: storagePy,
    },
    {
      path: `${slug}/window.py`,
      language: 'python',
      description: 'Split-pane notes window with search, pinning, Markdown preview, and autosave.',
      content: windowPy,
    },
  ];
}
