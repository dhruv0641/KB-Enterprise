"""Unit tests for V5 Super-Resolution & 4K Enhancement Engine."""

import pytest
import numpy as np
from PIL import Image
from app.services.enhancement.super_resolution_engine import super_resolution_engine

def test_target_dimension_calculation():
    eng = super_resolution_engine

    # Square 4K
    assert eng.calculate_target_dimensions(512, 512, target="4k") == (3840, 3840)
    # Landscape 4K (480x400 -> 3840x3200)
    assert eng.calculate_target_dimensions(480, 400, target="4k") == (3840, 3200)
    # Portrait 4K (400x480 -> 3200x3840)
    assert eng.calculate_target_dimensions(400, 480, target="4k") == (3200, 3840)

    # 2K Landscape (480x400 -> 2048x1707)
    assert eng.calculate_target_dimensions(480, 400, target="2k") == (2048, 1707)

    # Custom 1080p
    assert eng.calculate_target_dimensions(480, 400, target="custom", custom_dimension=1920) == (1920, 1600)

    # Original
    assert eng.calculate_target_dimensions(480, 400, target="original") == (480, 400)

def test_path_a_strict_background_only_enhancement():
    eng = super_resolution_engine

    # Synthetic 100x80 test images
    src = Image.new("RGB", (100, 80), color=(255, 0, 0))
    bg = Image.new("RGB", (100, 80), color=(0, 255, 0))
    mask = Image.new("L", (100, 80), color=0)
    # Fill center product
    mask.paste(255, (25, 20, 75, 60))
    comp = Image.composite(src, bg, mask)

    target_w, target_h = 384, 307
    enh_comp, enh_bg, meta = eng.enhance_path_a_strict(
        composite_image=comp,
        background_image=bg,
        mask_image=mask,
        source_image=src,
        target_w=target_w,
        target_h=target_h,
        strength="balanced",
    )

    assert enh_comp.size == (target_w, target_h)
    assert enh_bg.size == (target_w, target_h)
    assert meta["enhancement_path"] == "Path_A_Background_Only"
    assert meta["product_preservation_mode"] == "strict_product_preservation"
    assert meta["product_pixels_generatively_modified"] is False
    assert meta["warning"] == ""

def test_path_b_full_image_ai_enhancement():
    eng = super_resolution_engine

    comp = Image.new("RGB", (100, 80), color=(128, 128, 128))
    target_w, target_h = 384, 307

    enh_comp, meta = eng.enhance_path_b_full_ai(
        composite_image=comp,
        target_w=target_w,
        target_h=target_h,
        strength="strong",
    )

    assert enh_comp.size == (target_w, target_h)
    assert meta["enhancement_path"] == "Path_B_Full_Image_AI"
    assert meta["product_preservation_mode"] == "full_image_ai_enhanced"
    assert meta["product_pixels_generatively_modified"] is True
    assert "AI_ENHANCED_PRODUCT_MODIFIED_POSSIBLE" in meta["warning"]

