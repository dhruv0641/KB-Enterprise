# PRODUCT BACKGROUND STUDIO
## Solution Architecture, Implementation Blueprint & Antigravity Master Execution Prompt

**Document type:** Software architecture + end-to-end implementation specification  
**Target:** Windows 10/11 desktop application (`.exe`)  
**Primary mode:** Local-first, offline-capable image processing  
**Working name:** Product Background Studio  
**Version:** 1.0  
**Status:** Implementation-ready specification

---

# 1. Product vision

Build a professional Windows desktop application that accepts **one product photograph and a requested quantity** (for example 10, 100, 500, or a custom number) and creates that many product photographs with different backgrounds.

The product itself must remain the original product. The application must not regenerate, redraw, beautify, recolour, reshape, sharpen, or otherwise modify the product.

The central design principle is:

> **Segment the product, preserve its original RGB pixels, generate a background separately, and composite the untouched foreground onto that background.**

This is not a general image-to-image editing application. It is a controlled background replacement and batch-compositing system.

The application must:
- Run as a Windows desktop application with a proper GUI and distributable `.exe`.
- Store projects, images, models, logs, metadata, and database locally on the user's PC.
- Work without an internet connection after installation and model downloads, except for optional Gemini-powered intelligence.
- Accept a single input photograph and a user-defined output quantity.
- Generate visually diverse backgrounds and avoid duplicate outputs.
- Process long jobs without an artificial time limit, while supporting pause, resume, cancel, and recovery.
- Record every important operation with date/time, status, model, seed, file hashes, and error details.
- Be usable by a non-technical user.

# 2. Non-negotiable product-preservation rules

## 2.1 What must remain unchanged

Preserve the original product's:
- Shape, dimensions, proportions, and orientation.
- Colour, texture, material, and surface details.
- Logo, branding, printed text, labels, and serial markings.
- Buttons, stitching, edges, components, accessories, and visible details.
- Original RGB values for pixels classified as product pixels.

The product must never be sent through a generative image-editing operation.

## 2.2 What may change

Only the background may be generated or changed. Permitted background work includes:
- Studio backgrounds, gradients, walls, floors, tabletops, and environments.
- Different colour palettes and visual themes.
- Environmental light and background decoration.
- A separately generated contact shadow behind the product, if enabled.
- Background blur or depth effects, provided they do not affect foreground pixels.

## 2.3 Honest technical guarantee

A segmentation model cannot perfectly identify every product boundary for every photograph. The software must distinguish between:
1. **RGB preservation:** retained foreground RGB pixels are copied from the original image without generative modification.
2. **Segmentation accuracy:** the mask decides which pixels are foreground. This may need correction for transparent, reflective, furry, thin, or complex-edged products.
3. **Compositing:** alpha blending can affect edge pixels. Keep the original RGB layer separately and use the mask only as alpha. Offer a strict-preservation mode that does not alter foreground RGB values.

Do not advertise that all original product pixels can always be automatically detected perfectly. Provide a mask preview and manual correction tools.

## 2.4 Strict mode (default)

- Keep the original image dimensions and colour profile where practical.
- Keep the original foreground RGB array unchanged.
- Do not apply colour correction, relighting, denoising, sharpening, retouching, resizing, or generative editing to the foreground.
- Use an alpha mask to composite the original foreground over the generated background.
- Use background-only shadows. Do not paint over product pixels.
- Export a lossless PNG as the master output. JPEG export may be offered as an additional copy, never as the only master.
- Record source-image SHA-256 and output foreground-preservation verification data.

# 3. Hardware and operating assumptions

Known development target:
- Windows desktop/laptop.
- 16 GB system RAM.
- NVIDIA RTX 3050 / 3050 Ti class GPU (exact VRAM must be detected at runtime).
- Local storage available for model weights and large output batches.

The software must not assume high-end GPU memory.

Implement:
- GPU capability detection using PyTorch.
- VRAM-aware model selection.
- Low-VRAM mode.
- CPU fallback where supported.
- Sequential generation by default; do not load several large diffusion models simultaneously.
- Configurable image dimensions and batch concurrency.
- Memory cleanup between generations.
- Graceful handling of CUDA out-of-memory errors.
- A performance benchmark during first setup.

Do not promise a fixed processing speed. 500 backgrounds may take many hours on modest hardware. The application must keep working, show progress, and recover after interruption.

