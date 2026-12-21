import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from PySide6.QtWidgets import QApplication
from ocr_studio.translator import translate
from ocr_studio.app import MainWindow

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.request_body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        out = json.dumps({'response':'Merhaba dünya'}).encode()
        self.send_response(200); self.send_header('Content-Length',str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *args): pass

def test_text_only_translation_and_overlay(tmp_path, monkeypatch):
    server = HTTPServer(('127.0.0.1',0),Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True); t.start()
    try:
        assert translate('Hello world', 'en', 'tr', f'http://127.0.0.1:{server.server_port}', 'model') == 'Merhaba dünya'
        assert 'Hello world' in server.request_body['prompt'] and 'images' not in server.request_body
    finally: server.shutdown(); t.join(); server.server_close()
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); window.live_ocr.overlay_check.setChecked(True)
    window.live_ocr.overlay.setPlainText('Merhaba dünya')
    assert window.live_ocr.overlay.isVisible()
    assert window.live_ocr.overlay.toPlainText() == 'Merhaba dünya'
    window.close()

def test_gpu_lease_handles_busy_and_preemption(monkeypatch):
    import pytest
    from ocr_studio.gpu import Lease
    lease = Lease(); calls=[]
    def fake(action, **data):
        calls.append(action)
        return {'status':'queued'} if action == 'acquire' else {'status':'done'}
    monkeypatch.setattr(lease, 'post', fake)
    with pytest.raises(RuntimeError): lease.acquire()
    lease.release()
    assert calls == ['acquire', 'release']
    lease = Lease()
    monkeypatch.setattr(lease, 'post', lambda action, **data: {'status':'running', 'preempt_requested':True})
    with pytest.raises(RuntimeError): lease.heartbeat()

def test_model_listing_and_custom_paddle_directories(monkeypatch, tmp_path):
    import sys
    from types import SimpleNamespace
    from ocr_studio import live_ocr, translator
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'models': [{'name': 'z:latest'}, {'name': 'a'}, {'name': 'a'}]}
    monkeypatch.setattr(translator.requests, 'get', lambda url, timeout: Response())
    assert translator.list_models('http://localhost:11434/') == ['a', 'z:latest']
    for name in ('det', 'rec', 'det2'):
        (tmp_path / name).mkdir(); (tmp_path / name / 'inference.yml').touch()
    det, rec, det2 = (str(tmp_path / name) for name in ('det', 'rec', 'det2'))
    calls = []
    class FakePaddle:
        def __init__(self, **kwargs): calls.append(kwargs)
        def predict(self, image): return []
    monkeypatch.setitem(sys.modules, 'paddleocr', SimpleNamespace(PaddleOCR=FakePaddle))
    live_ocr._ENGINE.clear()
    try:
        live_ocr.recognize(None, 'en', det, rec)
        live_ocr.recognize(None, 'en', det, rec)
        live_ocr.recognize(None, 'en', det2, rec)
        assert len(calls) == 2
        assert calls[0]['text_detection_model_dir'] == det
        assert calls[0]['text_recognition_model_dir'] == rec
    finally: live_ocr._ENGINE.clear()

def test_model_settings_round_trip(tmp_path, monkeypatch):
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); panel = window.live_ocr
    panel.det_dir.setText('/models/det'); panel.rec_dir.setText('/models/rec')
    panel.model.setEditText('custom:latest'); panel.save_settings()
    panel.det_dir.clear(); panel.rec_dir.clear(); panel.model.setEditText('')
    panel.load_settings()
    assert (panel.det_dir.text(), panel.rec_dir.text(), panel.model.currentText()) == ('/models/det', '/models/rec', 'custom:latest')
    window.close()

def test_ollama_ocr_sends_image_and_selected_model(monkeypatch):
    import base64
    from PIL import Image
    from ocr_studio import translator
    captured = {}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'response': 'Örnek metin'}
    def post(url, json, timeout):
        captured.update(url=url, body=json)
        return Response()
    monkeypatch.setattr(translator.requests, 'post', post)
    assert translator.recognize_image(Image.new('RGB', (4, 4)), 'http://localhost:11434', 'glm-ocr:latest') == [('Örnek metin', 1.0)]
    assert captured['body']['model'] == 'glm-ocr:latest'
    assert base64.b64decode(captured['body']['images'][0]).startswith(b'\x89PNG')

def test_ollama_model_list_populates_both_selectors(tmp_path, monkeypatch):
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); panel = window.live_ocr
    panel.model.setEditText('custom:1'); panel.ocr_model.setEditText('glm-ocr:latest')
    panel.models_loaded(['glm-ocr:latest', 'translategemma:4b'])
    assert panel.model.currentText() == 'custom:1'
    assert panel.ocr_model.currentText() == 'glm-ocr:latest'
    assert panel.model.findText('translategemma:4b') >= 0
    assert panel.ocr_model.findText('glm-ocr:latest') >= 0
    panel.save_settings(); panel.ocr_model.setEditText(''); panel.load_settings()
    assert panel.ocr_model.currentText() == 'glm-ocr:latest'
    window.close()

