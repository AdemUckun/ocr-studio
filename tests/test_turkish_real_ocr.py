import shutil, pytest
from PIL import Image, ImageDraw, ImageFont
from ocr_studio.ocr_engine import OCREngine

def _cer(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        c = [i]
        for j, y in enumerate(b, 1): c.append(min(p[j] + 1, c[-1] + 1, p[j-1] + (x != y)))
        p = c
    return p[-1] / len(a)

@pytest.mark.skipif(not shutil.which('tesseract'), reason='tesseract yok')
def test_turkish_uppercase_real_render():
    t = "Türkçe karakterler: çğıöşü ÇĞİÖŞÜ"
    img = Image.new("RGB", (900, 80), "white")
    ImageDraw.Draw(img).text((10, 20), t, fill="black", font=ImageFont.truetype("DejaVuSans.ttf", 28))
    e = OCREngine.__new__(OCREngine)
    from ocr_studio.performance import PerformanceMonitor
    e.perf_monitor = PerformanceMonitor(); e.engine_type = 'tesseract'; e.paddle = None
    out = e.do_ocr(img)
    out = (out[0] if isinstance(out, tuple) else out).strip()
    assert _cer(t, out) <= 0.05, out
