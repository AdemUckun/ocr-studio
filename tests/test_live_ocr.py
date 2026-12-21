import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pytest
from PySide6.QtCore import QSettings, QRect, Qt
from PySide6.QtWidgets import QApplication, QWidget
from ocr_studio.live_ocr import LiveOCR, Selector, parse_rect

@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])

@pytest.fixture
def live(app, tmp_path):
    parent = QWidget()
    parent.settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.IniFormat)
    widget = LiveOCR(parent)
    yield widget
    widget.stop(); widget.pool.waitForDone()

def test_parse_rect():
    assert parse_rect('-100, 20, 300, 40') == [-100, 20, 300, 40]
    with pytest.raises(ValueError): parse_rect('1,2,0,4')
    with pytest.raises(ValueError): parse_rect('abc')

def test_region_persistence_and_no_automatic_capture(live, app):
    from PySide6.QtWidgets import QListWidgetItem
    item = QListWidgetItem('Özel'); item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
    item.setCheckState(Qt.Checked); item.setData(Qt.UserRole, [3, 4, 100, 80]); live.regions.addItem(item)
    live.interval.setValue(2100); live.save_settings()
    parent = QWidget(); parent.settings = live.settings
    other = LiveOCR(parent)
    assert not other.timer.isActive()
    assert other.interval.value() == 2100
    assert other.regions.item(0).data(Qt.UserRole) == [3, 4, 100, 80]
    other.stop()

def test_start_pause_resume_stop(live):
    live.toggle(); assert live.timer.isActive()
    live.pause(); assert not live.timer.isActive() and live.status.text() == 'DURAKLATILDI'
    live.pause(); assert live.timer.isActive()
    live.toggle(); assert not live.timer.isActive() and live.status.text() == 'DURDU'

def test_deduplicate_and_stale_result(live):
    live.generation = 2; live.current_region = 'one'; live.started = 1
    live.finished([('merhaba', .8)], '', .2, 2)
    live.finished([('merhaba', .8)], '', .2, 2)
    live.finished([('stale', .8)], '', .2, 1)
    assert len(live.history) == 1
    assert live.source.toPlainText() == 'merhaba'

def test_selector_paints(app):
    selector = Selector(app.primaryScreen()); selector.show(); app.processEvents()
    assert not selector.grab().isNull()
    selector.close()

def test_job_translation_failure_does_not_discard_ocr(monkeypatch, app):
    import numpy as np
    from ocr_studio import live_ocr
    monkeypatch.setattr(live_ocr, 'recognize', lambda image, lang, *dirs: [('hello', .9)])
    def fail(text): raise RuntimeError('çevrimdışı')
    job = live_ocr.Job(np.zeros((5, 5, 3), dtype=np.uint8), 'en', fail, 1)
    results = []
    job.signals.done.connect(lambda *args: results.append(args))
    job.run()
    assert results[0][0] == [('hello', .9)]
    assert 'çevrimdışı' in results[0][1]

def test_selector_closes_before_emitting(app):
    from PySide6.QtTest import QTest
    from PySide6.QtCore import QPoint
    selector = Selector(app.primaryScreen()); selector.show(); app.processEvents()
    visible = []
    selector.selected.connect(lambda rect: visible.append(selector.isVisible()))
    QTest.mousePress(selector, Qt.LeftButton, pos=QPoint(10, 10))
    QTest.mouseMove(selector, QPoint(100, 80))
    QTest.mouseRelease(selector, Qt.LeftButton, pos=QPoint(100, 80))
    assert visible == [False]

def test_progress_displays_source_before_translation(live):
    live.job_progress('Çeviri yapılıyor…', [('Hello', .9)], live.generation)
    assert live.source.toPlainText() == 'Hello'
    assert live.status.text() == 'Çeviri yapılıyor…'

def test_language_options_match_installed_tesseract(live, monkeypatch):
    import pytesseract
    monkeypatch.setattr(pytesseract, 'get_languages', lambda config='': ['eng', 'rus', 'chi_sim', 'jpn', 'kor'])
    live.engine.setCurrentText('Tesseract')
    assert {live.lang.itemData(i) for i in range(live.lang.count())} == {'en', 'ru', 'zh', 'ja', 'ko'}
    assert all(live.target.findData(code) >= 0 for code in ('ru', 'zh', 'ja', 'ko'))
    live.engine.setCurrentText('Ollama (görsel OCR)')
    assert 'doğrulanamıyor' in live.language_info.text()

def test_paddle_language_model_mapping():
    from ocr_studio.languages import paddle_model
    assert paddle_model('ru') == 'cyrillic_PP-OCRv5_mobile_rec'
    assert paddle_model('ko') == 'korean_PP-OCRv5_mobile_rec'
    assert paddle_model('ja') == paddle_model('zh') == 'PP-OCRv5_server_rec'

def test_cpu_thread_setting_reaches_paddle(monkeypatch):
    import sys
    from types import SimpleNamespace
    from ocr_studio import live_ocr
    seen=[]
    class Fake:
        def __init__(self, **kwargs): seen.append(kwargs)
        def predict(self, image): return []
    monkeypatch.setitem(sys.modules, 'paddleocr', SimpleNamespace(PaddleOCR=Fake))
    live_ocr._ENGINE.clear()
    try:
        live_ocr.recognize(None, 'en', cpu_threads=3)
        assert seen[0]['cpu_threads'] == 3
    finally: live_ocr._ENGINE.clear()
