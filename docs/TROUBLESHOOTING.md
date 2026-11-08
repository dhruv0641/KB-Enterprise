# TROUBLESHOOTING & FAQ

## 1. CUDA Out of Memory (OOM) Errors
- **Symptom:** Diffusion generation fails with `CUDA out of memory`.
- **Cause:** 4GB VRAM GPU memory saturated by multiple allocations or oversized resolution.
- **Solution:**
  1. Open **Settings** in the left sidebar.
  2. Ensure **Low-VRAM Offload Mode** is enabled (checked).
  3. Close GPU-intensive applications (such as 3D games or video editing software).
  4. Ensure output resolution is set to default 768x768 or 512x512 canvas.

## 2. Incomplete or Jagged Product Cutout
- **Symptom:** Cutout has rough edges or missed parts of the product.
- **Solution:**
  1. Open **New Project**.
  2. Click **Refine Mask (Brush Editor)** before starting generation.
  3. Use the **Add Foreground (+)** brush with appropriate brush size to fill missed areas.
  4. Use the **Remove Foreground (-)** brush to erase unwanted background remnants.

## 3. Gemini API Rate Limits or Network Disconnection
- **Symptom:** Gemini errors or HTTP 429 quota exhaustion.
- **Solution:**
  - Product Background Studio includes an automated offline fallback scene planner. If the Gemini API key is missing, network is disconnected, or API quota is reached, the studio automatically switches to the built-in deterministic variety planner without stopping the batch.

## 4. Resuming an Interrupted Batch
- **Symptom:** Computer was shut down, or application was closed during a 500-image job.
- **Solution:**
  1. Reopen Product Background Studio.
  2. Navigate to **Projects**.
  3. Select your project and click **Resume**.
  4. The job engine reads the SQLite checkpoint, validates completed images on disk, and resumes from the exact next uncompleted sequence.

