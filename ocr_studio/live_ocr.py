"""Explicitly started local screen OCR."""
from __future__ import annotations

import locale
import json
import os
import subprocess
from collections import deque
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal, QRect, QMimeData
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton,
    QSpinBox, QSplitter, QTextEdit, QVBoxLayout, QWidget, QTabWidget, QScrollArea, QProgressBar, QGridLayout, QSizePolicy)

from .translator import translate as translate_text, list_models, recognize_image
from .overlay import TranslationOverlay
from .messages import message as msg
from .languages import LANGUAGE_LABELS, TESSERACT_LANGS, paddle_model
from .configuration import BY_KEY, defaults, parse_profile, merged_settings, reset_settings
from .settings_guide import SettingsGuide

# Paddle models are loaded only after the user starts OCR, and never on a GPU.
_ENGINE = {}

def recognize(image, lang, det_dir="", rec_dir="", cpu_threads=2):
    key = (lang, det_dir, rec_dir, cpu_threads)
    if key not in _ENGINE:
        for directory in (det_dir, rec_dir):
            if directory and not (Path(directory) / 'inference.yml').is_file():
                raise ValueError(msg('live.gecersiz_paddle_model_klasoru_value0_inference_y', value0=directory))
        _ENGINE.clear()
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
        os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(Path(__file__).resolve().parent.parent / 'models'))
        locale.setlocale(locale.LC_NUMERIC, 'C')  # Qt applies tr_TR; protobuf inside paddle then rejects the default '0.8'
        from paddleocr import PaddleOCR
        _ENGINE[key] = PaddleOCR(device='cpu', cpu_threads=cpu_threads, enable_mkldnn=False, text_detection_model_name='PP-OCRv5_mobile_det', text_recognition_model_name=paddle_model(lang),
            text_detection_model_dir=det_dir or None, text_recognition_model_dir=rec_dir or None,
            use_doc_orientation_classify=False, use_doc_unwarping=False,
            use_textline_orientation=False, text_rec_score_thresh=0.0)
    result = _ENGINE[key].predict(image)
    lines = []
    for page in result:
        data = page.json.get('res', page.json)
        for text, score in zip(data.get('rec_texts', []), data.get('rec_scores', [])):
            if text.strip():
                lines.append((text.strip(), float(score)))
    return lines

class Signals(QObject):
    done = Signal(object, object, float, int)
    error = Signal(str, int)
    progress = Signal(str, object, int)

