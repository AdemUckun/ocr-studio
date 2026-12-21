import time
from typing import Tuple, List, Dict, Any
import numpy as np

def _levenshtein_distance(seq1: List[Any], seq2: List[Any]) -> int:
    """Helper to compute Levenshtein distance efficiently using linear space."""
    if len(seq1) < len(seq2):
        return _levenshtein_distance(seq2, seq1)

    if not seq2:
        return len(seq1)

    previous_row = list(range(len(seq2) + 1))
    for i, c1 in enumerate(seq1):
        current_row = [i + 1]
        for j, c2 in enumerate(seq2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]

def calculate_cer(reference: str, hypothesis: str) -> float:
    """Calculate Character Error Rate."""
    if not reference:
        return 1.0 if hypothesis else 0.0
    
    dist = _levenshtein_distance(list(reference), list(hypothesis))
    return float(dist / len(reference))

def calculate_wer(reference: str, hypothesis: str) -> float:
    """Calculate Word Error Rate."""
    ref_words = reference.split()
    hyp_words = hypothesis.split()
    if not ref_words:
        return 1.0 if hyp_words else 0.0

    dist = _levenshtein_distance(ref_words, hyp_words)
    return float(dist / len(ref_words))

class PerformanceMonitor:
    def __init__(self):
        self.results = []

    def measure_latency(self, start_time: float) -> float:
        return time.time() - start_time

    def log_metrics(self, latency: float, cer: float = None, wer: float = None):
        self.results.append({
            'latency': latency,
            'cer': cer,
            'wer': wer
        })

class BenchmarkSuite:
    """Orchestrates performance comparison between different OCR engines."""
    def __init__(self):
        self.reports = {}

    def run_benchmark(self, engine_name: str, samples: List[Tuple[Any, str]], ocr_func) -> Dict[str, float]:
        latencies, cers, wers = [], [], []
        
        for img, gt in samples:
            start = time.time()
            result = ocr_func(img)
            latencies.append(time.time() - start)
            cers.append(calculate_cer(gt, result))
            wers.append(calculate_wer(gt, result))
        
        stats = {
            'avg_latency': np.mean(latencies),
            'avg_cer': np.mean(cers),
            'avg_wer': np.mean(wers),
            'max_latency': np.max(latencies)
        }
        self.reports[engine_name] = stats
        return stats

    def get_comparison_report(self) -> str:
        lines = ["--- OCR Performance Comparison ---"]
        for eng, stats in self.reports.items():
            lines.append(f"Engine: {eng}")
            lines.append(f"  Avg Latency: {stats['avg_latency']:.4f}s")
            lines.append(f"  Avg CER:     {stats['avg_cer']:.4f}")
            lines.append(f"  Avg WER:     {stats['avg_wer']:.4f}")
            lines.append("")
        return "\n".join(lines)