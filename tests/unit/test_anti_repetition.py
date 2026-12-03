"""Regression tests verifying non-hardcoded randomization, settings_json parsing,
CLIP prompt ordering, Gemini integration fallback, and cross-project uniqueness.
"""

from __future__ import annotations
import io
import json
from pathlib import Path
from unittest.mock import MagicMock
import numpy as np
from PIL import Image

from app.core.config import settings
from app.core.paths import PathManager
from app.services.gemini.prompt_planner import ScenePlanningEngine
from app.services.generation.diffusion_generator import (
    LocalDiffusersGenerator,
    ProceduralBackgroundGenerator,
)
from app.services.image_service import save_image_atomically
from app.services.job_service import JobEngine
from app.services.project_service import ProjectService
from app.services.uniqueness.uniqueness_manager import UniquenessManager, compute_phash_numpy
from app.storage.database import Database


def test_default_planner_is_truly_randomized_across_runs():
    """Two separate ScenePlanningEngine() runs with identical inputs must NOT replay."""
    p1 = ScenePlanningEngine().plan_batch(project_id="same_project", total_quantity=10)
    p2 = ScenePlanningEngine().plan_batch(project_id="same_project", total_quantity=10)

    seeds1 = [c.seed for c in p1]
    seeds2 = [c.seed for c in p2]
    fps1 = [c.fingerprint for c in p1]
    fps2 = [c.fingerprint for c in p2]

    assert seeds1 != seeds2
    assert fps1 != fps2
    assert len(set(fps1 + fps2)) == 20


def test_no_25_step_lockstep_or_consecutive_repeats():
    """Verify 100 generated scenes have 100 unique fingerprints, no 25-step lockstep,
    and no back-to-back backdrop/surface repeats.
    """
    planner = ScenePlanningEngine()
    plans = planner.plan_batch(project_id="lockstep_check", total_quantity=100)

    assert len({c.fingerprint for c in plans}) == 100
    assert len({c.prompt_hash for c in plans}) == 100
    assert len({c.seed for c in plans}) == 100

    # Previously BACKDROPS, LIGHTING_STYLES, PALETTES all had length 25 -> exact lockstep at +25
    for idx in range(75):
        triplet_a = (plans[idx].backdrop, plans[idx].lighting, tuple(plans[idx].palette))
        triplet_b = (plans[idx + 25].backdrop, plans[idx + 25].lighting, tuple(plans[idx + 25].palette))
        assert triplet_a != triplet_b

    # Consecutive outputs should vary backdrop & surface
    for idx in range(len(plans) - 1):
        assert plans[idx].backdrop != plans[idx + 1].backdrop
        assert plans[idx].surface != plans[idx + 1].surface


def test_planner_respects_loaded_global_history():
    """Fingerprints and prompt hashes from prior batches must never be repeated."""
    first = ScenePlanningEngine().plan_batch(project_id="hist_a", total_quantity=20)
    history = [
        {"scene_fingerprint": c.fingerprint, "prompt_hash": c.prompt_hash}
        for c in first
    ]

    planner_b = ScenePlanningEngine()
    planner_b.load_used_history(history)
    second = planner_b.plan_batch(project_id="hist_b", total_quantity=20)

    first_fps = {c.fingerprint for c in first}
    second_fps = {c.fingerprint for c in second}
    assert first_fps.isdisjoint(second_fps)


def test_diffusion_prompt_puts_unique_scene_before_clip_limit():
    """Ensure unique scene content comes first and concise spatial hint is appended."""
    planner = ScenePlanningEngine()
    concept = planner.generate_scene_concept(
        project_id="clip_test",
        sequence_number=1,
        custom_prompt="sunlit travertine courtyard with linen shade",
    )
    assert concept.positive_prompt.startswith("sunlit travertine courtyard with linen shade")
    assert len(concept.positive_prompt.split()) <= 65

    # Simulate LocalDiffusersGenerator prompt assembly with mocked pipe
    gen = LocalDiffusersGenerator()
    captured = {}

    def fake_pipe(**kwargs):
        captured["prompt"] = kwargs["prompt"]
        out = MagicMock()
        out.images = [Image.new("RGB", (64, 64), color=(180, 175, 170))]
        return out

    gen.pipe = fake_pipe
    gen.device = "cpu"
    comp = MagicMock()
    comp.horizon_y = 250
    comp.bottom_contact_y = 430

    gen.generate_background(
        prompt=concept.positive_prompt,
        negative_prompt=concept.negative_prompt,
        seed=123456,
        width=512,
        height=512,
        composition=comp,
    )
    assert captured["prompt"].startswith("sunlit travertine courtyard with linen shade")


