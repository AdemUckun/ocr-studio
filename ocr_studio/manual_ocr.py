import logging
from typing import List, Tuple, Optional, Any

logger = logging.getLogger(__name__)

class ManualOCR:
    """
    Handles OCR operations specifically for manually defined regions.
    """
    def __init__(self, engine=None):
        self.engine = engine

    def process_region(self, image: Any, region: Tuple[int, int, int, int]) -> Optional[str]:
        """
        Process a specific region (x, y, w, h) of the image.
        """
        if region is None or len(region) != 4:
            logger.warning(f"Invalid region provided: {region}")
            raise ValueError("Region must be a tuple of (x, y, width, height)")
        
        x, y, w, h = region
        # Simulation of OCR processing
        logger.info(f"Processing region: {region}")
        return f"Text from {region}"

    def process_multiple_regions(self, image: Any, regions: List[Tuple[int, int, int, int]]) -> List[Optional[str]]:
        """
        Process multiple regions sequentially.
        """
        if not regions:
            return []
            
        results = []
        for region in regions:
            try:
                results.append(self.process_region(image, region))
            except Exception as e:
                logger.error(f"Error processing region {region}: {e}")
                results.append(None)
        return results