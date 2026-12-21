"""
Module for correcting OCR errors and hallucinations.
"""
import requests
import json
from typing import Optional
from .protocol_config import resolve_endpoint, DEFAULT_GENERATE_ENDPOINT
from .languages import LANGUAGE_LABELS

CORRECTION_PROMPT = """
You are an expert at fixing OCR (Optical Character Recognition) errors for text in {language}.
Your task is to identify and correct mistakes like typos in paths, incorrect digits in numbers, or invented CLI commands while preserving the original meaning and structure.

Strict Rules:
1. Fix obvious character misreadings (e.g., 'I' instead of '1', 'O' instead of '0', '|' instead of 'l').
2. Correct broken filesystem paths based on clear contextual evidence.
3. NEVER invent or guess missing parts of codes, serial numbers, API keys, or precise coordinates.
4. DO NOT fabricate CLI flags, arguments, or command names if they appear corrupted beyond recognition.
5. If a segment is ambiguous or cannot be verified via internal consistency, leave it EXACTLY as found.
6. Maintain all whitespace and structural formatting.
7. Output ONLY the corrected text without explanations, preambles, or notes.

Text to correct:
{text}
"""

def correct_ocr_text(
    text: str,
    host: str,
    model: str,
    lang: str = 'en',
    read_timeout: int = 30,
    temperature: float = 0.1,
    *,
    endpoint: str = DEFAULT_GENERATE_ENDPOINT
) -> str:
    """Use an LLM to clean up OCR artifacts and hallucinations with language awareness."""
    if not text or not text.strip():
        return text

    if not host or not host.startswith(('http://', 'https://')) or not model or not model.strip():
        raise ValueError("Invalid host or model provided for correction")

    lang_label = LANGUAGE_LABELS.get(lang, 'English')

    payload = {
        'model': model,
        'stream': False,
        'prompt': CORRECTION_PROMPT.format(language=lang_label, text=text),
        'options': {'temperature': temperature}
    }
    
    try:
        url = resolve_endpoint(host, endpoint)
        response = requests.post(url, json=payload, timeout=(3, read_timeout))
        response.raise_for_status()
        
        # Explicitly handle JSON parsing to avoid broad ValueError catching
        data = response.json()
        result = data.get('response')
        
        if result is not None:
            cleaned_result = result.strip()
            return cleaned_result if cleaned_result else text
            
    except (requests.RequestException, json.JSONDecodeError, KeyError):
        # Fallback to original text for robustness in production pipelines
        pass
    
    return text
