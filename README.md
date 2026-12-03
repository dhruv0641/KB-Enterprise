# Product Background Studio

Professional Windows desktop application for controlled background replacement and batch compositing with non-negotiable product foreground preservation.

## Key Capabilities
- **Strict Product Preservation:** Fully opaque product pixels are copied byte-for-byte from the source. Soft edge pixels use decontaminated foreground colors to remove the old background fringe.
- **Batch Background Generation:** Generates 1, 10, 50, 100, 500, or custom background scenes using a local Diffusers-compatible Stable Diffusion model.
- **Scene Intelligence:** Offline multi-dimensional scene planner with optional Google Gemini API integration for product analysis and scene conceptualization.
- **Global Background Uniqueness:** Exact SHA-256, pHash, and dHash fingerprints are compared against saved outputs across all projects; legacy dHashes are rebuilt from retained background images.
- **Batch Engine & Recovery:** Persistent SQLite job engine with pause, resume, cancel, checkpoint recovery, and disk-space safety.
- **Local-First & Offline:** Runs completely offline after local model weights are acquired.
- **Windows Executable:** Distributable `.exe` built with PyInstaller.

## Technical Architecture
- **GUI:** PySide6 (Qt 6)
- **Segmentation:** rembg BiRefNet general model with soft alpha and edge-color decontamination; IS-Net and U²-Net remain selectable, with interactive mask correction.
- **Generation:** Diffusers (Stable Diffusion 1.5 / LCM) with float16 and sequential CPU offloading for 4GB RTX 3050 GPUs
- **Compositing:** Strict foreground copy over generated background with contact shadow support
- **Verification:** Automated strict foreground RGB equality verification
- **Persistence:** SQLite WAL database, JSON sidecars, Windows DPAPI secret protection

