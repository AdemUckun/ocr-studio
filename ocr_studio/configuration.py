"""Existing profile settings, their constraints, and guide metadata.

This module manages the definition, validation, and persistence of application
settings stored in a configuration file.
"""
from __future__ import annotations

import configparser
from copy import deepcopy
from dataclasses import dataclass
import json
from typing import Any

from .languages import LANGUAGE_LABELS
from .messages import message as msg
from .protocol_config import DEFAULT_GENERATE_ENDPOINT, DEFAULT_MODELS_ENDPOINT, DEFAULT_TRANSLATION_PROMPT, DEFAULT_OCR_PROMPT, resolve_endpoint, format_translation_prompt


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    description: str
    category: str
    default: Any
    kind: type
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] = ()
    level: str = 'normal'
    depends_on: str = ''
    applied: str = msg('settings.applied.next_operation')
    persisted: bool = True
    resettable: bool = True


def setting(key, label, description, category, default, kind, **kwargs):
    return Setting(key, label, description, category, default, kind, **kwargs)


SETTINGS = (
    setting('capture_mode',msg('unlocked.capture_mode'),msg('unlocked.capture_mode_desc'),'Yakalama',0,int,minimum=0,maximum=2),
    setting('generate_endpoint',msg('unlocked.generate_endpoint'),msg('unlocked.description'),'Protokol',DEFAULT_GENERATE_ENDPOINT,str,level='advanced'),
    setting('tags_endpoint',msg('unlocked.tags_endpoint'),msg('unlocked.description'),'Protokol',DEFAULT_MODELS_ENDPOINT,str,level='advanced'),
    setting('translation_prompt',msg('unlocked.translation_prompt'),msg('unlocked.description'),'Protokol',DEFAULT_TRANSLATION_PROMPT,str,level='advanced'),
    setting('ocr_prompt',msg('unlocked.ocr_prompt'),msg('unlocked.description'),'Protokol',DEFAULT_OCR_PROMPT,str,level='advanced'),
    setting('scheduler_url',msg('unlocked.scheduler_url'),msg('unlocked.description'),'GPU','http://127.0.0.1:8765',str,level='advanced'),
    setting('gpu_resource',msg('unlocked.gpu_resource'),msg('unlocked.description'),'GPU','rtx3060',str,level='advanced'),
    setting('gpu_priority',msg('unlocked.gpu_priority'),msg('unlocked.description'),'GPU','arka_plan',str,level='advanced'),
    setting('gpu_hold',msg('unlocked.gpu_hold'),msg('unlocked.description'),'GPU',120,int,minimum=2,maximum=86400,level='advanced'),
    setting('gpu_heartbeat',msg('unlocked.gpu_heartbeat'),msg('unlocked.description'),'GPU',5,int,minimum=1,maximum=3600,level='advanced'),
    setting('worker_concurrency',msg('unlocked.workers'),msg('unlocked.workers_desc'),'İşlem',1,int,minimum=1,maximum=2,level='advanced'),
    setting('auto_start',msg('unlocked.auto_start'),msg('unlocked.auto_start_desc'),'Yakalama',False,bool),
    setting('pdf_page',msg('custom.pdf_page'),msg('custom.pdf_page_desc'),'Belge',1,int,minimum=1,maximum=10000),
    setting('translation_temperature',msg('custom.temperature'),msg('custom.temperature_desc'),'Çeviri',10,int,minimum=0,maximum=100,level='advanced'),
    setting('theme',msg('custom.theme'),msg('custom.theme_desc'),'Görünüm','dark',str,choices=('dark','light')),
    setting('border_color',msg('custom.border_color'),msg('custom.border_color_desc'),'Yakalama','#ff0000',str),
    setting('border_width',msg('custom.border_width'),msg('custom.border_width_desc'),'Yakalama',3,int,minimum=1,maximum=12),
    setting('clipboard_queue_limit',msg('custom.queue_limit'),msg('custom.queue_limit_desc'),'Pano',50,int,minimum=1,maximum=200,level='advanced'),
    setting('border_hide_delay',msg('custom.border_delay'),msg('custom.border_delay_desc'),'Yakalama',80,int,minimum=0,maximum=2000,level='advanced'),
    setting('translation_timeout',msg('setting.translation_timeout.label'),msg('setting.translation_timeout.description'),'Çeviri',30,int,minimum=5,maximum=600,level='advanced'),
    setting('ocr_timeout',msg('setting.ocr_timeout.label'),msg('setting.ocr_timeout.description'),'OCR',120,int,minimum=5,maximum=600,level='advanced'),
    setting('cpu_threads',msg('setting.cpu_threads.label'),msg('setting.cpu_threads.description'),'OCR',2,int,minimum=1,maximum=16,level='advanced'),
    setting('engine',msg('setting.engine.label'),msg('setting.engine.description'),'OCR','PaddleOCR',str,choices=('PaddleOCR','Tesseract','Ollama (görsel OCR)')),
    setting('device',msg('setting.device.label'),msg('setting.device.description'),'OCR','CPU',str,choices=('CPU','GPU (RTX 3060)')),
    setting('ocr_model',msg('setting.ocr_model.label'),msg('setting.ocr_model.description'),'OCR','',str,depends_on='Ollama (görsel OCR)'),
    setting('det_dir',msg('setting.det_dir.label'),msg('setting.det_dir.description'),'OCR','',str,level='advanced',depends_on='PaddleOCR'),
    setting('rec_dir',msg('setting.rec_dir.label'),msg('setting.rec_dir.description'),'OCR','',str,level='advanced',depends_on='PaddleOCR'),
    setting('lang',msg('setting.lang.label'),msg('setting.lang.description'),'Diller','tr',str,choices=tuple(LANGUAGE_LABELS)),
    setting('target',msg('setting.target.label'),msg('setting.target.description'),'Diller','tr',str,choices=tuple(LANGUAGE_LABELS)),
    setting('host',msg('setting.host.label'),msg('setting.host.description'),'Çeviri','http://127.0.0.1:11434',str),
    setting('model',msg('setting.model.label'),msg('setting.model.description'),'Çeviri','',str),
    setting('scale',msg('setting.scale.label'),msg('setting.scale.description'),'Görüntü',100,int,minimum=25,maximum=200,level='advanced'),
    setting('contrast',msg('setting.contrast.label'),msg('setting.contrast.description'),'Görüntü',100,int,minimum=0,maximum=300,level='advanced'),
    setting('gray',msg('setting.gray.label'),msg('setting.gray.description'),'Görüntü',False,bool,level='advanced'),
    setting('brightness',msg('setting.brightness.label'),msg('setting.brightness.description'),'Görüntü',100,int,minimum=0,maximum=300,level='advanced'),
    setting('sharpen',msg('setting.sharpen.label'),msg('setting.sharpen.description'),'Görüntü',100,int,minimum=0,maximum=300,level='advanced'),
    setting('threshold',msg('setting.threshold.label'),msg('setting.threshold.description'),'Görüntü',0,int,minimum=0,maximum=255,level='advanced'),
    setting('rotation',msg('setting.rotation.label'),msg('setting.rotation.description'),'Görüntü',0,int,minimum=-180,maximum=180,level='advanced'),
    setting('history_limit',msg('setting.history_limit.label'),msg('setting.history_limit.description'),'Geçmiş',500,int,minimum=1,maximum=10000),
    setting('fps',msg('setting.fps.label'),msg('setting.fps.description'),'Yakalama',5,int,minimum=1,maximum=30,level='advanced',applied=msg('settings.applied.on_start')),
    setting('interval',msg('setting.interval.label'),msg('setting.interval.description'),'Yakalama',1000,int,minimum=150,maximum=60000,level='advanced',applied=msg('settings.applied.on_start')),
    setting('conf',msg('setting.conf.label'),msg('setting.conf.description'),'Yakalama',60,int,minimum=0,maximum=100,level='advanced'),
    setting('diff',msg('setting.diff.label'),msg('setting.diff.description'),'Yakalama',1,int,minimum=0,maximum=100,level='advanced'),
    setting('exclude',msg('setting.exclude.label'),msg('setting.exclude.description'),'Yakalama','',str,level='advanced'),
    setting('overlay_fg',msg('setting.overlay_fg.label'),msg('setting.overlay_fg.description'),'Katman','#ffffff',str),
    setting('overlay_bg',msg('setting.overlay_bg.label'),msg('setting.overlay_bg.description'),'Katman','#202020',str),
    setting('overlay_opacity',msg('setting.overlay_opacity.label'),msg('setting.overlay_opacity.description'),'Katman',85,int,minimum=10,maximum=100),
    setting('overlay_size',msg('setting.overlay_size.label'),msg('setting.overlay_size.description'),'Katman',18,int,minimum=8,maximum=72),
    setting('regions',msg('setting.regions.label'),msg('setting.regions.description'),'Yakalama',[],list,level='advanced',resettable=False),
    setting('show_borders',msg('setting.show_borders.label'),msg('setting.show_borders.description'),'Yakalama',False,bool),
    setting('clipboard_enabled',msg('setting.clipboard_enabled.label'),msg('setting.clipboard_enabled.description'),'Pano',False,bool,persisted=False),
    setting('auto',msg('setting.auto.label'),msg('setting.auto.description'),'Çeviri',False,bool,persisted=False),
    setting('overlay_check',msg('setting.overlay_check.label'),msg('setting.overlay_check.description'),'Katman',False,bool,persisted=False),
    setting('copy_auto',msg('setting.copy_auto.label'),msg('setting.copy_auto.description'),'Pano',False,bool,persisted=False),
    setting('debug_mode', 'Debug Mode', 'Enable detailed logging and debugging info', 'Advanced', False, bool, level='advanced'),
)
BY_KEY = {item.key: item for item in SETTINGS}


