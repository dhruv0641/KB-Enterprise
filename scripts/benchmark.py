"""Hardware benchmark and capability detection script for Product Background Studio."""

import json
import sys
import time
from pathlib import Path

def run_benchmark():
    results = {
        "python_version": sys.version,
        "platform": sys.platform,
        "cuda_available": False,
        "device_name": "CPU",
        "vram_gb": 0.0,
        "recommended_mode": "low_vram",
        "alloc_time_sec": 0.0,
    }

    try:
        import torch
        results["torch_version"] = torch.__version__
        cuda_avail = torch.cuda.is_available()
        results["cuda_available"] = cuda_avail

        if cuda_avail:
            device_name = torch.cuda.get_device_name(0)
            vram_bytes = torch.cuda.get_device_properties(0).total_memory
            vram_gb = round(vram_bytes / (1024 ** 3), 2)
            results["device_name"] = device_name
            results["vram_gb"] = vram_gb

            # Recommend profile based on VRAM
            if vram_gb <= 4.5:
                results["recommended_mode"] = "low_vram"  # Offload, sliced attention, fp16
            elif vram_gb <= 8.5:
                results["recommended_mode"] = "medium_vram"
            else:
                results["recommended_mode"] = "high_vram"

            # Benchmark tensor allocation
            t0 = time.perf_counter()
            x = torch.randn((1024, 1024), device="cuda", dtype=torch.float16)
            _ = torch.matmul(x, x)
            torch.cuda.synchronize()
            results["alloc_time_sec"] = round(time.perf_counter() - t0, 4)
            del x
            torch.cuda.empty_cache()
        else:
            results["recommended_mode"] = "cpu_fallback"

    except Exception as e:
        results["error"] = str(e)

    print(json.dumps(results, indent=2))
    return results

if __name__ == "__main__":
    run_benchmark()

