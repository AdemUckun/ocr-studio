import os
from ocr_studio.performance import PerformanceMonitor, calculate_cer, calculate_wer
import time
import numpy as np
import logging
from PIL import Image
import pytesseract
from paddleocr import PaddleOCR
from PySide6.QtWidgets import QRubberBand
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication
from ocr_studio.correction import correct_ocr_text

logger = logging.getLogger(__name__)

class OCREngine:
    def __init__(self, engine_type="paddle"):
        self.perf_monitor = PerformanceMonitor()
        self.engine_type = engine_type
        try:
            self.paddle = PaddleOCR(use_angle_cls=True, lang='en')
        except Exception as e:
            logger.error(f"Failed to initialize PaddleOCR: {e}")
            self.paddle = None

    def do_ocr(self, image, apply_correction=False, correction_cfg=None):
        # Convert QImage/QPixmap to format suitable for OCR (numpy array/PIL)
        img_data = image
        
        start_t = time.time()
        if self.engine_type == "paddle" and self.paddle:
            result = self.paddle.ocr(img_data, cls=True)
            texts = []
            for line in result:
                if line:
                    for res in line:
                        texts.append(res[1][0])
            text = " ".join(texts)
        
        elif self.engine_type == "tesseract":
            # 'tur+eng' büyük Türkçe harfleri (ĞÇŞÖÜİ) ASCII'ye düşürür; tur tek başına doğru (CER 0.18 -> 0.00)
            text = pytesseract.image_to_string(img_data, lang=os.environ.get('OCR_TESSERACT_LANG', 'tur'))
        
        else:
            return "Unsupported Engine or Initialization Failed"

        latency = self.perf_monitor.measure_latency(start_t)

        if apply_correction and correction_cfg and isinstance(correction_cfg, dict):
            try:
                text = correct_ocr_text(
                    text, 
                    host=correction_cfg.get('host', ''), 
                    model=correction_cfg.get('model', ''),
                    **correction_cfg.get('options', {})
                )
            except Exception as e:
                logger.warning(f"Correction failed: {e}")

        self.perf_monitor.log_metrics(latency)
        return text

    def capture_manual_region(self, rect: QRect, apply_correction=False, correction_cfg=None):
        screenshot = QGuiApplication.primaryScreen().grabWindow(0, rect.x(), rect.y(), rect.width(), rect.height())
        return self.do_ocr(screenshot, apply_correction, correction_cfg)

    def capture_browser_tab(self, tab_id, region=None, apply_correction=False, correction_cfg=None):
        """
        Capture specifically from a browser tab using DOM helper or focused window.
        """
        if region and isinstance(region, QRect):
            screenshot = QGuiApplication.primaryScreen().grabWindow(0, region.x(), region.y(), region.width(), region.height())
        else:
            screenshot = QGuiApplication.primaryScreen().grabWindow(0)
            
        return self.do_ocr(screenshot, apply_correction, correction_cfg)

    def process_with_metrics(self, image, ground_truth=None, apply_correction=False, correction_cfg=None):
        start_t = time.time()
        result_text = self.do_ocr(image, apply_correction, correction_cfg)
        total_latency = self.perf_monitor.measure_latency(start_t)
        
        if ground_truth is not None:
            try:
                cer = calculate_cer(ground_truth, result_text)
                wer = calculate_wer(ground_truth, result_text)
                self.perf_monitor.log_metrics(total_latency, cer, wer)
            except Exception as e:
                logger.error(f"Metrics calculation failed: {e}")
                self.perf_monitor.log_metrics(total_latency)
        else:
            # Primary metric already logged in do_ocr, but total pipeline duration can be tracked here
            self.perf_monitor.log_metrics(total_latency)
        return result_text