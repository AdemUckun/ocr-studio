import time
from typing import Any, Tuple

class OCRPerformanceMetrics:
    """
    Utility class to measure OCR engine performance using CER, WER, and latency.
    """

    @staticmethod
    def _levenshtein(seq1: list, seq2: list) -> int:
        if len(seq1) < len(seq2):
            return OCRPerformanceMetrics._levenshtein(seq2, seq1)

        if not seq2:
            return len(seq1)

        prev_row = list(range(len(seq2) + 1))
        for i, item1 in enumerate(seq1):
            curr_row = [i + 1]
            for j, item2 in enumerate(seq2):
                cost = 0 if item1 == item2 else 1
                curr_row.append(min(
                    curr_row[j] + 1,
                    prev_row[j + 1] + 1,
                    prev_row[j] + cost
                ))
            prev_row = curr_row
        return prev_row[-1]

    @classmethod
    def calculate_cer(cls, reference: str, hypothesis: str) -> float:
        """Calculate Character Error Rate."""
        if not reference:
            return 0.0 if not hypothesis else 1.0
        dist = cls._levenshtein(list(reference), list(hypothesis))
        return dist / len(reference)

    @classmethod
    def calculate_wer(cls, reference: str, hypothesis: str) -> float:
        """Calculate Word Error Rate."""
        ref_words = reference.split()
        hyp_words = hypothesis.split()
        if not ref_words:
            return 0.0 if not hyp_words else 1.0
        dist = cls._levenshtein(ref_words, hyp_words)
        return dist / len(ref_words)

    @staticmethod
    def measure_latency(func, *args, **kwargs) -> Tuple[float, Any]:
        """Measure execution time of the provided function."""
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        return end - start, result