"""Defaults and validation for Ollama-compatible request customization."""
from .messages import message
from dataclasses import dataclass
from string import Formatter
from urllib.parse import urlsplit

DEFAULT_GENERATE_ENDPOINT = '/api/generate'
DEFAULT_MODELS_ENDPOINT = '/api/tags'
DEFAULT_TRANSLATION_PROMPT = 'Translate from {source} to {target}. Return only the translation.\n\n{text}'
DEFAULT_OCR_PROMPT = 'Extract the text from this image. Return only the text.'


def resolve_endpoint(host: str, endpoint: str) -> str:
    """Resolve either a relative endpoint path or an explicit HTTP(S) URL."""
    if not isinstance(endpoint, str) or not endpoint.strip():
        raise ValueError(message('protocol.endpoint_empty'))
    endpoint = endpoint.strip()
    if endpoint.startswith(('http://', 'https://')):
        parsed = urlsplit(endpoint)
        if not parsed.netloc:
            raise ValueError(message('protocol.endpoint_invalid'))
        return endpoint
    if not endpoint.startswith('/') or endpoint.startswith('//'):
        raise ValueError(message('protocol.endpoint_path'))
    return host.rstrip('/') + endpoint


def format_translation_prompt(template: str, source: str, target: str, text: str) -> str:
    """Format only documented placeholders; reject attributes and format specs."""
    if not isinstance(template, str) or not template.strip():
        raise ValueError(message('protocol.translation_empty'))
    fields = set()
    try:
        for _, name, spec, conversion in Formatter().parse(template):
            if name is None:
                continue
            if name not in {'source', 'target', 'text'} or spec or conversion:
                raise ValueError(message('protocol.fields'))
            fields.add(name)
        if 'text' not in fields:
            raise ValueError(message('protocol.field_text'))
        return template.format(source=source, target=target, text=text)
    except (KeyError, IndexError, AttributeError) as exc:
        raise ValueError(message('protocol.invalid_prompt')) from exc


@dataclass(frozen=True)
class ProtocolConfig:
    generate_endpoint: str = DEFAULT_GENERATE_ENDPOINT
    models_endpoint: str = DEFAULT_MODELS_ENDPOINT
    translation_prompt: str = DEFAULT_TRANSLATION_PROMPT
    ocr_prompt: str = DEFAULT_OCR_PROMPT
