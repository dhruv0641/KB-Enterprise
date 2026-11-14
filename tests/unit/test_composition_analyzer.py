"""Unit tests for Product Composition Analyzer."""

import numpy as np
from PIL import Image
from app.services.image.composition_analyzer import CompositionAnalyzer

def test_composition_analyzer_bounding_box():
    # 400x400 canvas with a 100x200 product centered horizontally near bottom
    img = Image.new("RGB", (400, 400), color=(255, 255, 255))
    mask = Image.new("L", (400, 400), color=0)
    
    # Place product at x in [150, 250], y in [100, 350]
    mask_arr = np.array(mask)
    mask_arr[100:350, 150:250] = 255
    mask = Image.fromarray(mask_arr, mode="L")

    comp = CompositionAnalyzer.analyze(img, mask)

    assert comp.width == 400
    assert comp.height == 400
    assert comp.bbox == (150, 100, 249, 349)
    assert comp.bottom_contact_y == 349
    assert comp.top_y == 100
    assert 195.0 <= comp.center[0] <= 205.0
    assert 220.0 <= comp.center[1] <= 230.0
    assert comp.perspective_estimate in ("tabletop_eye_level", "elevated_three_quarter")
    assert comp.horizon_y > 0

def test_composition_analyzer_empty_mask_fallback():
    img = Image.new("RGB", (300, 300), color=(100, 100, 100))
    mask = Image.new("L", (300, 300), color=0)

    comp = CompositionAnalyzer.analyze(img, mask)

    assert comp.width == 300
    assert comp.height == 300
    assert comp.bottom_contact_y > 0
    assert comp.horizon_y > 0

