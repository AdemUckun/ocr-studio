import json
from ocr_studio.configuration import BY_KEY, defaults, guide_rows, merged_settings, parse_profile, reset_settings, validate


def test_legacy_profile_and_unknown_fields_round_trip():
    original = {'engine': 'PaddleOCR', 'interval': 1000, 'regions': [{'name': 'A', 'rect': [-2, 0, 200, 50], 'enabled': True, 'future': 2}], 'future_option': {'version': 2}}
    parsed, errors = parse_profile(json.dumps(original))
    assert not errors and parsed == original
    merged, errors = merged_settings(parsed, {'interval': 2000})
    assert not errors and merged['future_option'] == {'version': 2}
    assert original['interval'] == 1000


def test_invalid_profile_does_not_mutate_input():
    original = {'regions': [{'name': 'x', 'rect': [0, 0, 0, 5], 'enabled': True}], 'fps': 0, 'future': 2}
    data, errors = validate(original)
    assert set(errors) == {'regions', 'fps'}
    assert data == original
    assert parse_profile('broken')[1]
    assert parse_profile('[]')[1]


def test_reset_preserves_unknown_values_and_is_scoped():
    original = {'fps': 12, 'interval': 2000, 'host': 'http://example', 'unknown': 7, 'regions': [{'name': 'r', 'rect': [0, 0, 3, 3], 'enabled': True}]}
    result = reset_settings(original, category='Yakalama')
    assert result['fps'] == 5 and result['interval'] == 1000
    assert result['host'] == 'http://example' and result['unknown'] == 7
    assert result['regions'] == original['regions']
    assert original['fps'] == 12
    assert reset_settings(original, key='fps')['interval'] == 2000


def test_defaults_and_guide_are_independent():
    one, two = defaults(), defaults()
    one['regions'].append('test')
    assert two['regions'] == []
    assert 'auto' not in one and not BY_KEY['auto'].persisted
    assert dict((spec.key, value) for spec, value in guide_rows({'fps': 8}))['fps'] == 8


def test_legacy_numeric_strings_are_accepted():
    data, errors = parse_profile('{"fps": "5"}')
    assert not errors and data['fps'] == 5


def test_settings_guide_displays_live_and_default_values():
    import os
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
    from ocr_studio.settings_guide import SettingsGuide
    app = QApplication.instance() or QApplication([])
    guide = SettingsGuide({'fps': 9})
    labels = [guide.table.item(i, 1).text() for i in range(guide.table.rowCount())]
    row = labels.index('Azami yakalama FPS')
    assert guide.table.item(row, 3).text() == '9'
    assert guide.table.item(row, 4).text() == '5'
    assert guide.table.item(row, 5).text() == '1–30'
    guide.set_values({'fps': 10})
    assert guide.table.item(row, 3).text() == '10'
    guide.close()

def test_new_customization_validation_and_guide_search():
    import os
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
    from ocr_studio.settings_guide import SettingsGuide
    assert not validate({'border_color':'#1234ff', 'border_width':8, 'theme':'dark'})[1]
    assert set(validate({'border_color':'red', 'border_width':99, 'theme':'invalid'})[1]) == {'border_color', 'border_width', 'theme'}
    app = QApplication.instance() or QApplication([])
    guide=SettingsGuide({}); guide.search.setText('sınır kalınlığı')
    shown=[guide.table.item(i,1).text() for i in range(guide.table.rowCount()) if not guide.table.isRowHidden(i)]
    assert shown == ['Bölge sınır kalınlığı']
    guide.close()
