# KNOWN LIMITATIONS & SYSTEM SPECIFICATIONS

## 1. Hardware & Performance Limitations
- **GPU VRAM:** 4GB VRAM (NVIDIA RTX 3050 Laptop) requires sequential CPU offloading and float16 precision. SDXL models are not recommended for batch runs on 4GB VRAM without aggressive quantization; Stable Diffusion 1.5 / LCM is the recommended default.
- **Generation Speed:** Background generation time varies based on inference steps. Typical generation: 3-8 seconds per background with LCM/SD-Turbo or 15-25 seconds with SD 1.5 (20 steps). A batch of 500 images will take several hours and is designed to run unattended with pause/resume capabilities.

## 2. Segmentation Boundary Characteristics
- **Pixel-level guarantee:** Fully opaque product pixels (`alpha == 255`) are copied byte-for-byte from the source and verified. Semi-transparent edge pixels are decontaminated and blended with the new background, so their RGB values intentionally differ from the source to remove the old background fringe.
- **Segmentation accuracy:** BiRefNet produces a soft alpha mask, but no automatic model can identify every boundary perfectly in every photograph. Inspect the cutout and refine the mask for transparent glass, fine hair/fur, reflective chrome, motion blur, or products touching similarly colored backgrounds.
- **Complex Materials:** Products with transparent glass, fine hair/fur, or highly reflective chrome may require manual refinement in the Mask Editor for optimal silhouette isolation.

## 3. Gemini Free-Tier Limits
- **Quota Limits:** Gemini API free-tier has rate limits (RPM/RPD). The application handles 429 quota exhaustion gracefully by automatically falling back to the built-in local offline scene planner.
- **Scope:** Gemini generates text prompts and scene descriptions only; it does not generate images.

