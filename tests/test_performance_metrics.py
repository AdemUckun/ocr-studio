import pytest
import time
from ocr_studio.performance_metrics import OCRPerformanceMetrics

def test_cer():
    # One deletion
    assert OCRPerformanceMetrics.calculate_cer("apple", "aple") == 1/5
    # Total mismatch
    assert OCRPerformanceMetrics.calculate_cer("abc", "xyz") == 1.0
    # Exact match
    assert OCRPerformanceMetrics.calculate_cer("test", "test") == 0.0
    # Empty cases
    assert OCRPerformanceMetrics.calculate_cer("", "") == 0.0
    assert OCRPerformanceMetrics.calculate_cer("", "something") == 1.0

def test_wer():
    # One substitution
    assert OCRPerformanceMetrics.calculate_wer("the cat sat", "the dog sat") == 1/3
    # Deletion
    assert OCRPerformanceMetrics.calculate_wer("quick brown fox", "quick fox") == 1/3
    # Exact match
    assert OCRPerformanceMetrics.calculate_wer("hello world", "hello world") == 0.0

def test_latency():
    def mock_ocr():
        time.sleep(0.05)
        return "text"
    
    duration, result = OCRPerformanceMetrics.measure_latency(mock_ocr)
    assert duration >= 0.05
    assert result == "text"