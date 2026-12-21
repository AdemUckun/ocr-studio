import pytest
from unittest.mock import MagicMock
from ocr_studio.browser_ocr import BrowserDOMAnalysis

def test_dom_analysis_no_driver():
    analyzer = BrowserDOMAnalysis(driver=None)
    result = analyzer.get_tab_dom_structure()
    assert result["status"] == "failed"
    assert "No browser driver connected" in result["error"]

def test_dom_analysis_with_mock_driver():
    mock_driver = MagicMock()
    mock_driver.page_source = "<html><body>Test Body</body></html>"
    mock_driver.title = "Test Page"
    mock_driver.current_url = "http://example.com"
    
    analyzer = BrowserDOMAnalysis(driver=mock_driver)
    result = analyzer.get_tab_dom_structure()
    
    assert result["status"] == "success"
    assert result["metadata"]["title"] == "Test Page"
    assert "Test Body" in result["body_preview"]

def test_find_elements_by_selector():
    mock_driver = MagicMock()
    mock_element = MagicMock()
    mock_element.tag_name = "div"
    mock_element.text = "Hello World"
    mock_element.location = {'x': 10, 'y': 20}
    mock_element.size = {'width': 100, 'height': 50}
    mock_element.get_attribute.side_effect = lambda attr: "my-id" if attr == "id" else "my-class"
    
    mock_driver.find_elements.return_value = [mock_element]
    
    analyzer = BrowserDOMAnalysis(driver=mock_driver)
    elements = analyzer.find_elements_by_selector(".some-class")
    
    assert len(elements) == 1
    assert elements[0]["tag"] == "div"
    assert elements[0]["id"] == "my-id"
    assert elements[0]["bbox"] == {"x": 10, "y": 20, "width": 100, "height": 50}

def test_find_elements_empty_or_none():
    analyzer = BrowserDOMAnalysis(driver=MagicMock())
    assert analyzer.find_elements_by_selector("") == []
    
    analyzer_no_driver = BrowserDOMAnalysis(driver=None)
    assert analyzer_no_driver.find_elements_by_selector(".any") == []