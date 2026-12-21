import pytest
from PIL import Image
from ocr_studio import translator
from ocr_studio.protocol_config import format_translation_prompt, resolve_endpoint

class Response:
    def raise_for_status(self): pass
    def json(self): return {'response': 'translated', 'models': [{'name':'x'}]}

def test_custom_endpoints_and_prompts_reach_transport(monkeypatch):
    calls=[]
    def post(url, json, timeout):
        calls.append((url,json)); return Response()
    def get(url, timeout):
        calls.append((url,None)); return Response()
    monkeypatch.setattr(translator.requests,'post',post)
    monkeypatch.setattr(translator.requests,'get',get)
    translator.translate('Hello','en','tr','http://local','model',endpoint='/v1/run',prompt_template='{source}>{target}: {text}')
    translator.recognize_image(Image.new('RGB',(2,2)), 'http://local', 'ocr', endpoint='https://other.example/ocr', prompt='Metni oku')
    translator.list_models('http://local',endpoint='/v1/models')
    assert calls[0][0]=='http://local/v1/run' and calls[0][1]['prompt']=='English>Turkish: Hello'
    assert calls[1][0]=='https://other.example/ocr' and calls[1][1]['prompt']=='Metni oku'
    assert calls[2][0]=='http://local/v1/models'

def test_template_validation_and_literal_braces():
    assert format_translation_prompt('{{x}} {text}', 'English', 'Turkish', 'hi') == '{x} hi'
    for template in ('no placeholder', '{text.__class__}', '{text!r}', '{unknown}', '{text:>3}', '{text'):
        with pytest.raises(ValueError): format_translation_prompt(template, 'en', 'tr', 'hi')

def test_endpoint_requires_absolute_path_or_http_url():
    assert resolve_endpoint('http://server/', '/other') == 'http://server/other'
    for endpoint in ('', 'other', '//remote/endpoint'):
        with pytest.raises(ValueError): resolve_endpoint('http://server', endpoint)
