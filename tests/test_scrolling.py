import pytest
from src.scrolling import scroll_page

def test_scroll_down():
    assert scroll_page('down', 500) == "Scrolled down by 500 pixels"

def test_scroll_up():
    assert scroll_page('up', 200) == "Scrolled up by 200 pixels"

def test_invalid_direction():
    with pytest.raises(ValueError, match="Direction must be 'up' or 'down'"):
        scroll_page('left', 100)
