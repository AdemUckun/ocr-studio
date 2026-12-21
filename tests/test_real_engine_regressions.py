"""Regressions found by real-window evaluation (scripts/real_screen_eval.py)."""
import locale
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parent.parent


def test_tesseract_words_are_grouped_into_visual_lines():
    from ocr_studio import live_ocr
    data = {'block_num': [1, 1, 1], 'par_num': [1, 1, 1], 'line_num': [1, 1, 2], 'text': ['Merhaba', 'dünya', 'Yeni'], 'conf': [90, 70, 80]}
    job = live_ocr.Job(np.zeros((20, 20, 3), dtype=np.uint8), 'tr', None, 1, 'Tesseract')
    out = []
    job.signals.done.connect(lambda lines, *_: out.extend(lines))
    with mock.patch('pytesseract.image_to_data', return_value=data):
        job.run()
    assert out == [('Merhaba dünya', 0.7), ('Yeni', 0.8)]


def test_paddle_imports_under_turkish_numeric_locale():
    pytest.importorskip('paddle', reason='paddlepaddle venv icinde kurulu degil (requirements.txt)')
    try:
        locale.setlocale(locale.LC_NUMERIC, 'tr_TR.UTF-8')
    except locale.Error:
        pytest.skip('tr_TR locale not installed')
    finally:
        locale.setlocale(locale.LC_NUMERIC, 'C')
    code = ("import locale, numpy as np; locale.setlocale(locale.LC_NUMERIC, 'tr_TR.UTF-8');"
            "from ocr_studio.live_ocr import recognize; print(recognize(np.full((60,200,3),255,dtype=np.uint8),'tr'))")
    done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=180,
                          env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
    assert done.returncode == 0, done.stderr[-600:]