def test_close_hides_window_without_waiting_for_worker(tmp_path, monkeypatch):
    import time
    from PySide6.QtCore import QRunnable
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); window.show()
    class Slow(QRunnable):
        def run(self): time.sleep(.3)
    window.live_ocr.pool.start(Slow())
    started = time.monotonic(); window.close()
    assert time.monotonic() - started < .2
    assert not window.isVisible()
    window.live_ocr.pool.waitForDone(); app.processEvents(); window.close()

def test_profile_rejection_preserves_settings_and_regions(tmp_path, monkeypatch):
    import json
    from PySide6.QtWidgets import QFileDialog, QMessageBox, QListWidgetItem
    from PySide6.QtCore import Qt
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); panel = window.live_ocr
    item = QListWidgetItem('Existing'); item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
    item.setCheckState(Qt.Checked); item.setData(Qt.UserRole, [1,2,30,40]); panel.regions.addItem(item)
    panel.save_settings(); before = panel.settings.value('live_ocr/config')
    path = tmp_path / 'bad.json'; path.write_text(json.dumps({'fps': 9999, 'regions': []}))
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *args: (str(path), ''))
    warnings=[]; monkeypatch.setattr(QMessageBox, 'warning', lambda *args: warnings.append(args))
    panel.load_profile()
    assert warnings and panel.settings.value('live_ocr/config') == before
    assert panel.regions.count() == 1 and panel.regions.item(0).text() == 'Existing'
    window.close()

def test_save_preserves_unknown_profile_fields(tmp_path, monkeypatch):
    import json
    from ocr_studio import app as app_module
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    window = MainWindow(); panel = window.live_ocr
    panel.settings.setValue('live_ocr/config', json.dumps({'future_option': {'x': 3}}))
    panel.save_settings()
    assert json.loads(panel.settings.value('live_ocr/config'))['future_option'] == {'x': 3}
    window.close()

def test_guide_reset_updates_widgets_and_preserves_region(tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QListWidgetItem
    from ocr_studio import app as app_module
    from ocr_studio.settings_guide import SettingsGuide
    monkeypatch.setattr(app_module, 'ROOT', tmp_path)
    app = QApplication.instance() or QApplication([])
    w = MainWindow(); p = w.live_ocr
    item=QListWidgetItem('A'); item.setFlags(item.flags() | Qt.ItemIsUserCheckable); item.setCheckState(Qt.Checked); item.setData(Qt.UserRole,[1,2,30,40]); p.regions.addItem(item)
    p.interval.setValue(2500); p.save_settings(); guide=SettingsGuide(p.current_settings(),p)
    p.reset_from_guide(guide, 'key', 'interval')
    assert p.interval.value() == 1000 and p.regions.count() == 1
    w.close()

def test_network_timeout_settings_reach_requests(monkeypatch):
    from PIL import Image
    from ocr_studio import translator
    seen=[]
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'response': 'text'}
    def post(url, json, timeout): seen.append(timeout); return Response()
    monkeypatch.setattr(translator.requests, 'post', post)
    translator.translate('hi', 'en', 'tr', 'http://localhost', 'x', 44)
    translator.recognize_image(Image.new('RGB',(2,2)), 'http://localhost', 'x', 77)
    assert seen == [(3,44), (3,77)]

def test_corrupt_saved_settings_are_not_overwritten(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from ocr_studio import app as module
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    window = module.MainWindow(); panel = window.live_ocr
    panel.settings.setValue('live_ocr/config', '{invalid')
    panel.save_settings()
    assert panel.settings.value('live_ocr/config') == '{invalid'
    assert 'üzerine yazılmadı' in panel.status.text()
    window.close()

def test_pdf_page_setting_selects_requested_page(tmp_path, monkeypatch):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    from PySide6.QtWidgets import QApplication, QFileDialog
    from ocr_studio import app as module
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    pdf=tmp_path/'two-pages.pdf'
    with fitz.open() as document:
        document.new_page(width=100,height=80)
        document.new_page(width=200,height=80)
        document.save(pdf)
    window=module.MainWindow(); panel=window.live_ocr
    panel.pdf_page.setValue(2)
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *args:(str(pdf),''))
    captured=[]; monkeypatch.setattr(panel.pool,'start',lambda job:captured.append(job))
    panel.open_document()
    assert len(captured)==1 and captured[0].array.shape[:2] == (80,200)
    panel.busy=False; window.close()

