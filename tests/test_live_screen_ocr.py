import pytest
from src.live_screen_ocr import LiveScreenOCR

class MockOCREngine:
    def __init__(self, sequence=None):
        self.sequence = sequence or []
        self.index = 0

    def recognize(self, image, region):
        if self.index < len(self.sequence):
            val = self.sequence[self.index]
            self.index += 1
            return val
        return ""

def test_change_detection():
    # Test sequences: Same, Change, Change back
    texts = ["Hello", "Hello", "World", "World", "Hello"]
    engine = MockOCREngine(texts)
    monitor = LiveScreenOCR()
    
    results = list(monitor.monitor(engine, interval=0.01, iterations=5))
    # First "Hello" sets baseline (no change).
    # Second "Hello" stays same.
    # Third "World" changes.
    # Fourth "World" stays same.
    # Fifth "Hello" changes.
    assert results == ["World", "Hello"]

def test_initial_state():
    engine = MockOCREngine(["Initial"])
    monitor = LiveScreenOCR()
    # First run should update previous_text but return False for change
    text = monitor.capture_and_ocr(engine)
    assert monitor.has_changed(text) is False
    assert monitor.previous_text == "Initial"