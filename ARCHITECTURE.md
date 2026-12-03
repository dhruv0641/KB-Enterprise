# PRODUCT BACKGROUND STUDIO - ARCHITECTURE SPECIFICATION

## 1. High-Level System Architecture

```mermaid
graph TD
    User([User]) --> UI[PySide6 Desktop GUI]
    UI --> AppCore[Application Core / Project Service]
    AppCore --> JobEngine[Batch Job Engine & State Machine]
    
    subgraph Pipeline [Controlled Background Replacement Pipeline]
        InputImage[Original Product Photo] --> SegEngine[Segmentation & Matting: rembg / BiRefNet]
        SegEngine --> MaskEditor[Mask Review / Correction]
        MaskEditor --> CleanMask[Lossless Alpha Mask]
        
        Planner[Scene Planner: Gemini API or Local Fallback] --> Prompts[Diverse Empty Scene Prompts]
        Prompts --> DiffGen[Local Diffusion Model]
        DiffGen --> RawBG[Candidate Empty Background]
        
        RawBG --> UniqMgr[Global Uniqueness Manager: SHA-256, pHash & dHash]
        UniqMgr -- Duplicate Detected --> Prompts
        UniqMgr -- Unique Background Accepted --> Compositor[Product-Preserving Compositor]
        
        InputImage --> Compositor
        CleanMask --> Compositor
        Compositor --> OutputPNG[Master Lossless Composite PNG]
        OutputPNG --> Verifier[Strict RGB Preservation Verifier]
    end
    
    JobEngine --> Pipeline
    Pipeline --> Storage[Local File Storage & SQLite Database]
    Storage --> Sidecars[JSON Metadata Sidecars]
    Storage --> DB[(studio.sqlite3)]
```

## 2. Component Breakdown

### 2.1 Core Services (`app/services/`)
- `project_service.py`: Project lifecycle, directory structure setup, input validation.
- `job_service.py`: Batch execution, queue management, pause/resume/cancel, checkpoint recovery.
- `image_service.py`: Image loading with EXIF orientation correction, SHA-256 calculation, lossless saving.
- `segmentation/`: Soft-alpha matting with `rembg` BiRefNet by default, optional IS-Net/U²-Net, edge decontamination, cached inference, and manual correction.
- `generation/`: Background-only diffusion generation using `diffusers` with float16 and CPU offload.
- `gemini/`: Product visual analysis and creative scene planning via Google Gemini API (optional).
- `uniqueness/`: Exact SHA-256, pHash, and dHash checks against a persistent fingerprint index across all projects; legacy dHashes are rebuilt from retained empty backgrounds.
- `compositing/`: Strict foreground RGB preservation, alpha compositing, contact shadows.
- `verification/`: Automated verification checking that foreground pixels at `mask == 255` remain 100% identical.

### 2.2 Storage & Persistence (`app/storage/`)
- SQLite database (`studio.sqlite3`) with tables: `projects`, `jobs`, `outputs`, `events`, `model_registry`.
- Portable JSON sidecars alongside every output: `product_000001.json`.
- Windows DPAPI credential storage for Gemini API key.

### 2.3 User Interface (`app/ui/`)
- Built with PySide6 (Qt 6).
- Pages: Dashboard, New Project, Mask Editor, Processing Queue, Output Gallery, Model Manager, Settings, Logs.