class Job(QRunnable):
    def __init__(self, array, lang, translate, generation, engine='PaddleOCR', scale=100, gray=False, contrast=100, brightness=100, sharpen=100, threshold=0, rotation=0, device='CPU', det_dir='', rec_dir='', ocr_host='', ocr_model='', cpu_threads=2, ocr_timeout=120, protocol_options=None, gpu_options=None):
        super().__init__()
        self.array, self.lang, self.translate, self.generation = array, lang, translate, generation
        self.engine, self.scale, self.gray, self.contrast = engine, scale, gray, contrast
        self.brightness, self.sharpen, self.threshold, self.rotation, self.device = brightness, sharpen, threshold, rotation, device
        self.det_dir, self.rec_dir = det_dir, rec_dir
        self.ocr_host, self.ocr_model, self.cpu_threads, self.ocr_timeout = ocr_host, ocr_model, cpu_threads, ocr_timeout
        self.protocol_options = protocol_options or {}; self.gpu_options = gpu_options or {}
        self.signals = Signals()
    def run(self):
        start = time.monotonic()
        try:
            from PIL import Image, ImageEnhance, ImageOps
            im = Image.fromarray(self.array)
            if self.scale != 100: im = im.resize((max(1, im.width*self.scale//100), max(1, im.height*self.scale//100)))
            if self.gray: im = ImageOps.grayscale(im).convert('RGB')
            if self.contrast != 100: im = ImageEnhance.Contrast(im).enhance(self.contrast/100)
            if self.brightness != 100: im = ImageEnhance.Brightness(im).enhance(self.brightness/100)
            if self.sharpen != 100: im = ImageEnhance.Sharpness(im).enhance(self.sharpen/100)
            if self.rotation: im = im.rotate(self.rotation, expand=True, fillcolor='white')
            if self.threshold: im = ImageOps.grayscale(im).point(lambda px: 255 if px >= self.threshold else 0).convert('RGB')
            self.signals.progress.emit(msg('live.metin_taraniyor'), None, self.generation)
            if self.engine == 'Tesseract':
                if self.device != 'CPU': raise ValueError(msg('live.tesseract_yalniz_cpu_uzerinde_calisir'))
                import pytesseract
                data = pytesseract.image_to_data(im, lang=TESSERACT_LANGS[self.lang], output_type=pytesseract.Output.DICT)
                grouped = {}  # image_to_data yields words; the UI and history expect visual lines
                for key, text, score in zip(zip(data['block_num'], data['par_num'], data['line_num']), data['text'], data['conf']):
                    if text.strip(): grouped.setdefault(key, []).append((text.strip(), max(0., float(score))/100))
                lines = [(' '.join(t for t, _ in words), min(c for _, c in words)) for words in grouped.values()]
            elif self.engine == 'Ollama (görsel OCR)':
                lines = recognize_image(im, self.ocr_host, self.ocr_model, self.ocr_timeout, **self.protocol_options)
            elif self.device == 'GPU (RTX 3060)':
                from .gpu import recognize_gpu
                lines = recognize_gpu(np.array(im), self.lang, self.det_dir, self.rec_dir, **self.gpu_options)
            else:
                lines = recognize(np.array(im), self.lang, self.det_dir, self.rec_dir, self.cpu_threads) if self.cpu_threads != 2 else recognize(np.array(im), self.lang, self.det_dir, self.rec_dir)
            translated = ''
            if self.translate and lines:
                self.signals.progress.emit(msg('live.ceviri_yapiliyor'), lines, self.generation)
                try:
                    translated = self.translate('\n'.join(t for t, _ in lines))
                except Exception as exc:
                    translated = msg('live.translation_error_prefix') + str(exc)
            self.signals.done.emit(lines, translated, time.monotonic() - start, self.generation)
        except Exception as exc:
            self.signals.error.emit(str(exc), self.generation)

class ModelListSignals(QObject):
    done = Signal(object)
    error = Signal(str)

class ModelListJob(QRunnable):
    def __init__(self, host, endpoint=None):
        super().__init__()
        self.host, self.endpoint = host, endpoint
        self.signals = ModelListSignals()
    def run(self):
        try:
            models = list_models(self.host, endpoint=self.endpoint) if self.endpoint is not None else list_models(self.host)
        except Exception as exc:
            try: self.signals.error.emit(str(exc))
            except RuntimeError: pass
        else:
            try: self.signals.done.emit(models)
            except RuntimeError: pass

class ClipboardSignals(QObject):
    done = Signal(object, str, str)

class ClipboardJob(QRunnable):
    def __init__(self, request):
        super().__init__()
        self.request = request
        self.signals = ClipboardSignals()
    def run(self):
        text, source, target, host, model, generation, timeout, temperature, options = self.request
        try:
            result = translate_text(text, source, target, host, model, timeout, temperature, **options)
            self.signals.done.emit(self.request, result, '')
        except Exception as exc:
            self.signals.done.emit(self.request, '', str(exc))

class RegionBorder(QWidget):
    """Click-through screen outline; hidden while taking an OCR frame."""
    def __init__(self, parent, color='#ff0000', width=3):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.color, self.width = QColor(color), width
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(QPen(self.color if self.color.isValid() else QColor("#ff0000"), self.width))
        painter.drawRect(self.rect().adjusted(1, 1, -2, -2))

class Selector(QWidget):
    selected = Signal(QRect)
    dismissed = Signal()
    def __init__(self, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.origin = None
        self.selection = QRect()
        self.setCursor(Qt.CrossCursor)
    def mousePressEvent(self, event):
        self.origin = event.position().toPoint(); self.selection = QRect(self.origin, self.origin)
    def mouseMoveEvent(self, event):
        if self.origin is not None:
            self.selection = QRect(self.origin, event.position().toPoint()).normalized(); self.update()
    def mouseReleaseEvent(self, event):
        if self.origin is not None:
            rect = QRect(self.origin, event.position().toPoint()).normalized()
            rect.translate(self.geometry().topLeft())
            self.close()
            if rect.width() > 2 and rect.height() > 2: self.selected.emit(rect)
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape: self.close()
    def closeEvent(self, event):
        self.dismissed.emit(); super().closeEvent(event)
    def paintEvent(self, event):
        p = QPainter(self); p.setOpacity(.35); p.fillRect(self.rect(), Qt.GlobalColor.black)
        p.setOpacity(1.0); p.setPen(QPen(Qt.GlobalColor.red, 3)); p.drawRect(self.selection)

class ResponsiveBar(QWidget):
    """Reflow action controls when the available width changes."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []; self._columns = 0
        self.grid = QGridLayout(self); self.grid.setContentsMargins(0, 0, 0, 0); self.grid.setSpacing(6)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    def addWidget(self, widget):
        widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if isinstance(widget, QComboBox):
            widget.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            widget.setMinimumContentsLength(8)
        self._items.append(widget); self._columns = 0; self._reflow()
    def _reflow(self):
        columns = max(1, min(len(self._items), max(1, self.width() // 175)))
        if columns == self._columns: return
        self._columns = columns
        for i, widget in enumerate(self._items): self.grid.addWidget(widget, i // columns, i % columns)
        self.updateGeometry()
    def resizeEvent(self, event):
        super().resizeEvent(event); self._reflow()

class LiveOCR(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.main = parent; self.settings = parent.settings; self.overlay = TranslationOverlay()
        self.pool = QThreadPool(self); self.pool.setMaxThreadCount(1)
        self.timer = QTimer(self); self.timer.timeout.connect(self.capture)
        self.clip_queue = deque(); self.clip_job = None; self.clip_generation = 0; self._own_clipboard_write = False
        self.region_borders = []; self._borders_hidden_for_capture = False
        self.busy = False; self.paused = False; self.generation = 0; self.last_frame = {}; self.last_text = {}; self.history = []
        self.count = 0; self.total = 0.; self.started = 0.; self.job = None; self.region_cursor = 0
        try:
            import psutil
            self.process = psutil.Process(); self.process.cpu_percent(None)
        except ImportError: self.process = None
        layout = QVBoxLayout(self); layout.setContentsMargins(20, 16, 20, 16); layout.setSpacing(12)
        title = QLabel(msg('app.title')); title.setObjectName('pageTitle'); layout.addWidget(title)
        subtitle = QLabel(msg('live.ekrandan_metin_oku_sectigin_dilde_cevir')); subtitle.setObjectName('subtitle'); layout.addWidget(subtitle)
        controls = ResponsiveBar(); layout.addWidget(controls)
        self.start_button = QPushButton(msg('live.baslat')); self.start_button.clicked.connect(self.toggle); controls.addWidget(self.start_button)
        self.pause_button = QPushButton(msg('live.duraklat')); self.pause_button.clicked.connect(self.pause); controls.addWidget(self.pause_button)
        self.status = QLabel(msg('live.durdu')); self.status.setWordWrap(True); self.status.setObjectName('status'); layout.addWidget(self.status)
        self.progress = QProgressBar(); self.progress.setRange(0, 0); self.progress.setTextVisible(False); self.progress.setFixedHeight(5); self.progress.hide(); layout.addWidget(self.progress)
        self.indicator = QLabel(msg('live.canli_ocr_durdu')); self.main.statusBar().addPermanentWidget(self.indicator) if hasattr(self.main, 'statusBar') else None
        self.mode = QComboBox(); self.mode.addItems([msg('live.mode_monitor'), msg('live.mode_window'), msg('live.mode_regions')]); controls.addWidget(self.mode)
        self.capture_mode = self.mode
        self.monitors = QComboBox(); controls.addWidget(self.monitors); self.refresh_monitors()
        self.windows = QComboBox(); controls.addWidget(self.windows)
        refresh = QPushButton(msg('live.pencereleri_yenile')); refresh.clicked.connect(self.refresh_windows); controls.addWidget(refresh)
        self.select_button = QPushButton(msg('live.bolge_sec')); self.select_button.clicked.connect(self.select_region); controls.addWidget(self.select_button)
        self.show_borders = QCheckBox(msg('live.secili_bolgelerin_sinirlarini_goster')); layout.addWidget(self.show_borders)
        reset_regions = QPushButton(msg('unlocked.region_reset')); reset_regions.clicked.connect(self.clear_regions); region_buttons_placeholder = reset_regions
        self.regions = QListWidget(); self.regions.setMaximumHeight(110); layout.addWidget(self.regions)
        region_buttons = ResponsiveBar(); layout.addWidget(region_buttons); region_buttons.addWidget(region_buttons_placeholder)
        for title, fn in [(msg('live.koordinat_duzenle'), self.edit_region), (msg('live.yeniden_adlandir'), self.rename_region), (msg('live.bolgeyi_kaldir'), self.remove_region)]:
            b = QPushButton(title); b.clicked.connect(fn); region_buttons.addWidget(b)
        tabs = QTabWidget(); layout.addWidget(tabs)
        settings_page = QWidget(); form = QFormLayout(settings_page); form.setRowWrapPolicy(QFormLayout.WrapLongRows); form.setContentsMargins(16, 16, 16, 16); form.setSpacing(10)
        settings_scroll = QScrollArea(); settings_scroll.setWidgetResizable(True); settings_scroll.setWidget(settings_page); tabs.addTab(settings_scroll, msg('live.motor_ve_ceviri_ayarlari')); tabs.setMaximumHeight(250)
        self.pdf_page = QSpinBox(); self.pdf_page.setRange(1, 10000); self.pdf_page.setValue(1); form.addRow(msg('custom.pdf_page'), self.pdf_page)
        self.translation_temperature = QSpinBox(); self.translation_temperature.setRange(0, 100); self.translation_temperature.setValue(10); self.translation_temperature.setSuffix(' %'); form.addRow(msg('custom.temperature'), self.translation_temperature)
        self.worker_concurrency = QSpinBox(); self.worker_concurrency.setRange(1,2); self.worker_concurrency.setValue(1); form.addRow(msg('unlocked.workers'), self.worker_concurrency)
        self.auto_start = QCheckBox(msg('unlocked.auto_start')); form.addRow(self.auto_start)
        self.theme = QComboBox(); self.theme.addItem(msg('custom.dark'), 'dark'); self.theme.addItem(msg('custom.light'), 'light'); form.addRow(msg('custom.theme'), self.theme)
        self.border_color = QLineEdit('#ff0000'); self.border_color.setPlaceholderText('#RRGGBB'); form.addRow(msg('custom.border_color'), self.border_color)
        self.border_width = QSpinBox(); self.border_width.setRange(1, 12); self.border_width.setValue(3); form.addRow(msg('custom.border_width'), self.border_width)
        self.clipboard_queue_limit = QSpinBox(); self.clipboard_queue_limit.setRange(1, 200); self.clipboard_queue_limit.setValue(50); form.addRow(msg('custom.queue_limit'), self.clipboard_queue_limit)
        self.border_hide_delay = QSpinBox(); self.border_hide_delay.setRange(0, 2000); self.border_hide_delay.setValue(80); form.addRow(msg('custom.border_delay'), self.border_hide_delay)
        self.device = QComboBox(); self.device.addItems(['CPU', 'GPU (RTX 3060)']); form.addRow(msg('live.islemci'), self.device)
        self.ocr_timeout = QSpinBox(); self.ocr_timeout.setRange(5, 600); self.ocr_timeout.setValue(120); form.addRow(msg('settings.ocr_timeout'), self.ocr_timeout)
        self.translation_timeout = QSpinBox(); self.translation_timeout.setRange(5, 600); self.translation_timeout.setValue(30); form.addRow(msg('settings.translation_timeout'), self.translation_timeout)
        self.cpu_threads = QSpinBox(); self.cpu_threads.setRange(1, 16); self.cpu_threads.setValue(2); form.addRow(msg('settings.cpu_threads'), self.cpu_threads)
        self.engine = QComboBox(); self.engine.addItems(['PaddleOCR', 'Tesseract', 'Ollama (görsel OCR)']); form.addRow(msg('live.ocr_motoru'), self.engine)
        self.ocr_model = QComboBox(); self.ocr_model.setEditable(True); self.ocr_model.lineEdit().setPlaceholderText(msg('live.gorsel_destekli_ollama_modeli'))
        form.addRow(msg('live.ollama_ocr_modeli_goruntu_sunucuya_gonderilir'), self.ocr_model)
        hint = QLabel(msg('live.ocr_icin_glm_ocr_gibi_gorsel_metin_okuma_modeli_')); hint.setWordWrap(True); form.addRow('', hint)
        self.det_dir = QLineEdit(); self.rec_dir = QLineEdit()
        for label, field in [(msg('live.paddle_metin_algilama_modeli'), self.det_dir), (msg('live.paddle_metin_tanima_modeli'), self.rec_dir)]:
            field.setPlaceholderText(msg('live.varsayilan_model_veya_model_klasoru_secin'))
            row = QHBoxLayout(); row.addWidget(field)
            button = QPushButton(msg('live.klasor_sec')); button.clicked.connect(lambda checked=False, f=field: self.choose_model_dir(f)); row.addWidget(button)
            form.addRow(label, row)
        self.scale = QSpinBox(); self.scale.setRange(25, 200); self.scale.setValue(100); self.scale.setSuffix(' %'); form.addRow(msg('live.goruntu_olcegi'), self.scale)
        self.contrast = QSpinBox(); self.contrast.setRange(0, 300); self.contrast.setValue(100); self.contrast.setSuffix(' %'); form.addRow(msg('live.kontrast'), self.contrast)
        self.gray = QCheckBox(msg('live.gri_tonlama')); form.addRow(self.gray)
        self.brightness = QSpinBox(); self.brightness.setRange(0,300); self.brightness.setValue(100); form.addRow(msg('live.parlaklik'), self.brightness)
        self.sharpen = QSpinBox(); self.sharpen.setRange(0,300); self.sharpen.setValue(100); form.addRow(msg('live.keskinlik'), self.sharpen)
        self.threshold = QSpinBox(); self.threshold.setRange(0,255); self.threshold.setSpecialValueText(msg('live.kapali')); form.addRow(msg('live.esikleme'), self.threshold)
        self.rotation = QSpinBox(); self.rotation.setRange(-180,180); form.addRow(msg('live.dondurme'), self.rotation)
        self.history_limit = QSpinBox(); self.history_limit.setRange(1, 10000); self.history_limit.setValue(500); form.addRow(msg('live.bellekte_gecmis_siniri'), self.history_limit)
        self.lang = QComboBox(); self.target = QComboBox()
        for code, label in LANGUAGE_LABELS.items():
            self.lang.addItem(label, code); self.target.addItem(label, code)
        form.addRow(msg('live.ocr_kaynak_dili'), self.lang); form.addRow(msg('live.hedef_dil'), self.target)
        self.language_info = QLabel(''); self.language_info.setWordWrap(True); form.addRow('', self.language_info)
        self.fps = QSpinBox(); self.fps.setRange(1, 30); self.fps.setValue(5); form.addRow(msg('live.azami_yakalama_fps'), self.fps)
        self.interval = QSpinBox(); self.interval.setRange(150, 60000); self.interval.setSuffix(' ms'); self.interval.setValue(1000); form.addRow(msg('live.yakalama_araligi'), self.interval)
        self.conf = QSpinBox(); self.conf.setRange(0, 100); self.conf.setValue(60); self.conf.setSuffix(' %'); form.addRow(msg('live.dusuk_guven_esigi'), self.conf)
        self.diff = QSpinBox(); self.diff.setRange(0, 100); self.diff.setValue(1); self.diff.setSuffix(' %'); form.addRow(msg('live.kare_degisim_hassasiyeti'), self.diff)
        self.auto = QCheckBox(msg('live.otomatik_ceviri_taninan_metni_asagidaki_adrese_g')); form.addRow(self.auto)
        self.host = QLineEdit('http://127.0.0.1:11434'); form.addRow(msg('live.ollama_evren_adresi'), self.host)
        self.model = QComboBox(); self.model.setEditable(True); self.model.lineEdit().setPlaceholderText(msg('live.model_secin_veya_adini_yazin'))
        model_row = QHBoxLayout(); model_row.addWidget(self.model)
        self.model_refresh = QPushButton(msg('live.modelleri_getir')); self.model_refresh.clicked.connect(self.refresh_models); model_row.addWidget(self.model_refresh)
        form.addRow(msg('live.ceviri_modeli'), model_row)
        self.model_status = QLabel(''); form.addRow('', self.model_status)
        self.overlay_check = QCheckBox(msg('live.ceviri_katmanini_goster')); self.overlay_check.toggled.connect(self.show_overlay); form.addRow(self.overlay_check)
        self.overlay_fg = QLineEdit('#ffffff'); self.overlay_bg = QLineEdit('#202020')
        self.overlay_opacity = QSpinBox(); self.overlay_opacity.setRange(10, 100); self.overlay_opacity.setValue(85)
        self.overlay_size = QSpinBox(); self.overlay_size.setRange(8, 72); self.overlay_size.setValue(18)
        form.addRow(msg('live.katman_yazi_rengi'), self.overlay_fg); form.addRow(msg('live.katman_arka_plani'), self.overlay_bg); form.addRow(msg('live.katman_opaklik'), self.overlay_opacity); form.addRow(msg('live.katman_yazi_boyutu'), self.overlay_size)
        for c in (self.overlay_fg, self.overlay_bg): c.editingFinished.connect(self.update_overlay)
        self.overlay_opacity.valueChanged.connect(self.update_overlay); self.overlay_size.valueChanged.connect(self.update_overlay)
        self.copy_auto = QCheckBox(msg('live.metin_degisince_panoya_kopyala')); form.addRow(self.copy_auto)
        self.exclude = QLineEdit(); self.exclude.setPlaceholderText(msg('live.x_y_genislik_yukseklik_ekran_koordinatlari')); form.addRow(msg('live.haric_tutulan_alanlar'), self.exclude)
        advanced_page = QWidget(); advanced_form = QFormLayout(advanced_page); advanced_form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        advanced_form.setContentsMargins(16, 16, 16, 16); advanced_form.setSpacing(10)
        advanced_scroll = QScrollArea(); advanced_scroll.setWidgetResizable(True); advanced_scroll.setWidget(advanced_page)
        tabs.addTab(advanced_scroll, msg('settings.advanced'))
        advanced_widgets = (self.worker_concurrency, self.translation_temperature, self.clipboard_queue_limit, self.border_hide_delay, self.cpu_threads, self.ocr_timeout, self.translation_timeout, self.scale, self.contrast, self.gray, self.brightness, self.sharpen, self.threshold, self.rotation, self.fps, self.interval, self.conf, self.diff, self.exclude)
        positions = sorted((form.getWidgetPosition(w)[0] for w in advanced_widgets if form.getWidgetPosition(w)[0] >= 0), reverse=True)
        for row in positions:
            taken = form.takeRow(row)
            label = taken.labelItem.widget() if taken.labelItem else None
            field = taken.fieldItem.widget() if taken.fieldItem else None
            if field:
                if label: advanced_form.insertRow(0, label, field)
                else: advanced_form.insertRow(0, field)
        self.protocol_keys = ('generate_endpoint','tags_endpoint','translation_prompt','ocr_prompt','scheduler_url','gpu_resource','gpu_priority','gpu_hold','gpu_heartbeat')
        for key in self.protocol_keys:
            spec = BY_KEY[key]
            if spec.kind is int:
                control = QSpinBox(); control.setRange(spec.minimum, spec.maximum); control.setValue(spec.default)
            elif key in ('translation_prompt','ocr_prompt'):
                control = QTextEdit(); control.setPlainText(spec.default); control.setMaximumHeight(85)
            else:
                control = QLineEdit(spec.default)
            setattr(self, key, control); advanced_form.addRow(spec.label, control)
        self.metrics = QLabel(msg('live.paddleocr_cpu_0_fps_0_ms_0_aktif_bolge')); layout.addWidget(self.metrics)
        results_label = QLabel(msg('live.sonuclar')); results_label.setObjectName('sectionTitle'); layout.addWidget(results_label)
        split = QSplitter(); layout.addWidget(split, 1)
        self.source = QTextEdit(); self.source.setPlaceholderText(msg('live.algilanan_metin_duzenlenebilir')); split.addWidget(self.source)
        self.translated = QTextEdit(); self.translated.setPlaceholderText(msg('live.ceviri_duzenlenebilir')); split.addWidget(self.translated)
        self.clipboard_enabled = QCheckBox(msg('live.kopyalanan_metni_otomatik_cevir'))
        self.clipboard_enabled.setToolTip(msg('live.kopyaladiginiz_metin_secili_ollama_evren_adresin'))
        layout.addWidget(self.clipboard_enabled)
        self.clipboard_status = QLabel(msg('live.pano_cevirisi_kapali')); self.clipboard_status.setWordWrap(True); layout.addWidget(self.clipboard_status)
        clipboard_split = QSplitter(); layout.addWidget(clipboard_split)
        self.clipboard_source = QTextEdit(); self.clipboard_source.setReadOnly(True); self.clipboard_source.setPlaceholderText(msg('live.kopyalanan_metin')); self.clipboard_source.setMaximumHeight(100); clipboard_split.addWidget(self.clipboard_source)
        self.clipboard_result = QTextEdit(); self.clipboard_result.setReadOnly(True); self.clipboard_result.setPlaceholderText(msg('live.pano_cevirisi')); self.clipboard_result.setMaximumHeight(100); clipboard_split.addWidget(self.clipboard_result)
        self.log = QTextEdit(); self.log.setReadOnly(True); self.log.setPlaceholderText(msg('live.ocr_gecmisi')); self.log.setMaximumHeight(110); layout.addWidget(self.log)
        bottom = ResponsiveBar(); layout.addWidget(bottom)
        for title, fn in [(msg('live.metni_kopyala'), self.copy), (msg('live.sonuclari_kaydet_txt_json'), self.export), (msg('live.resim_pdf_oku'), self.open_document), (msg('live.profil_kaydet'), self.save_profile), (msg('live.profil_yukle'), self.load_profile), (msg('live.kisayollar'), self.configure_shortcuts)]:
            b = QPushButton(title); b.clicked.connect(fn); bottom.addWidget(b)
        guide_button = QPushButton(msg('settings.guide')); guide_button.clicked.connect(self.show_settings_guide); bottom.addWidget(guide_button)
        self.shortcuts = []
        self.shortcut_actions = [(msg('live.baslat_durdur'), self.toggle), (msg('live.duraklat_devam'), self.pause), (msg('live.bolge_sec'), self.select_region), (msg('live.kopyala'), self.copy), (msg('live.ceviri_ac_kapat'), lambda: self.auto.toggle()), (msg('live.katman_goster_gizle'), lambda: self.overlay_check.toggle())]
        defaults = ['Ctrl+Alt+O', 'Ctrl+Alt+P', 'Ctrl+Alt+R', 'Ctrl+Alt+C', 'Ctrl+Alt+T', 'Ctrl+Alt+L']
        try: self.shortcut_keys = json.loads(self.settings.value('shortcuts', json.dumps(defaults)))
        except (ValueError, TypeError): self.shortcut_keys = defaults
        if not isinstance(self.shortcut_keys, list) or len(self.shortcut_keys) != len(self.shortcut_actions): self.shortcut_keys = defaults
        self.apply_shortcuts()
        for spec in BY_KEY.values():
            control = getattr(self, spec.key, None)
            if isinstance(control, QSpinBox) and spec.kind is int:
                if spec.minimum is not None and spec.maximum is not None: control.setRange(spec.minimum, spec.maximum)
                control.setValue(spec.default)
        self.load_settings()
        for control in (self.device, self.engine, self.lang, self.target, self.cpu_threads, self.det_dir, self.rec_dir, self.scale, self.contrast, self.gray, self.brightness, self.sharpen, self.threshold, self.rotation, self.conf, self.exclude):
            signal = getattr(control, 'currentIndexChanged', None) or getattr(control, 'valueChanged', None) or getattr(control, 'toggled', None) or control.textChanged
            signal.connect(lambda *_: self.last_frame.clear())
        for control in (self.auto, self.host, self.model.lineEdit(), self.ocr_model.lineEdit()):
            signal = getattr(control, 'toggled', None) or control.textChanged
            signal.connect(lambda *_: self.last_frame.clear())
        self.engine.currentTextChanged.connect(self.update_language_options)
        self.rec_dir.textChanged.connect(self.update_language_options)
        self.ocr_model.currentTextChanged.connect(self.update_language_options)
        self.model.currentTextChanged.connect(self.update_language_options)
        self.update_language_options()
        self.worker_concurrency.valueChanged.connect(self.pool.setMaxThreadCount)
        self.pool.setMaxThreadCount(self.worker_concurrency.value())
        self.engine.currentTextChanged.connect(self.update_dependencies)
        self.device.currentTextChanged.connect(self.update_dependencies)
        self.show_borders.toggled.connect(self.update_dependencies)
        self.update_dependencies()
        self.theme.currentIndexChanged.connect(self.apply_theme)
        self.border_color.editingFinished.connect(self.update_region_borders)
        self.border_width.valueChanged.connect(self.update_region_borders)
        self.apply_theme()
        self.clipboard_enabled.toggled.connect(self.clipboard_toggled)
        QApplication.clipboard().dataChanged.connect(self.clipboard_changed)
        self.show_borders.toggled.connect(self.update_region_borders)
        self.regions.itemChanged.connect(self.region_changed)
        self.regions.model().rowsRemoved.connect(self.region_changed)
        self.regions.model().rowsInserted.connect(self.region_changed)
        self.update_region_borders()
        self._save_timer = QTimer(self); self._save_timer.setSingleShot(True); self._save_timer.setInterval(500); self._save_timer.timeout.connect(self.save_settings)
        for spec in BY_KEY.values():
            control = getattr(self, spec.key, None)
            if not spec.persisted or control is None: continue
            if isinstance(control, QComboBox):
                control.currentIndexChanged.connect(self.schedule_save)
                if control.isEditable(): control.editTextChanged.connect(self.schedule_save)
            elif isinstance(control, QSpinBox): control.valueChanged.connect(self.schedule_save)
            elif isinstance(control, QCheckBox): control.toggled.connect(self.schedule_save)
            elif isinstance(control, QLineEdit): control.textChanged.connect(self.schedule_save)
            elif isinstance(control, QTextEdit): control.textChanged.connect(self.schedule_save)
        self.regions.itemChanged.connect(self.schedule_save)
        self.regions.model().rowsInserted.connect(self.schedule_save); self.regions.model().rowsRemoved.connect(self.schedule_save)
        self.refresh_windows()
        QTimer.singleShot(0, self.refresh_models)
        if self.auto_start.isChecked(): QTimer.singleShot(0, self.toggle)
    def schedule_save(self, *_):
        self._save_timer.start()
    def update_dependencies(self, *_):
        paddle = self.engine.currentText() == 'PaddleOCR'
        ollama = self.engine.currentText() == 'Ollama (görsel OCR)'
        self.cpu_threads.setEnabled(paddle and self.device.currentText() == 'CPU')
        self.det_dir.setEnabled(paddle); self.rec_dir.setEnabled(paddle)
        self.ocr_model.setEnabled(ollama); self.ocr_timeout.setEnabled(ollama)
        self.border_color.setEnabled(self.show_borders.isChecked()); self.border_width.setEnabled(self.show_borders.isChecked())
    def apply_theme(self, *_):
        if hasattr(self.main, 'apply_theme'): self.main.apply_theme(self.theme.currentData())
    def clipboard_toggled(self, enabled):
        self.clip_generation += 1
        self.clip_queue.clear()
        if enabled:
            self.clipboard_status.setText(msg('live.pano_izleniyor_kopyalanan_metin_secili_sunucuya_'))
        else:
            self.clipboard_status.setText(msg('live.pano_cevirisi_kapali'))
    def clipboard_changed(self):
        if not self.clipboard_enabled.isChecked() or self._own_clipboard_write:
            return
        mime = QApplication.clipboard().mimeData()
        if mime and mime.hasFormat('application/x-ocr-studio-source'): return
        text = QApplication.clipboard().text().strip()
        if not text: return
        if len(self.clip_queue) >= self.clipboard_queue_limit.value():
            self.clipboard_status.setText(msg('live.pano_kuyrugu_dolu_son_metin_cevrilemedi'))
            return
        request = (text, self.lang.currentData(), self.target.currentData(), self.host.text().strip(), self.model.currentText().strip(), self.clip_generation, self.translation_timeout.value(), self.translation_temperature.value()/100, {'endpoint': self.generate_endpoint.text().strip(), 'prompt_template': self.translation_prompt.toPlainText()})
        self.clip_queue.append(request)
        self.start_clipboard_job()
    def start_clipboard_job(self):
        if self.clip_job is not None or not self.clip_queue or not self.clipboard_enabled.isChecked(): return
        request = self.clip_queue.popleft()
        self.clipboard_source.setPlainText(request[0]); self.clipboard_result.clear()
        self.clipboard_status.setText(msg('live.pano_metni_cevriliyor'))
        self.clip_job = ClipboardJob(request)
        self.clip_job.signals.done.connect(self.clipboard_done)
        self.pool.start(self.clip_job)
    def clipboard_done(self, request, result, error):
        self.clip_job = None
        if request[5] == self.clip_generation and self.clipboard_enabled.isChecked():
            self.clipboard_source.setPlainText(request[0])
            self.clipboard_result.setPlainText(result)
            self.clipboard_status.setText(msg('live.pano_cevirisi_tamamlandi') if not error else msg('live.pano_ceviri_hatasi') + error)
        self.start_clipboard_job()
    def region_changed(self, *_):
        self.last_frame.clear(); self.last_text.clear()
        self.update_region_borders()
    def update_region_borders(self, *_):
        for border in self.region_borders: border.close(); border.deleteLater()
        self.region_borders = []
        if not self.show_borders.isChecked() or self._borders_hidden_for_capture: return
        for i in range(self.regions.count()):
            item = self.regions.item(i)
            rect = item.data(Qt.UserRole)
            if item.checkState() != Qt.Checked or not isinstance(rect, (list, tuple)) or len(rect) != 4: continue
            border = RegionBorder(self.main, self.border_color.text().strip(), self.border_width.value()); border.setGeometry(QRect(*rect)); border.show()
            self.region_borders.append(border)
    def resume_region_borders(self):
        self._borders_hidden_for_capture = False
        if not getattr(self.main, 'closing', False): self.update_region_borders()
    def _deferred_capture(self):
        if self.timer.isActive() and not getattr(self.main, 'closing', False): self.capture()
        else: self.resume_region_borders()
    def update_language_options(self, *_):
        current = self.lang.currentData()
        allowed = set(LANGUAGE_LABELS)
        note = msg('live.yerlesik_paddle_modeli_secilen_dile_gore_belirle')
        if self.engine.currentText() == 'Tesseract':
            try:
                import pytesseract
                installed = set(pytesseract.get_languages(config=''))
                allowed = {code for code, tess in TESSERACT_LANGS.items() if tess in installed}
                note = msg('live.yalniz_kurulu_tesseract_dilleri_gosteriliyor')
            except Exception:
                note = msg('live.tesseract_dilleri_okunamadi_kurulumu_kontrol_edi')
                allowed = set()
        elif self.engine.currentText() == 'Ollama (görsel OCR)':
            note = msg('live.ollama_modelinin_dil_listesi_dogrulanamiyor_dest')
        elif self.rec_dir.text().strip():
            note = msg('live.ozel_modelin_dil_listesi_dogrulanamiyor_destek_m')
        self.lang.blockSignals(True); self.lang.clear()
        for code, label in LANGUAGE_LABELS.items():
            if code in allowed: self.lang.addItem(label, code)
        index = self.lang.findData(current)
        if index >= 0: self.lang.setCurrentIndex(index)
        self.lang.blockSignals(False)
        self.language_info.setText(note + msg('live.ceviri_modeli_dillerini_bildirmeyebilir'))
        self.last_frame.clear()
    def choose_model_dir(self, field):
        path = QFileDialog.getExistingDirectory(self, msg('live.paddle_model_klasoru_sec'), field.text())
        if path: field.setText(path)
    def refresh_models(self):
        self.model_refresh.setEnabled(False)
        self.model_status.setText(msg('live.ceviri_modelleri_aliniyor'))
        self.model_job = ModelListJob(self.host.text().strip(), self.tags_endpoint.text().strip())
        self.model_job.signals.done.connect(self.models_loaded)
        self.model_job.signals.error.connect(self.models_failed)
        QThreadPool.globalInstance().start(self.model_job)
    def models_loaded(self, models):
        for combo in (self.model, self.ocr_model):
            selected = combo.currentText()
            combo.clear(); combo.addItems(models); combo.setEditText(selected)
        self.model_refresh.setEnabled(True); self.model_status.setText(msg('live.value0_ceviri_modeli_bulundu', value0=len(models)))
    def models_failed(self, error):
        self.model_refresh.setEnabled(True); self.model_status.setText(msg('live.model_listesi_alinamadi') + error)
    def translation_fn(self):
        if not self.auto.isChecked(): return None
        src, tgt, host, model = self.lang.currentData(), self.target.currentData(), self.host.text().strip(), self.model.currentText().strip()
        timeout = self.translation_timeout.value(); temperature = self.translation_temperature.value()/100
        options = {'endpoint': self.generate_endpoint.text().strip(), 'prompt_template': self.translation_prompt.toPlainText()}
        return lambda text: translate_text(text, src, tgt, host, model, timeout, temperature, **options)
    def apply_shortcuts(self):
        for old in self.shortcuts: old.setEnabled(False); old.deleteLater()
        self.shortcuts = []
        for key, (_, fn) in zip(self.shortcut_keys, self.shortcut_actions):
            shortcut = QShortcut(QKeySequence(key), self); shortcut.activated.connect(fn); self.shortcuts.append(shortcut)
    def configure_shortcuts(self):
        keys = []
        for (label, _), current in zip(self.shortcut_actions, self.shortcut_keys):
            text, ok = QInputDialog.getText(self, msg('live.kisayollar'), label, text=current)
            if not ok: return
            key = QKeySequence(text).toString(QKeySequence.PortableText)
            if not key or key in keys: QMessageBox.warning(self, msg('live.kisayol'), msg('live.gecersiz_veya_birden_fazla_islemde_kullanilan_ki')); return
            keys.append(key)
        self.shortcut_keys = keys; self.settings.setValue('shortcuts', json.dumps(keys)); self.apply_shortcuts()
    def update_overlay(self, *_):
        try: self.overlay.appearance(self.overlay_fg.text(), self.overlay_bg.text(), self.overlay_opacity.value(), self.overlay_size.value())
        except ValueError as exc: self.status.setText(str(exc))
    def show_overlay(self, enabled):
        if enabled: self.update_overlay(); self.overlay.show()
        else: self.overlay.hide()
    def save_profile(self):
        path, _ = QFileDialog.getSaveFileName(self, msg('live.profili_kaydet'), '', msg('live.json_json'))
        if path:
            try:
                self.save_settings(); Path(path).write_text(self.settings.value('live_ocr/config', '{}'), encoding='utf-8')
            except OSError as exc: QMessageBox.warning(self, msg('live.profil_kaydedilemedi'), str(exc))
    def load_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, msg('live.profil_yukle'), '', msg('live.json_json'))
        if path:
            try:
                data = Path(path).read_text(encoding='utf-8'); parsed, errors = parse_profile(data)
                if errors: raise ValueError('\n'.join(errors.values()))
                self.settings.setValue('live_ocr/config', json.dumps(parsed, ensure_ascii=False)); self.regions.clear(); self.load_settings(); self.last_frame.clear()
            except (OSError, ValueError) as exc: QMessageBox.warning(self, msg('live.profil_yuklenemedi'), str(exc))
    def open_document(self):
        if self.busy: self.status.setText(msg('live.ocr_islemi_devam_ediyor')); return
        path, _ = QFileDialog.getOpenFileName(self, msg('live.resim_pdf_sec'), '', msg('live.resim_ve_pdf_png_jpg_jpeg_bmp_tif_tiff_pdf'))
        if not path: return
        try:
            from PIL import Image
            if path.lower().endswith('.pdf'):
                try:
                    import pymupdf as fitz
                except ImportError:  # Older supported PyMuPDF releases
                    import fitz
                with fitz.open(path) as doc:
                    if len(doc) == 0: raise ValueError(msg('live.pdf_bos'))
                    if self.pdf_page.value() > len(doc): raise ValueError(msg('custom.pdf_page_error', count=len(doc)))
                    page = doc[self.pdf_page.value()-1].get_pixmap(alpha=False); image = Image.frombytes('RGB', (page.width, page.height), page.samples)
            else:
                with Image.open(path) as img: image = img.convert('RGB')
            self.current_region = Path(path).name; self.current_region_key = 'file:' + path; self.generation += 1
            self.started=time.monotonic(); self.count=0; self.total=0.
            self.job = Job(np.array(image), self.lang.currentData(), self.translation_fn(), self.generation, self.engine.currentText(), self.scale.value(), self.gray.isChecked(), self.contrast.value(), self.brightness.value(), self.sharpen.value(), self.threshold.value(), self.rotation.value(), self.device.currentText(), self.det_dir.text().strip(), self.rec_dir.text().strip(), self.host.text().strip(), self.ocr_model.currentText().strip(), self.cpu_threads.value(), self.ocr_timeout.value(), self.ocr_protocol_options(), self.gpu_runtime_options())
            self.job.signals.done.connect(self.finished); self.job.signals.error.connect(self.failed); self.job.signals.progress.connect(self.job_progress); self.busy=True; self.progress.show(); self.status.setText(msg('live.belge_taraniyor')); self.pool.start(self.job)
        except Exception as exc: QMessageBox.warning(self, msg('live.dosya_okunamadi'), str(exc))
    def refresh_monitors(self):
        self.monitors.clear()
        for i, screen in enumerate(QApplication.screens()):
            g = screen.geometry(); self.monitors.addItem(f'{i+1}: {screen.name()} ({g.width()}×{g.height()})', i)
    def refresh_windows(self):
        self.windows.clear()
        try:
            out = subprocess.check_output(['wmctrl', '-lG'], text=True, timeout=2)
            for line in out.splitlines():
                parts = line.split(None, 7)
                if len(parts) == 8: self.windows.addItem(parts[7], parts[0])
        except (OSError, subprocess.SubprocessError): pass
    def select_region(self):
        screens = QApplication.screens(); index = self.monitors.currentData()
        if not screens or index is None: return
        self.selector = Selector(screens[index]); self.selector.selected.connect(self.add_region)
        self.selector.dismissed.connect(self.restore_after_selection)
        for border in self.region_borders: border.hide()
        self.selector.show(); self.selector.raise_(); self.selector.activateWindow()
        self.main.hide(); self.overlay.hide()
        self.status.setText(msg('live.fareyle_bir_alan_secin_iptal_esc'))
    def restore_after_selection(self):
        if getattr(self.main, 'closing', False): return
        self.main.showNormal(); self.main.raise_(); self.main.activateWindow()
        if self.overlay_check.isChecked(): self.overlay.show()
        self.update_region_borders()
        self.status.setText(msg('live.bolge_secimi_tamamlandi_veya_iptal_edildi'))
    def add_region(self, rect):
        name, ok = QInputDialog.getText(self, msg('live.bolge'), msg('live.bolge_adi'), text=msg('live.bolge_value0', value0=self.regions.count() + 1))
        if ok and name.strip():
            from PySide6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(name.strip()); item.setFlags(item.flags() | Qt.ItemIsUserCheckable); item.setCheckState(Qt.Checked)
            item.setData(Qt.UserRole, [rect.x(), rect.y(), rect.width(), rect.height()]); self.regions.addItem(item); self.mode.setCurrentIndex(2); self.last_frame.clear(); self.status.setText(msg('live.value0_secildi_baslat_ile_tarayin', value0=name.strip())); self.save_settings()
    def edit_region(self):
        item = self.regions.currentItem()
        if not item: return
        value, ok = QInputDialog.getText(self, msg('live.koordinatlar'), msg('live.x_y_genislik_yukseklik'), text=','.join(map(str, item.data(Qt.UserRole))))
        if ok:
            try:
                rect = parse_rect(value); item.setData(Qt.UserRole, rect); self.save_settings()
            except ValueError as e: QMessageBox.warning(self, msg('live.gecersiz_bolge'), str(e))
    def rename_region(self):
        item = self.regions.currentItem()
        if item:
            name, ok = QInputDialog.getText(self, msg('live.bolge'), msg('live.ad'), text=item.text())
            if ok and name.strip(): item.setText(name.strip()); self.save_settings()
    def clear_regions(self):
        self.regions.clear(); self.last_frame.clear(); self.last_text.clear(); self.save_settings()
    def remove_region(self):
        row = self.regions.currentRow()
        if row >= 0: self.regions.takeItem(row); self.save_settings()
    def window_rect(self):
        wid = self.windows.currentData()
        if not wid: raise RuntimeError(msg('live.bir_pencere_secin'))
        out = subprocess.check_output(['wmctrl', '-lG'], text=True, timeout=2)
        for line in out.splitlines():
            p = line.split(None, 7)
            if len(p) == 8 and p[0] == wid: return QRect(*(int(v) for v in p[2:6]))
        raise RuntimeError(msg('live.secilen_pencere_kapandi_yakalama_durduruldu'))
    def toggle(self):
        if self.timer.isActive(): self.stop(); return
        if self.paused: self.stop(); return
        if not QApplication.screens(): self.status.setText(msg('live.ekran_bulunamadi')); return
        self.generation += 1; self.last_frame.clear(); self.last_text.clear(); self.count=0; self.total=0.; self.started=time.monotonic()
        self.timer.start(max(self.interval.value(), (1000 + self.fps.value() - 1) // self.fps.value())); self.start_button.setText(msg('live.durdur')); self.status.setText(msg('live.calisiyor_ekran_okunuyor')); self.indicator.setText(msg('live.canli_ocr_calisiyor')); self.save_settings()
    def stop(self):
        self.timer.stop(); self.paused = False; self.progress.hide(); self.generation += 1; self.start_button.setText(msg('live.baslat')); self.status.setText(msg('live.durdu')); self.indicator.setText(msg('live.canli_ocr_durdu')); self.save_settings()
        if not self.busy: _ENGINE.clear()
    def pause(self):
        if self.timer.isActive(): self.timer.stop(); self.paused = True; self.status.setText(msg('live.duraklatildi')); self.indicator.setText(msg('live.canli_ocr_duraklatildi')); self.generation += 1
        elif self.paused: self.paused = False; self.last_frame.clear(); self.timer.start(max(self.interval.value(), (1000 + self.fps.value() - 1) // self.fps.value())); self.status.setText(msg('live.calisiyor_ekran_okunuyor')); self.indicator.setText(msg('live.canli_ocr_calisiyor'))
    def capture(self):
        if self.busy or (hasattr(self, 'selector') and self.selector.isVisible()):
            if self._borders_hidden_for_capture: self.resume_region_borders()
            return
        if self.show_borders.isChecked() and self.region_borders and not self._borders_hidden_for_capture:
            self._borders_hidden_for_capture = True
            for border in self.region_borders: border.hide()
            QTimer.singleShot(self.border_hide_delay.value(), self._deferred_capture)
            return
        try:
            screens = QApplication.screens(); idx = self.monitors.currentData()
            if idx is None or idx >= len(screens): raise RuntimeError(msg('live.monitor_artik_mevcut_degil'))
            screen = screens[idx]; sg = screen.geometry()
            if self.mode.currentIndex() == 0: rects = [('monitor', msg('live.mode_monitor_name'), sg)]
            elif self.mode.currentIndex() == 1: rects = [('window', msg('live.mode_window_name'), self.window_rect())]
            else:
                rects = [(f'region:{i}', self.regions.item(i).text(), QRect(*self.regions.item(i).data(Qt.UserRole))) for i in range(self.regions.count()) if self.regions.item(i).checkState() == Qt.Checked]
                if not rects: raise RuntimeError(msg('live.en_az_bir_bolgeyi_etkinlestirin'))
            exclusions = [QRect(*parse_rect(x)) for x in self.exclude.text().split(';') if x.strip()]
            if self.overlay.isVisible(): exclusions.append(self.overlay.frameGeometry())
            # Process one changed region per tick; the next tick starts after this one.
            rects = rects[self.region_cursor:] + rects[:self.region_cursor]
            blocked_by_overlay = False
            for offset, (key, name, rect) in enumerate(rects):
                rect = rect.intersected(sg)
                if rect.isEmpty(): continue
                if self.overlay.isVisible():
                    covered = rect.intersected(self.overlay.frameGeometry())
                    if covered.width() * covered.height() >= rect.width() * rect.height() * .5:
                        blocked_by_overlay = True
                        continue
                pix = screen.grabWindow(0, rect.x()-sg.x(), rect.y()-sg.y(), rect.width(), rect.height())
                if pix.isNull(): raise RuntimeError(msg('live.ekran_goruntusu_alinamadi_oturum_izinlerini_kont'))
                image = pix.toImage().convertToFormat(QImage.Format_RGB888)
                painter = QPainter(image)
                painter.scale(image.width() / rect.width(), image.height() / rect.height())
                for ex in exclusions:
                    overlap = ex.intersected(rect)
                    if not overlap.isEmpty():
                        overlap.translate(-rect.x(), -rect.y()); painter.fillRect(overlap, Qt.GlobalColor.black)
                painter.end()
                raw = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width()*3].reshape(image.height(), image.width(), 3).copy()
                sample = raw[::max(1, raw.shape[0]//100), ::max(1, raw.shape[1]//100)]
                previous = self.last_frame.get(key)
                if previous is not None and previous.shape == sample.shape and np.mean(np.abs(previous.astype(np.int16)-sample.astype(np.int16))) <= self.diff.value()*2.55: continue
                self.last_frame[key] = sample.copy(); self.current_region = name; self.current_region_key = key
                self.region_cursor = (self.region_cursor + offset + 1) % len(rects)
                translate = self.translation_fn()
                self.job = Job(raw, self.lang.currentData(), translate, self.generation, self.engine.currentText(), self.scale.value(), self.gray.isChecked(), self.contrast.value(), self.brightness.value(), self.sharpen.value(), self.threshold.value(), self.rotation.value(), self.device.currentText(), self.det_dir.text().strip(), self.rec_dir.text().strip(), self.host.text().strip(), self.ocr_model.currentText().strip(), self.cpu_threads.value(), self.ocr_timeout.value(), self.ocr_protocol_options(), self.gpu_runtime_options()); self.job.signals.done.connect(self.finished); self.job.signals.error.connect(self.failed); self.job.signals.progress.connect(self.job_progress)
                self.progress.show(); self.busy = True; self.status.setText(msg('live.isleniyor_ocr_ve_seciliyse_ceviri_bekleniyor')); self.pool.start(self.job); return
            if blocked_by_overlay:
                self.status.setText(msg('live.ceviri_katmani_bolgeyi_kapatiyor_katmani_tasiyin'))
        except Exception as exc:
            self.stop(); self.status.setText(msg('live.hata') + str(exc))
        finally:
            if self._borders_hidden_for_capture: self.resume_region_borders()
    def job_progress(self, message, lines, generation):
        if generation != self.generation: return
        self.status.setText(message); self.progress.show()
        if lines is not None:
            self.source.setPlainText('\n'.join(text for text, _ in lines))
            self.translated.setPlaceholderText(msg('live.ceviri_hazirlaniyor'))
    def finished(self, lines, translation, elapsed, generation):
        self.progress.hide(); self.busy = False; self.job = None
        if generation != self.generation:
            if not self.timer.isActive(): _ENGINE.clear()
            return
        self.status.setText((msg('live.ceviri_hatasi_baglanti_ve_model_ayarlarini_kontr') if translation.startswith(msg('live.translation_error_prefix').rstrip()) else msg('live.tarama_tamamlandi')) if lines else msg('live.metin_bulunamadi_bolgeyi_ve_modeli_kontrol_edin'))
        self.count += 1; self.total += elapsed
        text = '\n'.join(t + (msg('live.low_confidence') if score*100 < self.conf.value() else '') for t, score in lines)
        if text and (self.last_text.get(getattr(self, "current_region_key", self.current_region)) != text or self.translated.toPlainText() != translation):
            self.last_text[getattr(self, "current_region_key", self.current_region)] = text; self.source.setPlainText(text); self.translated.setPlainText(translation); self.overlay.setPlainText(translation)
            entry = {'timestamp': datetime.now().isoformat(timespec='seconds'), 'region': self.current_region, 'text': text, 'translation': translation}
            self.history.append(entry); self.history = self.history[-self.history_limit.value():]; self.log.document().setMaximumBlockCount(self.history_limit.value()); self.log.append(f"[{entry['timestamp']}] {self.current_region}: {text}")
            if self.copy_auto.isChecked(): self.copy(suppress_translation=True)
        active = sum(self.regions.item(i).checkState() == Qt.Checked for i in range(self.regions.count()))
        usage = msg('live.cpu_value0_0f_ram_value1_mib', value0=self.process.cpu_percent(None), value1=self.process.memory_info().rss // (1024 * 1024)) if self.process else msg('live.cpu_ram_olcumu_kullanilamiyor')
        self.metrics.setText(msg('live.value0_value1_value2_value3_2f_fps_value4_0f_ms_', value0=self.engine.currentText(), value1=usage, value2=self.device.currentText(), value3=self.count / max(0.001, time.monotonic() - self.started), value4=1000 * self.total / self.count, value5=active))
    def failed(self, error, generation):
        self.progress.hide(); self.busy = False; self.job = None
        if generation == self.generation: self.stop(); self.status.setText(msg('live.ocr_hatasi') + error)
        elif not self.timer.isActive(): _ENGINE.clear()
    def copy(self, suppress_translation=False):
        self._own_clipboard_write = suppress_translation
        try:
            mime = QMimeData(); mime.setText(self.source.toPlainText())
            if suppress_translation: mime.setData('application/x-ocr-studio-source', b'1')
            QApplication.clipboard().setMimeData(mime)
        finally: self._own_clipboard_write = False
    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, msg('live.gecmisi_kaydet'), '', msg('live.json_json_metin_txt'))
        if path:
            try:
                data = json.dumps(self.history, ensure_ascii=False, indent=2) if path.lower().endswith('.json') else '\n\n'.join(f"[{e['timestamp']}] {e['region']}\n{e['text']}\n{e['translation']}" for e in self.history)
                Path(path).write_text(data, encoding='utf-8')
            except OSError as e: QMessageBox.warning(self, msg('live.kaydedilemedi'), str(e))
    def advanced_options(self):
        return {key: (getattr(self, key).value() if isinstance(getattr(self, key), QSpinBox) else getattr(self, key).toPlainText() if isinstance(getattr(self, key), QTextEdit) else getattr(self, key).text()) for key in self.protocol_keys}
    def ocr_protocol_options(self):
        return {'endpoint': self.generate_endpoint.text().strip(), 'prompt': self.ocr_prompt.toPlainText()}
    def gpu_runtime_options(self):
        return {'scheduler_url': self.scheduler_url.text().strip(), 'resource': self.gpu_resource.text().strip(), 'priority': self.gpu_priority.text().strip(), 'hold_timeout': self.gpu_hold.value(), 'heartbeat_interval': self.gpu_heartbeat.value()}
    def current_settings(self):
        return {**self.advanced_options(), 'capture_mode': self.mode.currentIndex(), 'worker_concurrency': self.worker_concurrency.value(), 'auto_start': self.auto_start.isChecked(), 'pdf_page': self.pdf_page.value(), 'translation_temperature': self.translation_temperature.value(), 'theme': self.theme.currentData(), 'border_color': self.border_color.text().strip(), 'border_width': self.border_width.value(), 'clipboard_queue_limit': self.clipboard_queue_limit.value(), 'border_hide_delay': self.border_hide_delay.value(), 'translation_timeout': self.translation_timeout.value(), 'ocr_timeout': self.ocr_timeout.value(), 'cpu_threads': self.cpu_threads.value(), 'device': self.device.currentText(), 'show_borders': self.show_borders.isChecked(), 'brightness': self.brightness.value(), 'sharpen': self.sharpen.value(), 'threshold': self.threshold.value(), 'rotation': self.rotation.value(), 'history_limit': self.history_limit.value(), 'fps': self.fps.value(), 'host': self.host.text(), 'model': self.model.currentText(), 'ocr_model': self.ocr_model.currentText(), 'det_dir': self.det_dir.text(), 'rec_dir': self.rec_dir.text(), 'overlay_fg': self.overlay_fg.text(), 'overlay_bg': self.overlay_bg.text(), 'overlay_opacity': self.overlay_opacity.value(), 'overlay_size': self.overlay_size.value(), 'engine': self.engine.currentText(), 'scale': self.scale.value(), 'contrast': self.contrast.value(), 'gray': self.gray.isChecked(), 'interval': self.interval.value(), 'conf': self.conf.value(), 'diff': self.diff.value(), 'lang': self.lang.currentData(), 'target': self.target.currentData(), 'exclude': self.exclude.text(), 'regions': [{'name': self.regions.item(i).text(), 'rect': self.regions.item(i).data(Qt.UserRole), 'enabled': self.regions.item(i).checkState() == Qt.Checked} for i in range(self.regions.count())]}
    def save_settings(self):
        raw = self.settings.value('live_ocr/config', '{}')
        try:
            previous = json.loads(raw)
            if not isinstance(previous, dict): raise ValueError('invalid settings')
        except (ValueError, TypeError):
            self.status.setText(msg('custom.invalid_saved_settings'))
            return
        merged, errors = merged_settings(previous, self.current_settings())
        if errors:
            self.status.setText(msg('settings.invalid') + ' ' + '; '.join(errors.values()))
            return
        self.settings.setValue('live_ocr/config', json.dumps(merged, ensure_ascii=False))
    def show_settings_guide(self):
        values = self.current_settings()
        for name in ('auto', 'overlay_check', 'copy_auto', 'clipboard_enabled'):
            values[name] = getattr(self, name).isChecked()
        guide = SettingsGuide(values, self)
        guide.reset_requested.connect(lambda kind, key: self.reset_from_guide(guide, kind, key))
        guide.exec()
    def reset_from_guide(self, guide, kind, key):
        self.save_settings()
        data, errors = parse_profile(self.settings.value('live_ocr/config', '{}'))
        if errors:
            self.status.setText(msg('settings.invalid'))
            return
        updated = reset_settings(data, key=key if kind == 'key' else None, category=key if kind == 'category' else None)
        self.settings.setValue('live_ocr/config', json.dumps(updated, ensure_ascii=False))
        self.regions.clear(); self.load_settings(); self.last_frame.clear()
        values = self.current_settings()
        for name in ('auto', 'overlay_check', 'copy_auto', 'clipboard_enabled'):
            values[name] = getattr(self, name).isChecked()
        guide.set_values(values)
        self.status.setText(msg('settings.reset_done'))
    def load_settings(self):
        try:
            data = {**defaults(), **json.loads(self.settings.value('live_ocr/config', '{}'))}
            for key in self.protocol_keys:
                control = getattr(self, key); value = data[key]
                if isinstance(control, QSpinBox): control.setValue(value)
                elif isinstance(control, QTextEdit): control.setPlainText(value)
                else: control.setText(value)
            self.mode.setCurrentIndex(data['capture_mode']); self.worker_concurrency.setValue(data['worker_concurrency']); self.pool.setMaxThreadCount(self.worker_concurrency.value()); self.auto_start.setChecked(data['auto_start']); self.pdf_page.setValue(data['pdf_page']); self.translation_temperature.setValue(data['translation_temperature'])
            self.theme.setCurrentIndex(max(0, self.theme.findData(data['theme']))); self.border_color.setText(data['border_color']); self.border_width.setValue(data['border_width']); self.clipboard_queue_limit.setValue(data['clipboard_queue_limit']); self.border_hide_delay.setValue(data['border_hide_delay'])
            self.apply_theme()
            self.translation_timeout.setValue(int(data['translation_timeout'])); self.ocr_timeout.setValue(int(data['ocr_timeout'])); self.cpu_threads.setValue(int(data['cpu_threads'])); self.device.setCurrentText(data.get('device', 'CPU')); self.show_borders.setChecked(bool(data.get('show_borders', False)))
            self.brightness.setValue(int(data.get('brightness', 100))); self.sharpen.setValue(int(data.get('sharpen', 100))); self.threshold.setValue(int(data.get('threshold', 0))); self.rotation.setValue(int(data.get('rotation', 0))); self.history_limit.setValue(int(data.get('history_limit', 500)))
            self.fps.setValue(int(data.get('fps', 5))); self.host.setText(data.get('host', 'http://127.0.0.1:11434')); self.model.setEditText(data.get('model', '')); self.ocr_model.setEditText(data.get('ocr_model', '')); self.det_dir.setText(data.get('det_dir', '')); self.rec_dir.setText(data.get('rec_dir', '')); self.overlay_fg.setText(data.get('overlay_fg', '#ffffff')); self.overlay_bg.setText(data.get('overlay_bg', '#202020')); self.overlay_opacity.setValue(int(data.get('overlay_opacity', 85))); self.overlay_size.setValue(int(data.get('overlay_size', 18)))
            self.engine.setCurrentText(data.get('engine', 'PaddleOCR')); self.scale.setValue(int(data.get('scale', 100))); self.contrast.setValue(int(data.get('contrast', 100))); self.gray.setChecked(bool(data.get('gray', False)))
            self.interval.setValue(int(data.get('interval', 1000))); self.conf.setValue(int(data.get('conf', 60))); self.diff.setValue(int(data.get('diff', 1))); self.exclude.setText(data.get('exclude', ''))
            for box, key in [(self.lang, 'lang'), (self.target, 'target')]:
                i = box.findData(data.get(key));
                if i >= 0: box.setCurrentIndex(i)
            from PySide6.QtWidgets import QListWidgetItem
            for region in data.get('regions', []):
                rect = parse_rect(','.join(map(str, region['rect']))); item = QListWidgetItem(region['name']); item.setFlags(item.flags() | Qt.ItemIsUserCheckable); item.setCheckState(Qt.Checked if region['enabled'] else Qt.Unchecked); item.setData(Qt.UserRole, rect); self.regions.addItem(item)
        except (ValueError, TypeError, KeyError, AttributeError): pass

def parse_rect(value):
    try: parts = [int(v.strip()) for v in value.split(',')]
    except ValueError: raise ValueError(msg('live.dort_tam_sayi_girin_x_y_genislik_yukseklik'))
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0: raise ValueError(msg('live.genislik_ve_yukseklik_pozitif_olmali'))
    return parts
