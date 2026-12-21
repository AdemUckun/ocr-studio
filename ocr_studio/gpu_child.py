import json
import io
import os
import sys
import time
from pathlib import Path
import numpy as np
os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(Path(__file__).resolve().parent.parent / 'models'))
from paddleocr import PaddleOCR
from .languages import paddle_model
lang = sys.argv[1]
image = np.load(io.BytesIO(sys.stdin.buffer.read()), allow_pickle=False)
ocr = PaddleOCR(device='gpu:0', text_detection_model_name='PP-OCRv5_mobile_det',
    text_recognition_model_name=paddle_model(lang),
    text_detection_model_dir=sys.argv[2] or None, text_recognition_model_dir=sys.argv[3] or None,
    use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False, text_rec_score_thresh=0.0,
    enable_mkldnn=False, use_tensorrt=False) # TensorRT could be added here if environment allows
lines = []
start_time = time.perf_counter()
for page in ocr.predict(image):
    data = page.json.get('res', page.json)
    lines.extend((text.strip(), float(score)) for text, score in zip(data.get('rec_texts', []), data.get('rec_scores', [])) if text.strip())
duration = time.perf_counter() - start_time
print('OCR_STUDIO_RESULT=' + json.dumps(lines, ensure_ascii=False), flush=True)
print('OCR_STUDIO_LATENCY=' + str(duration), flush=True)