def defaults(*, persisted_only=True):
    """Return independent defaults; the returned region list is not shared."""
    return {s.key: deepcopy(s.default) for s in SETTINGS if s.persisted or not persisted_only}


def _validate_regions(value):
    if not isinstance(value, list):
        return False
    for region in value:
        if not isinstance(region, dict) or not isinstance(region.get('name'), str) or not isinstance(region.get('enabled'), bool):
            return False
        rect = region.get('rect')
        if not isinstance(rect, list) or len(rect) != 4 or any(type(n) is not int for n in rect) or rect[2] <= 0 or rect[3] <= 0:
            return False
    return True


def validate(data):
    """Validate without mutating input; return a copy and errors by field."""
    if not isinstance(data, dict):
        return {}, {'profile': msg('settings.profile_object')}
    result = deepcopy(data)
    errors = {}
    for key, value in data.items():
        spec = BY_KEY.get(key)
        if spec is None or not spec.persisted:
            continue
        if key == 'regions':
            valid = _validate_regions(value)
        else:
            valid = type(value) is spec.kind
            if spec.kind is int and isinstance(value, str):
                try:
                    value = int(value)
                    valid = True
                    result[key] = value
                except ValueError:
                    pass
            if valid and spec.kind is int:
                valid = (spec.minimum is None or value >= spec.minimum) and (spec.maximum is None or value <= spec.maximum)
            if valid and key == 'border_color':
                import re
                valid = bool(re.fullmatch(r'#[0-9a-fA-F]{6}', value))
            if valid and spec.choices:
                valid = value in spec.choices
        if not valid:
            errors[key] = msg('settings.invalid_value', label=spec.label)
    try:
        for key in ('generate_endpoint', 'tags_endpoint'):
            if key in result: resolve_endpoint('http://localhost', result[key])
        if 'translation_prompt' in result: format_translation_prompt(result['translation_prompt'], 'source', 'target', 'text')
        if 'ocr_prompt' in result and not result['ocr_prompt'].strip(): raise ValueError('prompt')
        if 'scheduler_url' in result and not result['scheduler_url'].startswith(('http://', 'https://')): raise ValueError('URL')
        for key in ('gpu_resource', 'gpu_priority'):
            if key in result and not result[key].strip(): raise ValueError(key)
        if result.get('gpu_heartbeat', 5) >= result.get('gpu_hold', 120): raise ValueError('heartbeat')
    except (ValueError, TypeError, AttributeError):
        errors['protocol'] = msg('settings.invalid_value', label='Protokol / GPU')
    return result, errors


