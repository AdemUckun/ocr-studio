import json
from typing import Dict, List, Any, Optional

class BrowserDOMAnalysis:
    """
    Handles DOM analysis for a selected browser tab.
    Provides methods to extract structural information and element attributes.
    """
    def __init__(self, driver=None):
        self.driver = driver

    def get_tab_dom_structure(self) -> Dict[str, Any]:
        """
        Analyzes the current active tab and returns its simplified DOM structure.
        """
        if not self.driver:
            return {"error": "No browser driver connected", "status": "failed"}
        
        try:
            page_source = self.driver.page_source
            title = self.driver.title
            url = self.driver.current_url
            
            return {
                "status": "success",
                "metadata": {
                    "title": title,
                    "url": url
                },
                "body_preview": page_source[:1000] if page_source else ""
            }
        except Exception as e:
            return {"error": f"WebDriver Error: {str(e)}", "status": "failed"}

    def find_elements_by_selector(self, selector: str) -> List[Dict[str, Any]]:
        """
        Finds elements based on CSS selectors and extracts their properties including coordinates.
        """
        if not self.driver or not selector:
            return []
            
        try:
            elements = self.driver.find_elements("css selector", selector)
            results = []
            for el in elements:
                # Extracting location and size is critical for OCR targeting
                loc = el.location
                size = el.size
                results.append({
                    "tag": getattr(el, 'tag_name', 'unknown'),
                    "text": getattr(el, 'text', ''),
                    "id": el.get_attribute("id"),
                    "class": el.get_attribute("class"),
                    "bbox": {
                        "x": loc['x'] if loc else 0,
                        "y": loc['y'] if loc else 0,
                        "width": size['width'] if size else 0,
                        "height": size['height'] if size else 0
                    }
                })
            return results
        except Exception:
            return []