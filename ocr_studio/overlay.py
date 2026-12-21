from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QTextEdit
from .messages import message

class TranslationOverlay(QTextEdit):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setWindowTitle(message('overlay.title'))
        self.setReadOnly(True)
        self.resize(420, 150)
    def appearance(self, foreground, background, opacity, size):
        fg, bg = QColor(foreground), QColor(background)
        if not fg.isValid() or not bg.isValid(): raise ValueError(message('overlay.invalid_color'))
        self.setStyleSheet(f'QTextEdit {{ color: {fg.name()}; background: {bg.name()}; }}')
        self.setFont(QFont('Sans Serif', size))
        self.setWindowOpacity(opacity / 100)

    def update_text(self, text):
        if self.toPlainText() != text:
            self.setPlainText(text)