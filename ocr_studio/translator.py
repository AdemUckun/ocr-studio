"""Opt-in text-only translation through an Ollama-compatible endpoint."""
import requests
from .messages import message
from .protocol_config import (DEFAULT_GENERATE_ENDPOINT, DEFAULT_MODELS_ENDPOINT,
    DEFAULT_OCR_PROMPT, DEFAULT_TRANSLATION_PROMPT, resolve_endpoint, format_translation_prompt)

LANGUAGES = {'tr': 'Turkish', 'en': 'English', 'de': 'German', 'fr': 'French', 'es': 'Spanish', 'it': 'Italian', 'pt': 'Portuguese', 'ru': 'Russian', 'zh': 'Simplified Chinese', 'ja': 'Japanese', 'ko': 'Korean'}

def translate(text, source, target, host, model, read_timeout=30, temperature=0.1, *,
              endpoint=DEFAULT_GENERATE_ENDPOINT, prompt_template=DEFAULT_TRANSLATION_PROMPT):
    if not host.startswith(('http://', 'https://')) or not model.strip():
        raise ValueError(message('translation.invalid_host_model'))
    
    if source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError(message('translation.unsupported_language'))

    response = requests.post(resolve_endpoint(host, endpoint), json={
        'model': model, 'stream': False,
        'prompt': format_translation_prompt(prompt_template, LANGUAGES[source], LANGUAGES[target], text),
        'options': {'temperature': temperature}}, timeout=(3, read_timeout))
    response.raise_for_status()
    result = response.json().get('response', '').strip()
    if not result: raise ValueError(message('translation.empty_response'))
    return result


def list_models(host, *, endpoint=DEFAULT_MODELS_ENDPOINT):
    if not host.startswith(('http://', 'https://')):
        raise ValueError(message('server.invalid_host'))
    response = requests.get(resolve_endpoint(host, endpoint), timeout=(3, 10))
    response.raise_for_status()
    models = response.json().get('models', [])
    return sorted({item['name'] for item in models if isinstance(item, dict) and isinstance(item.get('name'), str) and item['name']})


def recognize_image(image, host, model, read_timeout=120, *,
                    endpoint=DEFAULT_GENERATE_ENDPOINT, prompt=DEFAULT_OCR_PROMPT):
    """Send an image to the explicitly selected Ollama vision model."""
    import base64
    import io
    if not host.startswith(('http://', 'https://')) or not model.strip():
        raise ValueError(message('ocr.invalid_host_model'))
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(message('protocol.ocr_empty'))
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    response = requests.post(resolve_endpoint(host, endpoint), json={
        'model': model, 'stream': False, 'prompt': prompt,
        'images': [base64.b64encode(buffer.getvalue()).decode('ascii')],
        'options': {'temperature': 0}}, timeout=(3, read_timeout))
    response.raise_for_status()
    text = response.json().get('response', '').strip()
    return [(text, 1.0)] if text else []
