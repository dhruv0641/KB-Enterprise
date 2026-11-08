"""Unit tests for image loading, validation, and EXIF handling."""

import tempfile
from pathlib import Path
from PIL import Image
import pytest
from app.core.exceptions import ImageValidationError
from app.services.image_service import validate_and_load_image

def test_valid_image_loading(tmp_path: Path):
    test_img = Image.new("RGB", (100, 100), color=(200, 50, 50))
    img_path = tmp_path / "product.png"
    test_img.save(img_path)

    loaded, meta = validate_and_load_image(img_path)
    assert loaded.size == (100, 100)
    assert meta["original_width"] == 100
    assert meta["original_height"] == 100
    assert len(meta["sha256"]) == 64

def test_nonexistent_image_raises_error():
    with pytest.raises(ImageValidationError):
        validate_and_load_image(Path("C:/nonexistent/fake_image.png"))

def test_corrupt_file_raises_error(tmp_path: Path):
    corrupt_path = tmp_path / "corrupt.png"
    corrupt_path.write_bytes(b"not a valid png file header or content")

    with pytest.raises(ImageValidationError):
        validate_and_load_image(corrupt_path)

def test_unsupported_extension(tmp_path: Path):
    bad_ext_path = tmp_path / "test.txt"
    bad_ext_path.write_text("hello")

    with pytest.raises(ImageValidationError) as exc:
        validate_and_load_image(bad_ext_path)
    assert "Unsupported format" in str(exc.value)

