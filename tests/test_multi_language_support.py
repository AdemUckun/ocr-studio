import pytest
from src.multi_language_support import MultiLanguageSupport

def test_default_language():
    mls = MultiLanguageSupport()
    assert mls.get_text("welcome") == "Welcome"

def test_switch_to_turkish():
    mls = MultiLanguageSupport()
    mls.set_language("tr")
    assert mls.get_text("welcome") == "Hoş geldiniz"
    assert mls.get_text("success") == "İşlem başarılı"

def test_switch_to_code():
    mls = MultiLanguageSupport()
    mls.set_language("code")
    assert "std::cout" in mls.get_text("welcome")
    assert "return true" in mls.get_text("success")

def test_switch_back_to_english():
    mls = MultiLanguageSupport()
    mls.set_language("tr")
    mls.set_language("en")
    assert mls.get_text("welcome") == "Welcome"

def test_invalid_language():
    mls = MultiLanguageSupport()
    with pytest.raises(ValueError):
        mls.set_language("fr")

def test_missing_key():
    mls = MultiLanguageSupport()
    assert mls.get_text("non_existent") == "non_existent"