# 4. Recommended technology stack

Use a modular Python application.

| Layer | Preferred technology | Purpose |
|---|---|---|
| Desktop GUI | PySide6 | Native-feeling Windows UI |
| Application language | Python 3.11 or compatible pinned version | Main application |
| Image operations | Pillow + OpenCV + NumPy | Masking, compositing, hashes, image I/O |
| Foreground segmentation | rembg/U²-Net lightweight default; SAM 2 optional refinement | Extract product mask |
| Optional interactive segmentation | SAM 2 compatible checkpoint | User-guided mask refinement |
| Local image generation | Diffusers-compatible Stable Diffusion model | Generate background-only images |
| Prompt intelligence | Gemini API, configurable model ID | Product description and scene planning |
| Local database | SQLite | Jobs, outputs, settings, audit records |
| Metadata | JSON sidecars | Portable generation traceability |
| Logging | Python logging with rotating files | Diagnostic and audit logs |
| Packaging | PyInstaller | Windows executable |
| Installer | Inno Setup | Optional professional Windows installer |
| Secret storage | Windows DPAPI / Credential Manager | Protect Gemini API key |
| Testing | pytest | Unit, integration, and acceptance tests |

Pin dependency versions and maintain a tested lock file. Do not blindly install latest packages during every launch.

# 5. Core user workflow

1. User opens Product Background Studio.
2. User creates a new project.
3. User imports one photograph (JPG, JPEG, PNG, or WebP).
4. Application displays the photograph and basic image information.
5. Application detects the product and proposes a foreground mask.
6. User reviews the mask and corrects it if needed.
7. User chooses output quantity: 1, 10, 50, 100, 500, or custom integer.
8. User chooses background style:
   - Automatic variety.
   - Premium studio.
   - Minimal / clean.
   - Lifestyle.
   - Luxury.
   - Outdoor.
   - Seasonal.
   - Custom prompt.
9. User chooses optional output resolution and file format.
10. User chooses duplicate strictness and whether to require manual review.
11. User presses **Generate**.
12. Application creates a persistent job and starts a sequential task queue.
13. Each output is generated, composited, verified, and saved independently.
14. UI shows progress, current item, elapsed time, estimated remaining time where measurable, failures, and retry count.
15. User may pause, resume, cancel, or close the application safely.
16. On restart, the application offers to resume unfinished work.
17. User opens the output folder or exports a project report.

# 6. UI / UX specification

Build a polished professional desktop interface, not a basic demo window.
Navigation: Dashboard, New Project, Projects, Processing Queue, Output Gallery, Model Manager, Settings, Logs / Diagnostics.
Includes mask editor with brush add/remove, brush size, undo/redo, zoom/pan, edge preview, save.

# 7. Image processing pipeline

Stages A through I as specified in the master prompt.
- Stage A: Input validation
- Stage B: Product analysis (local fallback or Gemini)
- Stage C: Foreground mask
- Stage D: Background plan
- Stage E: Background generation (local diffusion, empty background only)
- Stage F: Background quality and uniqueness checks (exact hash, pHash, similarity)
- Stage G: Compositing (strict RGB preservation)
- Stage H: Preservation verification (exact-match assertion on opaque pixels)
- Stage I: Save and commit output (atomic rename, sidecars, SQLite update)

# 8. Numbering, folder structure, and traceability
Structured project storage, sidecar JSONs, zero-padded sequence numbers, SHA-256 verification.

# 9. SQLite data model
projects, jobs, outputs, events, model_registry tables.

# 10. Job engine, recovery, and time handling
Persistent state machine: created -> queued -> running -> pausing -> paused -> running -> completed.
Survives application restart.

# 11. Storage and privacy
Local-first, never uploads source images.

# 12. Duplicate-prevention design
UniquenessManager with SHA-256, perceptual hash, background-only similarity, and retry budget.

# 13. Gemini prompt-planning contract
Optional intelligence service, validated structured JSON, safe fallback.

# 14. Background variety planner
Multi-dimensional scene combinations (environment, material, lighting, palette, mood).

# 15. Installation and first-run setup
GPU detection, model weights, smoke tests, Windows executable packaging.

# 16. Executable and distribution
PyInstaller build, standalone .exe, setup/installer, desktop shortcut.

# 17. Repository structure
Modular Python application.

# 18. Phases 0 through 11
Detailed execution phases.

