from pathlib import Path
import logging
import sys
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon, QStyle, QScrollArea, QMessageBox
from .live_ocr import LiveOCR
from .messages import message
from .themes import stylesheet

ROOT = Path(__file__).resolve().parent.parent


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(message('app.title'))
        self.resize(1180, 850)
        self._initial_screen_fit_done = False
        self.settings = QSettings(str(ROOT / 'settings.ini'), QSettings.IniFormat)
        
        # Load theme from settings initially
        current_theme = self.settings.value('theme', 'dark')
        self.apply_theme(current_theme)
        
        self.closing = False
        try:
            self.live_ocr = LiveOCR(self)
        except Exception as e:
            logging.exception("Failed to initialize LiveOCR")
            QMessageBox.critical(self, message('app.error_title'), f"{message('app.init_fail')}: {str(e)}")
            sys.exit(1)
            
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.live_ocr)
        self.setCentralWidget(scroll)

        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._setup_tray()

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.style().standardIcon(QStyle.SP_ComputerIcon), self)
        menu = QMenu(self)
        
        show_action = QAction(message('tray.show'), self)
        show_action.triggered.connect(self.showNormal)
        menu.addAction(show_action)
        
        stop_action = QAction(message('tray.stop'), self)
        stop_action.triggered.connect(self.live_ocr.stop)
        menu.addAction(stop_action)
        
        quit_action = QAction(message('tray.quit'), self)
        quit_action.triggered.connect(self.close)
        menu.addAction(quit_action)
        
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.showNormal()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._initial_screen_fit_done:
            self._initial_screen_fit_done = True
            QTimer.singleShot(0, self.fit_available_screen)

    def fit_available_screen(self):
        screen = self.screen() or QApplication.primaryScreen()
        if not screen: 
            return
            
        area = screen.availableGeometry()
        # Leave room for the window manager's title bar and frame.
        max_width = max(1, area.width() - 20)
        max_height = max(1, area.height() - 48)
        
        width = min(self.width(), max_width)
        height = min(self.height(), max_height)
        self.resize(width, height)
        
        frame = self.frameGeometry()
        x = min(max(frame.x(), area.left()), max(area.left(), area.right() - frame.width() + 1))
        y = min(max(frame.y(), area.top()), max(area.top(), area.bottom() - frame.height() + 1))
        self.move(x, y)

    def apply_theme(self, theme):
        icon = (Path(__file__).parent / 'assets' / 'check.svg').as_posix()
        self.setStyleSheet(stylesheet(theme, icon))
        self.theme = theme
        self.settings.setValue('theme', theme)

    def closeEvent(self, event):
        if not self.closing:
            self.closing = True
            self.live_ocr.clipboard_enabled.setChecked(False)
            self.live_ocr.stop()
            self.live_ocr.overlay.close()
            if hasattr(self.live_ocr, 'selector'):
                self.live_ocr.selector.close()
            if self.tray:
                self.tray.hide()

        if self.live_ocr.pool.activeThreadCount():
            self.hide()
            event.ignore()
            QTimer.singleShot(200, self.close)
            return
        event.accept()

def main():
    (ROOT / 'logs').mkdir(exist_ok=True)
    logging.basicConfig(
        filename=ROOT / 'logs' / 'app.log', 
        level=logging.WARNING, 
        format='%(asctime)s %(levelname)s %(message)s'
    )
    app = QApplication(sys.argv)
    app.setApplicationName(message('app.title'))
    app.setQuitOnLastWindowClosed(True)
    w = MainWindow()
    w.show()
    return app.exec()

if __name__ == '__main__': 
    raise SystemExit(main())