def test_translation_temperature_reaches_server(monkeypatch):
    from ocr_studio import translator
    bodies=[]
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'response':'ok'}
    monkeypatch.setattr(translator.requests,'post',lambda url, json, timeout: (bodies.append(json) or Response()))
    translator.translate('hello','en','tr','http://localhost','model',30,0.35)
    assert bodies[0]['options']['temperature'] == .35

def test_region_border_appearance_and_queue_limit(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication, QListWidgetItem
    from PySide6.QtCore import Qt
    from ocr_studio import app as module
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(module,'ROOT',tmp_path)
    window=module.MainWindow(); panel=window.live_ocr
    item=QListWidgetItem('R'); item.setFlags(item.flags()|Qt.ItemIsUserCheckable); item.setCheckState(Qt.Checked); item.setData(Qt.UserRole,[1,2,40,50]); panel.regions.addItem(item)
    panel.border_color.setText('#123456'); panel.border_width.setValue(7); panel.show_borders.setChecked(True)
    assert panel.region_borders[0].color.name() == '#123456' and panel.region_borders[0].width == 7
    panel.clipboard_queue_limit.setValue(1); panel.clipboard_enabled.setChecked(True); panel.clip_job=object()
    app.clipboard().setText('one'); app.processEvents(); app.clipboard().setText('two'); app.processEvents()
    assert len(panel.clip_queue)==1 and 'dolu' in panel.clipboard_status.text()
    panel.clip_job=None; panel.clipboard_enabled.setChecked(False); window.close()

def test_changes_autosave_without_persisting_clipboard_mode(tmp_path, monkeypatch):
    import json
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from ocr_studio import app as module
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(module,'ROOT',tmp_path)
    w=module.MainWindow(); p=w.live_ocr
    p.clipboard_enabled.setChecked(True); p.border_width.setValue(9)
    QTest.qWait(650)
    saved=json.loads(p.settings.value('live_ocr/config'))
    assert saved['border_width']==9 and 'clipboard_enabled' not in saved
    p.clipboard_enabled.setChecked(False); w.close()

def test_custom_protocol_and_scheduler_pass_through_job(monkeypatch):
    import numpy as np
    from ocr_studio import live_ocr, gpu
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    seen = {}
    def fake_image(im, host, model, timeout, **opts):
        seen['protocol'] = opts; return [('ok', .9)]
    def fake_gpu(im, lang, det, rec, **opts):
        seen['gpu'] = opts; return [('ok', .9)]
    monkeypatch.setattr(live_ocr,'recognize_image',fake_image)
    monkeypatch.setattr(gpu,'recognize_gpu',fake_gpu)
    protocol={'endpoint':'/custom','prompt':'read'}
    opts={'scheduler_url':'http://localhost:9000','resource':'custom','priority':'test','hold_timeout':50,'heartbeat_interval':3}
    live_ocr.Job(np.zeros((4,4,3),dtype=np.uint8),'en',None,1,engine='Ollama (görsel OCR)',protocol_options=protocol).run()
    live_ocr.Job(np.zeros((4,4,3),dtype=np.uint8),'en',None,1,device='GPU (RTX 3060)',gpu_options=opts).run()
    assert seen == {'protocol':protocol,'gpu':opts}

def test_explicit_region_clear_and_concurrency(tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QListWidgetItem
    from ocr_studio import app as module
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module,'ROOT',tmp_path)
    w=module.MainWindow(); p=w.live_ocr
    item=QListWidgetItem('R'); item.setFlags(item.flags()|Qt.ItemIsUserCheckable); item.setCheckState(Qt.Checked); item.setData(Qt.UserRole,[0,0,20,20]); p.regions.addItem(item)
    p.worker_concurrency.setValue(2); assert p.pool.maxThreadCount()==2
    p.clear_regions(); assert p.regions.count()==0
    p.auto_start.setChecked(True); p.mode.setCurrentIndex(2); p.save_settings()
    import json
    data=json.loads(p.settings.value('live_ocr/config'))
    assert data['auto_start'] is True and data['worker_concurrency']==2 and data['capture_mode']==2
    p.auto_start.setChecked(False); w.close()

def test_window_fits_screen_and_actions_reflow(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from ocr_studio import app as module
    from ocr_studio.live_ocr import ResponsiveBar
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(module,'ROOT',tmp_path)
    window=module.MainWindow(); window.show(); QTest.qWait(50)
    area=window.screen().availableGeometry()
    assert window.width() <= area.width() and window.height() <= area.height()
    window.resize(500, min(600,area.height())); QTest.qWait(50)
    bars=window.findChildren(ResponsiveBar)
    assert bars and all(bar._columns <= 2 for bar in bars)
    assert window.width() <= 500
    window.close()
