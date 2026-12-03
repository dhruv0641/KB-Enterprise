# PRODUCT BACKGROUND STUDIO — USER GUIDE

## 1. Introduction & Overview
Product Background Studio is an enterprise Windows desktop application designed to replace product photograph backgrounds at scale (1, 10, 50, 100, 500, or custom quantities) while maintaining a non-negotiable guarantee:
**Fully opaque original product pixels are preserved byte-for-byte.** Soft boundary pixels are matted and decontaminated to remove color from the old background; review the cutout and refine its mask for difficult edges.

The generative diffusion model is strictly constrained to generate empty background scenes. The compositor copies the untouched product foreground directly over the generated background, and an automated verification engine checks exact RGB byte equality.

---

## 2. Quick Start Workflow

### Step 1: Create a Project
1. Open the application.
2. Click **+ New Project** in the sidebar.
3. Drag and drop your product photograph (PNG, JPG, or WebP) into the drop zone, or click **Browse Image**.
4. The application analyzes the image and generates a foreground cutout mask automatically.

### Step 2: Review and Refine Mask
1. Inspect the side-by-side preview of your original product and the cutout mask.
2. If edges or reflections need fine-tuning, click **Refine Mask (Brush Editor)**.
3. Use the **Add Foreground (+)** brush to restore product areas, or the **Remove Foreground (-)** brush to erase unwanted background remnants.
4. Adjust brush size and click **OK** to save.

### Step 3: Choose Output Quantity & Style
1. Select output quantity: **1, 10, 50, 100, 500**, or enter a custom integer.
2. Select a background style preset:
   - **Automatic Variety:** Maximizes visual diversity across scenes.
   - **Premium Studio:** Clean commercial studio backdrops with soft bounce lighting.
   - **Minimal / Architectural:** Clean geometric lines, subtle concrete, and neutral plaster.
   - **Lifestyle Interior:** Warm residential and boutique interior atmospheres.
   - **Luxury Podium & Marble:** Honed slate, travertine, and polished marble.
   - **Custom Prompt:** Provide custom scene descriptions.

### Step 4: Generate & Monitor
1. Click **Start Batch Background Generation**.
2. The application automatically navigates to the **Processing Queue**.
3. Watch real-time progress, ETA, and verified sequence logs.
4. Use **Pause**, **Resume**, or **Cancel** at any time. All verified outputs are saved immediately to disk and SQLite, and batches run continuously from start to finish without pausing automatically.

The first generation may need to download the configured Stable Diffusion model. Later runs can use the local cached weights offline.

### Step 5: Inspect Gallery & Export
1. Navigate to **Output Gallery**.
2. Select outputs to inspect high-resolution previews, verification match percentages, and generation metadata.
3. Use **Toggle Source / Output** for instant comparison.
4. Click **Export CSV/JSON Report** to save generation and compliance audits.
5. Click **Open Folder** to view lossless PNG files in Windows Explorer.

