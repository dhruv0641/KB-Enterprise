# ARCHITECTURAL DECISIONS & RISK REGISTER

## Architectural Decisions

### AD-01: Python Runtime & Execution Environment
- **Decision:** Python 3.11.16 x64 managed via `uv`.
- **Rationale:** Strict reproducibility, fast package resolution, compatible with all pinned PySide6, PyTorch, Diffusers, and ONNX Runtime versions.
- **Hardware Compatibility:** 64-bit Windows, fits system architecture cleanly.

### AD-02: GPU & VRAM Strategy (4GB NVIDIA RTX 3050 Laptop GPU)
- **Constraint:** RTX 3050 Laptop has 4096 MiB VRAM. Standard SD 1.5 in float32 uses ~4.5GB VRAM which can OOM during peak diffusion steps.
- **Solution:**
  1. Use `torch.float16` precision.
  2. Enable sequential CPU offload (`pipe.enable_sequential_cpu_offload()`) or model CPU offload (`pipe.enable_model_cpu_offload()`).
  3. Enable attention slicing (`pipe.enable_attention_slicing()`) and VAE tiling (`pipe.enable_vae_tiling()`).
  4. Explicit garbage collection (`gc.collect()`, `torch.cuda.empty_cache()`) between generation steps.
  5. Default generation resolution: 512x512 or 768x768, resized/composited to target canvas.

### AD-03: Product RGB Preservation Strategy
- **Core Principle:** The foreground product image is NEVER input into the generative model.
- **Algorithm:**
  1. User input photograph is loaded once and stored byte-for-byte (`original_source.png`).
  2. Segmentation mask (alpha channel) is generated and validated.
  3. Background generator generates an EMPTY scene with NO product.
  4. Compositor overlays original foreground RGB directly onto generated background using the alpha mask.
  5. For all pixels where mask == 255 (fully opaque foreground), output RGB == source RGB identically.
  6. Automated test verifies 100% exact equality on all fully opaque pixels.

### AD-04: Background Uniqueness Strategy
- **Issue:** Changing seeds alone with a single prompt can produce visually indistinguishable backgrounds.
- **Solution:**
  1. Deterministic Multi-Dimensional Scene Planner varies lighting, surface, backdrop, environment, and color palette.
  2. UniquenessManager computes:
     - Exact SHA-256 hash.
     - Perceptual hash (pHash) on the background region only (excluding the shared product foreground).
     - Distance comparison against all previously accepted backgrounds for the project.
  3. Threshold-based rejection with configurable max retries (default 5).

### AD-05: Gemini Integration & Secrets Management
- **Role:** Product analysis, category detection, and creative scene planning.
- **Separation:** Gemini is purely advisory for prompt generation. If unavailable or disabled, the local offline scene planner runs seamlessly.
- **Secrets:** The API key is stored encrypted via Windows DPAPI (Data Protection API) or Windows Credential Manager. It is NEVER logged, written to SQLite, or serialized to JSON sidecars.

---

## Risk Register

| Risk | Severity | Mitigation |
|---|---|---|
| CUDA OOM on 4GB RTX 3050 | High | Float16, model CPU offload, attention slicing, VAE tiling, and CPU fallback. |
| Incomplete segmentation edge artifacts | Medium | Interactive Mask Editor (brush add/remove, feathering, edge preview, undo/redo). |
| High generation time for 500 images | Medium | Sequential processing, progress tracking, pause/resume, persistent SQLite state, ETA estimation. |
| Corrupt intermediate output on crash | High | Atomic file writes: generate to `.tmp`, verify image integrity, atomically rename to final output. |
| Internet dependency | Low | Fully local execution by default; Gemini is optional and prompt-only. |

