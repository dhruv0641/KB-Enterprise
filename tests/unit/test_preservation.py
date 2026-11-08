"""Deterministic unit test for strict foreground RGB preservation."""

import numpy as np
from PIL import Image
import pytest
from app.services.compositing.compositor import Compositor
from app.services.verification.preservation_verifier import PreservationVerifier

def test_strict_foreground_rgb_preservation():
    """
    Non-negotiable requirement test:
    Assert that every single fully opaque foreground pixel in the composite output
    matches the source foreground RGB byte-for-byte, 100.00% exact equality.
    """
    width, height = 200, 200

    # 1. Create synthetic source image with distinct RGB patterns
    src_arr = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(height):
        for x in range(width):
            src_arr[y, x] = [(x * 3) % 256, (y * 5) % 256, (x + y) % 256]
    src_img = Image.fromarray(src_arr, mode="RGB")

    # 2. Create synthetic mask: centered circle is opaque (255), outer is background (0)
    mask_arr = np.zeros((height, width), dtype=np.uint8)
    center_y, center_x = height // 2, width // 2
    radius = 50
    for y in range(height):
        for x in range(width):
            if (x - center_x) ** 2 + (y - center_y) ** 2 <= radius ** 2:
                mask_arr[y, x] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    # 3. Create a contrasting background image
    bg_arr = np.full((height, width, 3), 42, dtype=np.uint8)
    bg_img = Image.fromarray(bg_arr, mode="RGB")

    # 4. Perform compositing
    compositor = Compositor(strict_mode=True)
    comp_img = compositor.composite(src_img, mask_img, bg_img)

    # 5. Verify results
    comp_arr = np.array(comp_img)
    opaque_mask = (mask_arr == 255)
    bg_mask = (mask_arr == 0)

    # Assert exact byte equality on all opaque pixels
    np.testing.assert_array_equal(
        comp_arr[opaque_mask],
        src_arr[opaque_mask],
        err_msg="Strict foreground RGB values were modified during compositing!"
    )

    # Assert background changed
    assert not np.array_equal(comp_arr[bg_mask], src_arr[bg_mask])
    np.testing.assert_array_equal(comp_arr[bg_mask], bg_arr[bg_mask])

    # 6. Verify via PreservationVerifier class
    verifier = PreservationVerifier(strict_tolerance=0)
    result = verifier.verify(src_img, mask_img, comp_img)

    assert result.passed is True
    assert result.opaque_match_percentage == 100.0
    assert result.opaque_pixels > 0
    assert result.dimensions_match is True

