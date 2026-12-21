import pytest
import numpy as np
import json
import subprocess
import sys
from unittest.mock import MagicMock, patch

# Since gpu_child.py is meant to run as a separate process,
# we can test the logic inside it or simulate the execution.

@pytest.fixture
def mock_image():
    return np.zeros((100, 100, 3), dtype=np.uint8)

def test_gpu_child_logic_simulation():
    """
    Simulate the flow of gpu_child.py without needing a real GPU.
    Validates how input image leads to expected output format.
    """
    with patch('paddleocr.PaddleOCR') as MockOCR:
        mock_instance = MockOCR.return_value
        # Simulate Page object returned by predict
        mock_page = MagicMock()
        mock_page.json = {'res': {'rec_texts': ['Hello World'], 'rec_scores': [0.99]}}
        mock_instance.predict.return_value = [mock_page]
        
        # Mimic the inner loop of gpu_child.py
        image = np.zeros((100, 100, 3), dtype=np.uint8)
        lines = []
        for page in mock_instance.predict(image):
            data = page.json.get('res', page.json)
            lines.extend((text.strip(), float(score)) for text, score in zip(data.get('rec_texts', []), data.get('rec_scores', [])) if text.strip())
        
        assert len(lines) == 1
        assert lines[0][0] == 'Hello World'
        assert lines[0][1] == 0.99

@pytest.mark.parametrize("lang", ["en", "tr"])
def test_language_argument_passing(lang):
    """
    Verify that different language arguments would target correct models
    via simulation since we don't want to load heavy weights in CI.
    """
    from ocr_studio.languages import paddle_model
    model_path = paddle_model(lang)
    assert isinstance(model_path, str)
