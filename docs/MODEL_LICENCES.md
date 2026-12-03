# THIRD-PARTY MODEL & LIBRARY LICENCES (V3 QUALITY SPECIFICATION)

This document records the official licences, sources, and commercial suitability of all third-party models and libraries evaluated and utilized in **RAJA — AI Product Studio**.

---

## 1. Primary Generation & Rendering Engines

### A. Procedural Studio Renderer (legacy fallback)
- **Engine Type:** Native procedural material and lighting renderer.
- **Usage:** Retained as an explicitly injectable fallback. The quality-first job path uses the configured local Diffusers model by default.
- **Output:** Deterministic procedural surfaces; these are not photographs and should not be presented as photorealistic model output.

### B. Stable Diffusion v1.5 Photorealistic Engine
- **Model:** `runwayml/stable-diffusion-v1-5`
- **Distribution:** via Hugging Face Diffusers
- **Licence:** CreativeML OpenRAIL-M
- **Source:** https://huggingface.co/runwayml/stable-diffusion-v1-5
- **Commercial Use:** Allowed under standard RAIL behavioural conditions (no illegal/harmful content).
- **Hardware Profile:** Optimized for 4.0 GB VRAM via float16, attention slicing, and CPU offload.

---

## 2. Evaluated Tournament Models (V3 Benchmark)

| Model Name | Checkpoint ID | Official Licence | Commercial Viability | Hardware Feasibility on RTX 3050 (4GB) |
|:---|:---|:---|:---|:---|
| **FLUX.2 [klein] 4B** | `black-forest-labs/FLUX.2-klein-4B` | Apache 2.0 | ✅ Permitted | ❌ Exceeds 4GB VRAM (Requires 8GB+) |
| **FLUX.1 [schnell]** | `black-forest-labs/FLUX.1-schnell` | Apache 2.0 | ✅ Permitted | ❌ Exceeds 4GB VRAM / 16GB RAM (23.8 GB) |
| **Stable Diffusion 3.5 Medium** | `stabilityai/stable-diffusion-3.5-medium` | Stability Community License | ⚠️ Revenue threshold limits | ❌ Exceeds 4GB VRAM (Requires 10GB+) |
| **Qwen-Image-2512** | `Qwen/Qwen-Image-2512` | Qwen Community License | ⚠️ Checkpoint dependent | ❌ Exceeds 4GB VRAM (Requires 20GB+) |
| **Z-Image Turbo / SDXL Turbo** | `stabilityai/sdxl-turbo` | Non-Commercial Research License | ❌ Non-commercial only | ❌ Exceeds 4GB VRAM |

---

## 3. Foreground Segmentation Engine
- **Default model:** BiRefNet general (`birefnet-general`), provided through `rembg`.
- **Alternatives:** IS-Net general (`isnet-general-use`) and U²-Net (`u2net`).
- **Distribution:** via `rembg`
- **Library licence:** rembg is MIT licensed. Model weights have separate terms; verify the selected checkpoint's terms before commercial redistribution or embedding weights in a product.
- **Source:** https://github.com/danielgatis/rembg
- **Usage:** Local soft-alpha foreground matting with edge-color decontamination. The selected model weights download on first use and are cached locally.

---

## 4. Core System & Graphics Libraries
- **PySide6 (Qt 6):** GNU Lesser General Public License version 3 (LGPLv3)
- **PyTorch:** Modified BSD License
- **NumPy:** BSD 3-Clause License
- **OpenCV:** Apache License 2.0
- **Pillow (PIL):** HPND License
- **Pydantic:** MIT License
- **Accelerate:** Apache License 2.0
- **Diffusers:** Apache License 2.0

---

## 5. Google Gemini API (Optional Intelligence Service)
- **Service:** Google Gemini API (`gemini-2.5-flash`)
- **Terms:** Subject to Google APIs Terms of Service and Generative AI Additional Terms of Service.
- **Privacy Notice:** When enabled, minimum product description metadata is submitted for prompt conceptualization. The source image is never submitted to third-party image generation models.
