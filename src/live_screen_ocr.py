import time
from typing import Optional, Tuple
import numpy as np
# Assuming internal project imports based on common patterns, 
# but since they aren't provided, we implement basic mockable interfaces

class LiveScreenOCR:
    """Handles continuous screen monitoring and change detection using OCR."""
    def __init__(self, region: Tuple[int, int, int, int] = (0, 0, 1920, 1080), threshold: float = 0.1):
        self.region = region
        self.threshold = threshold
        self.previous_text = ""

    def capture_and_ocr(self, ocr_engine) -> str:
        """Captures defined region and returns OCR text."""
        screenshot = self._take_screenshot()
        return ocr_engine.recognize(screenshot, self.region)

    def _take_screenshot(self):
        """Mock screenshot method for demonstration purposes."""
        return np.zeros((1080, 1920, 3), dtype=np.uint8)

    def has_changed(self, current_text: str) -> bool:
        """Compares current OCR output with previous state."""
        if not self.previous_text:
            self.previous_text = current_text
            return False
        
        # Simple equality check; can be extended to fuzzy matching
        changed = current_text != self.previous_text
        if changed:
            self.previous_text = current_text
        return changed

    def monitor(self, ocr_engine, interval: float = 1.0, iterations: int = 5):
        """Generator yielding detected changes over specified intervals."""
        for _ in range(iterations):
            text = self.capture_and_ocr(ocr_engine)
            if self.has_changed(text):
                yield text
            time.sleep(interval)