def parse_profile(raw):
    """Parse and validate JSON without mutating existing application state."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        return {}, {'profile': msg('settings.invalid_json', error=exc)}
    return validate(data)


def merged_settings(previous, updates):
    """Merge an update into an existing object, preserving unknown fields."""
    if not isinstance(previous, dict) or not isinstance(updates, dict):
        raise ValueError(msg('settings.settings_object'))
    merged = deepcopy(previous)
    merged.update(deepcopy(updates))
    return validate(merged)


def reset_settings(data, *, key=None, category=None):
    """Return a copy with known persisted values reset; preserve unknown keys."""
    if not isinstance(data, dict):
        raise ValueError(msg('settings.settings_object'))
    if key is not None and key not in BY_KEY:
        raise KeyError(key)
    result = deepcopy(data)
    for spec in SETTINGS:
        if not spec.persisted or not spec.resettable or (key is not None and spec.key != key) or (category is not None and spec.category != category):
            continue
        result[spec.key] = deepcopy(spec.default)
    return result


def guide_rows(values):
    """Produce metadata for a settings guide, including current values."""
    values = values if isinstance(values, dict) else {}
    return [(s, deepcopy(values.get(s.key, s.default))) for s in SETTINGS]


def load_settings(filepath: str) -> dict:
    """Load settings from an INI file; fallback to defaults on failure."""
    cfg = configparser.ConfigParser()
    try:
        if cfg.read(filepath):
            raw_json = cfg.get('live_ocr', 'config', fallback='{}')
            data, errors = parse_profile(raw_json)
            if not errors:
                return data
    except Exception:
        pass
    return defaults()


def save_settings(filepath: str, data: dict):
    """Save validated settings to an INI file."""
    cfg = configparser.ConfigParser()
    cfg.read(filepath)
    if 'live_ocr' not in cfg.sections():
        cfg.add_section('live_ocr')
    
    # Only store persisted flags to keep INI clean
    to_save = {k: v for k, v in data.items() if BY_KEY.get(k) and BY_KEY[k].persisted}
    cfg.set('live_ocr', 'config', json.dumps(to_save))
    with open(filepath, 'w', encoding='utf-8') as f:
        cfg.write(f)
