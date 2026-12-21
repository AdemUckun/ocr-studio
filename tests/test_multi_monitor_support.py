import pytest
from unittest.mock import MagicMock, patch
from src.multi_monitor_support import MultiMonitorSupport

@pytest.fixture
def monitor_support():
    return MultiMonitorSupport()

def test_get_monitors_returns_list(monitor_support):
    monitors = monitor_support.get_monitors()
    assert isinstance(monitors, list)
    if monitors:
        assert len(monitors[0]) == 4

def test_is_point_on_any_monitor_positive(monitor_support):
    with patch.object(MultiMonitorSupport, 'get_monitors', return_value=[(0, 0, 1920, 1080)]):
        assert monitor_support.is_point_on_any_monitor(500, 500) is True

def test_is_point_on_any_monitor_negative(monitor_support):
    with patch.object(MultiMonitorSupport, 'get_monitors', return_value=[(0, 0, 1920, 1080)]):
        assert monitor_support.is_point_on_any_monitor(2000, 2000) is False

def test_virtual_screen_size_calculation(monitor_support):
    # Mock two monitors side-by-side
    mock_monitors = [(0, 0, 1920, 1080), (1920, 0, 1920, 1080)]
    with patch.object(MultiMonitorSupport, 'get_monitors', return_value=mock_monitors):
        width, height = monitor_support.get_virtual_screen_size()
        assert width == 3840
        assert height == 1080