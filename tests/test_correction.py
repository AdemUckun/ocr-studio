"""
Tests for OCR correction functionality.
"""
import pytest
from unittest.mock import patch, MagicMock
from ocr_studio.correction import correct_ocr_text

@patch('ocr_studio.correction.requests.post')
def test_correct_ocr_text_success(mock_post):
    # Mocking successful LLM response
    mock_response = MagicMock()
    mock_response.json.return_value = {'response': 'C:/Users/Admin/Documents'}
    mock_response.raise_for_status.return_value = None
    mock_post.return_value = mock_response

    input_text = "C:/Users/Adrnln/Docunents"
    result = correct_ocr_text(input_text, "http://localhost:11434", "llama3")
    
    assert result == "C:/Users/Admin/Documents"
    mock_post.assert_called_once()

def test_correct_ocr_text_empty():
    assert correct_ocr_text("  ", "http://locahost", "mod") == "  "

def test_correct_ocr_text_invalid_params():
    with pytest.raises(ValueError, match="Invalid host or model"):
        correct_ocr_text("some text", "invalid-host", "")
