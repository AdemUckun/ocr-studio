import pytest
from ocr_studio.manual_ocr import ManualOCR

def test_manual_ocr_single_region():
    ocr = ManualOCR()
    dummy_image = "fake_image_data"
    region = (10, 10, 100, 50)
    result = ocr.process_region(dummy_image, region)
    assert result == f"Text from {region}"

def test_manual_ocr_invalid_region():
    ocr = ManualOCR()
    with pytest.raises(ValueError):
        ocr.process_region("img", (10, 10))

def test_manual_ocr_multiple_regions():
    ocr = ManualOCR()
    dummy_image = "fake_image_data"
    regions = [(0, 0, 10, 10), (20, 20, 10, 10)]
    results = ocr.process_multiple_regions(dummy_image, regions)
    assert len(results) == 2
    assert results[0] == "Text from (0, 0, 10, 10)"
    assert results[1] == "Text from (20, 20, 10, 10)"

def test_manual_ocr_mixed_regions():
    ocr = ManualOCR()
    regions = [(0, 0, 10, 10), "invalid"]
    results = ocr.process_multiple_regions("img", regions)
    assert results[0] == "Text from (0, 0, 10, 10)"
    assert results[1] is None