def test_job_engine_parses_settings_json_and_prevents_cross_project_repeats(tmp_path: Path, monkeypatch):
    """JobEngine must read settings_json from SQLite and produce unique scenes across projects."""
    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)
    proj_svc = ProjectService(path_manager=test_paths)

    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)

    # Create synthetic source image
    w, h = 160, 160
    src_arr = np.full((h, w, 3), 235, dtype=np.uint8)
    src_arr[40:120, 50:110] = [190, 65, 45]
    src_path = tmp_path / "prod.png"
    Image.fromarray(src_arr).save(src_path)

    mask_arr = np.zeros((h, w), dtype=np.uint8)
    mask_arr[40:120, 50:110] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    # Project 1 with custom_prompt & style_preset stored in SQLite settings_json
    p1 = proj_svc.create_project(
        name="Run_One",
        source_image_path=src_path,
        requested_quantity=3,
        custom_settings={
            "style_preset": "🏛️ Luxury Marble Podium (Clean Commercial)",
            "custom_prompt": "alpine limestone balcony terrace",
        },
    )
    mask_img.save(p1.mask_path)

    engine1 = JobEngine(generator=ProceduralBackgroundGenerator())
    res1 = engine1.run_job(project_id=p1.id)
    assert res1["status"] == "completed"
    assert res1["completed"] == 3

    # Verify settings_json custom_prompt actually reached the sidecars
    p1_sidecar = json.loads((p1.outputs_dir / "product_000001.json").read_text(encoding="utf-8"))
    assert "alpine limestone balcony terrace" in p1_sidecar["scene_plan"]["positive_prompt"]

    # Project 2 with the exact same source & settings
    p2 = proj_svc.create_project(
        name="Run_Two",
        source_image_path=src_path,
        requested_quantity=3,
        custom_settings={
            "style_preset": "🏛️ Luxury Marble Podium (Clean Commercial)",
            "custom_prompt": "alpine limestone balcony terrace",
        },
    )
    mask_img.save(p2.mask_path)

    engine2 = JobEngine(generator=ProceduralBackgroundGenerator())
    res2 = engine2.run_job(project_id=p2.id)
    assert res2["status"] == "completed"
    assert res2["completed"] == 3

    out1 = test_db.list_outputs_for_project(p1.id)
    out2 = test_db.list_outputs_for_project(p2.id)

    shas_1 = {r["background_sha256"] for r in out1}
    shas_2 = {r["background_sha256"] for r in out2}
    fps_1 = {r["scene_fingerprint"] for r in out1}
    fps_2 = {r["scene_fingerprint"] for r in out2}
    seeds_1 = {r["seed"] for r in out1}
    seeds_2 = {r["seed"] for r in out2}

    assert len(shas_1) == 3 and len(shas_2) == 3
    assert shas_1.isdisjoint(shas_2)
    assert fps_1.isdisjoint(fps_2)
    assert seeds_1.isdisjoint(seeds_2)


def test_uniqueness_rejects_prompt_hash_and_color_layout_clones():
    """UniquenessManager must reject identical prompt_hash and near-identical color+layout."""
    mgr = UniquenessManager(exact_check=True, phash_threshold=8, dhash_threshold=2)

    arr1 = np.zeros((64, 64, 3), dtype=np.uint8)
    arr1[:32, :, :] = [210, 190, 165]
    arr1[32:, :, :] = [145, 130, 115]
    img1 = Image.fromarray(arr1)
    h1 = compute_phash_numpy(img1)

    mgr.record_accepted(
        sequence_number=1,
        sha256="sha_1",
        phash=h1,
        dhash="0000000000000000",
        prompt_hash="prompt_abc",
        scene_fingerprint="fp_1",
        candidate_bg=img1,
    )

    # Same prompt_hash must be rejected even for different image bytes
    arr_diff = np.full((64, 64, 3), 90, dtype=np.uint8)
    res_prompt = mgr.check_candidate(Image.fromarray(arr_diff), candidate_sha256="sha_2", prompt_hash="prompt_abc")
    assert res_prompt.is_unique is False
    assert "prompt" in res_prompt.rejection_reason.lower()

    # Near-identical color + layout must be rejected
    arr_clone = arr1.copy()
    arr_clone[0:4, 0:4] = [200, 180, 155]
    res_clone = mgr.check_candidate(Image.fromarray(arr_clone), candidate_sha256="sha_3")
    assert res_clone.is_unique is False


def test_gemini_scene_planning_integration_and_sanitization(monkeypatch):
    """When gemini_enabled=True with key present, Gemini response is parsed and sanitized."""
    import app.services.gemini.prompt_planner as pp_mod

    monkeypatch.setattr(settings, "gemini_enabled", True)
    monkeypatch.setattr(pp_mod.secret_manager, "get_gemini_api_key", lambda: "AIzaDummyTestKey")

    mock_response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "scene_ideas": [
                                    {
                                        "category": "coastal_terrace",
                                        "environment": "sunlit coastal cliffside villa with bottle",
                                        "surface": "weathered travertine stone slab",
                                        "backdrop": "softly blurred Aegean sea horizon",
                                        "lighting": "crisp morning sunlight from right",
                                        "palette": ["sea mist", "ivory", "pale sand", "azure"],
                                        "composition": "85mm shallow bokeh eye-level",
                                    }
                                ]
                            })
                        }
                    ]
                }
            }
        ]
    }

    fake_resp = MagicMock()
    fake_resp.read.return_value = json.dumps(mock_response).encode("utf-8")
    fake_ctx = MagicMock()
    fake_ctx.__enter__.return_value = fake_resp
    fake_ctx.__exit__.return_value = False
    monkeypatch.setattr(pp_mod.urllib.request, "urlopen", lambda req, timeout=20.0: fake_ctx)

    planner = ScenePlanningEngine()
    plans = planner.plan_batch(project_id="gem_test", total_quantity=1)
    assert len(plans) == 1
    assert "bottle" not in plans[0].positive_prompt.lower()
    assert "weathered travertine stone slab" in plans[0].positive_prompt

