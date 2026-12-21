from ocr_studio.messages import CATALOGS, message

def test_locale_falls_back_and_formats():
    assert message('tray.show', locale='xx') == 'Göster'
    assert message('unknown.key', locale='xx') == 'unknown.key'
    assert message('ocr.invalid_paddle_directory', directory='/tmp/a') == 'Geçersiz Paddle model klasörü: /tmp/a (inference.yml bulunamadı)'

def test_plural_variants_and_partial_catalog(monkeypatch):
    monkeypatch.setitem(CATALOGS['tr'], 'test.count', {'one': '{count} öğe', 'other': '{count} öğe'})
    monkeypatch.setitem(CATALOGS, 'en', {'tray.show': 'Show'})
    assert message('tray.show', locale='en') == 'Show'
    assert message('test.count', locale='en', count=2) == '2 öğe'
    assert message('tray.quit', locale='en') == 'Çıkış'
