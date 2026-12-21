import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pytest
from PySide6.QtWidgets import QApplication
from ocr_studio.themes import stylesheet


def test_theme_switch_and_overlay_independence(tmp_path, monkeypatch):
    from ocr_studio import app as module
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = module.MainWindow()
    assert window.theme == 'dark' and '#18232f' in window.styleSheet()
    overlay = window.live_ocr.overlay
    overlay.appearance('#ffffff', '#202020', 85, 18)
    original = overlay.styleSheet()
    window.apply_theme('light')
    assert window.theme == 'light' and '#f2f5f8' in window.styleSheet()
    assert overlay.styleSheet() == original
    window.apply_theme('dark')
    assert window.theme == 'dark' and overlay.styleSheet() == original
    window.close()


def test_unknown_theme_rejected():
    with pytest.raises(ValueError):
        stylesheet('missing', '/tmp/icon.svg')

def test_theme_choice_is_persisted_and_legacy_defaults_dark(tmp_path, monkeypatch):
    from ocr_studio import app as module
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    window = module.MainWindow()
    assert window.theme == 'dark'
    window.live_ocr.theme.setCurrentIndex(window.live_ocr.theme.findData('light'))
    assert window.theme == 'light'
    window.live_ocr.save_settings(); window.close()
    other = module.MainWindow()
    assert other.theme == 'light'
    other.close()

def test_dependency_state_tracks_engine_and_borders(tmp_path, monkeypatch):
    from ocr_studio import app as module
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    window = module.MainWindow(); panel = window.live_ocr
    panel.engine.setCurrentText('PaddleOCR')
    assert panel.rec_dir.isEnabled() and not panel.ocr_timeout.isEnabled()
    panel.engine.setCurrentText('Ollama (görsel OCR)')
    assert panel.ocr_timeout.isEnabled() and not panel.rec_dir.isEnabled()
    panel.show_borders.setChecked(True); assert panel.border_width.isEnabled()
    panel.show_borders.setChecked(False); assert not panel.border_width.isEnabled()
    window.close()
