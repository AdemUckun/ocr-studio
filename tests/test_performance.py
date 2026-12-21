import pytest
import time
import psutil
import os
from ocr_studio.performance import PerformanceMonitor, calculate_cer, calculate_wer

# Thresholds based on typical hardware expectations
MAX_LATENCY_SECONDS = 2.0
MAX_MEMORY_INCREASE_MB = 500

def get_memory_usage():
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)

@pytest.mark.performance
def test_calculate_cer():
    # Perfect match
    assert calculate_cer("hello", "hello") == 0.0
    # Complete mismatch
    assert calculate_cer("abc", "xyz") == 1.0
    # Partial match
    assert calculate_cer("kitten", "sitting") > 0.0
    # Empty cases
    assert calculate_cer("", "") == 0.0
    assert calculate_cer("", "something") == 1.0
    assert calculate_cer("something", "") == 1.0

@pytest.mark.performance
def test_calculate_wer():
    # Perfect match
    assert calculate_wer("the quick brown fox", "the quick brown fox") == 0.0
    # Complete mismatch
    assert calculate_wer("the quick brown fox", "lazy dog jumps high") == 1.0
    # One word wrong
    # "the quick red fox" vs "the quick brown fox" -> 1/4 = 0.25
    assert calculate_wer("the quick brown fox", "the quick red fox") == 0.25
    # Empty cases
    assert calculate_wer("", "") == 0.0
    assert calculate_wer("", "some words") == 1.0
    assert calculate_wer("some words", "") == 1.0

@pytest.mark.performance
def test_core_operation_performance():
    monitor = PerformanceMonitor()
    mem_start = get_memory_usage()
    start_time = time.time()
    
    # Simulate a more realistic workload than just sleeping
    # Performing multiple distance calculations to stress CPU/Memory
    for _ in range(10):
        calculate_cer("The quick brown fox jumps over the lazy dog", 
                      "The qick brown fx jumps ovre the lzy dg")
    
    latency = monitor.measure_latency(start_time)
    mem_end = get_memory_usage()
    mem_diff = mem_end - mem_start

    assert latency < MAX_LATENCY_SECONDS, f"Operation took too long: {latency:.2f}s"
    assert mem_diff < MAX_MEMORY_INCREASE_MB, f"Memory leak detected: {mem_diff:.2f} MB increase"

@pytest.mark.performance
def test_metric_logging():
    monitor = PerformanceMonitor()
    monitor.log_metrics(latency=0.5, cer=0.1, wer=0.2)
    monitor.log_metrics(latency=0.6, cer=0.15, wer=0.25)
    
    assert len(monitor.results) == 2
    assert monitor.results[0]['latency'] == 0.5
    assert monitor.results[1]['cer'] == 0.15