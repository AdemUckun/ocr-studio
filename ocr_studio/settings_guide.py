"""Read-only guide generated from the same metadata as the settings."""
from __future__ import annotations

import json
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QPushButton, QHBoxLayout, QLineEdit,
)

from .configuration import guide_rows
from .messages import message as msg

# Category values in metadata are also stable reset identifiers.
CATEGORY_MESSAGE_IDS = {
    'OCR': 'settings.category.ocr', 'Çeviri': 'settings.category.translation',
    'Diller': 'settings.category.languages', 'Görüntü': 'settings.category.image',
    'Geçmiş': 'settings.category.history', 'Yakalama': 'settings.category.capture',
    'Katman': 'settings.category.overlay', 'Pano': 'settings.category.clipboard',
}


def display_value(value):
    if isinstance(value, bool):
        return msg('guide.on') if value else msg('guide.off')
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if value is None or value == '':
        return '—'
    return str(value)


def limits_text(spec):
    if spec.choices:
        return ', '.join(spec.choices)
    if spec.minimum is not None and spec.maximum is not None:
        return f'{spec.minimum}–{spec.maximum}'
    if spec.kind is bool:
        return msg('guide.on_off')
    return '—'


class SettingsGuide(QDialog):
    """Build guide rows from metadata; callers can refresh as settings change."""

    reset_requested = Signal(str, str)  # ("key", "category", or "all", identifier)

    def __init__(self, values=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(msg('guide.title'))
        screen = parent.screen() if parent is not None else None
        if screen:
            area = screen.availableGeometry(); self.resize(min(1100, max(1, area.width()-20)), min(600, max(1, area.height()-48)))
        else: self.resize(1100, 600)
        layout = QVBoxLayout(self)
        heading = QLabel(msg('guide.title'))
        heading.setObjectName('sectionTitle')
        layout.addWidget(heading)
        note = QLabel(msg('guide.note'))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.search = QLineEdit(); self.search.setPlaceholderText(msg('custom.guide_search')); self.search.setAccessibleName(msg('custom.guide_search')); self.search.textChanged.connect(self.filter_rows); layout.addWidget(self.search)
        self.table = QTableWidget(self)
        self.table.setAccessibleName(msg('guide.accessible_name'))
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([msg('guide.category'), msg('guide.setting'), msg('guide.level'), msg('guide.current'), msg('guide.default'), msg('guide.limits'), msg('guide.applied'), msg('guide.description')])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)
        reset_row = QHBoxLayout()
        self.reset_key_button = QPushButton(msg('guide.reset_setting'))
        self.reset_category_button = QPushButton(msg('guide.reset_category'))
        self.reset_key_button.setEnabled(False); self.reset_category_button.setEnabled(False)
        self.reset_key_button.clicked.connect(lambda: self._request_reset('key'))
        self.reset_category_button.clicked.connect(lambda: self._request_reset('category'))
        self.reset_all_button = QPushButton(msg('guide.reset_all'))
        self.reset_all_button.clicked.connect(lambda: self.reset_requested.emit('all', ''))
        reset_row.addWidget(self.reset_key_button); reset_row.addWidget(self.reset_category_button); reset_row.addWidget(self.reset_all_button); reset_row.addStretch()
        layout.addLayout(reset_row)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        buttons = QDialogButtonBox(QDialogButtonBox.Close, parent=self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.set_values(values or {})

    def set_values(self, values):
        rows = guide_rows(values)
        self._specs = [spec for spec, _ in rows]
        self.table.setRowCount(len(rows))
        for index, (spec, current) in enumerate(rows):
            description = spec.description
            if spec.depends_on:
                description += msg('guide.depends_on', option=spec.depends_on)
            if not spec.persisted:
                description += msg('guide.session_only')
            columns = (msg(CATEGORY_MESSAGE_IDS[spec.category]) if spec.category in CATEGORY_MESSAGE_IDS else spec.category, spec.label,
                       msg('guide.advanced') if spec.level == 'advanced' else msg('guide.normal'),
                       display_value(current), display_value(spec.default),
                       limits_text(spec), spec.applied, description)
            for column, value in enumerate(columns):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                item.setToolTip(value)
                self.table.setItem(index, column, item)
        self.filter_rows(self.search.text())

    def filter_rows(self, text):
        term = text.casefold().strip()
        for row in range(self.table.rowCount()):
            content = ' '.join(self.table.item(row, col).text() for col in range(self.table.columnCount()) if self.table.item(row, col))
            self.table.setRowHidden(row, bool(term) and term not in content.casefold())
    def _selection_changed(self):
        row = self.table.currentRow()
        valid = 0 <= row < len(self._specs)
        spec = self._specs[row] if valid else None
        enabled = bool(spec and spec.persisted and spec.resettable)
        self.reset_key_button.setEnabled(enabled)
        self.reset_category_button.setEnabled(enabled)

    def _request_reset(self, kind):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._specs):
            return
        spec = self._specs[row]
        if not spec.persisted or not spec.resettable:
            return
        self.reset_requested.emit(kind, spec.key if kind == 'key' else spec.category)
