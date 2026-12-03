"""Tests verifying background placement accuracy, fast candidate early-stop, and zero consecutive repeats."""

from __future__ import annotations
from pathlib import Path
import numpy as np
from PIL import Image

from app.core.config import settings
from app.core.paths import PathManager
from app.services.compositing.compositor import Compositor
from app.services.gemini.prompt_planner import ScenePlanningEngine, PALETTE_MOOD_GROUPS
from app.services.generation.diffusion_generator import BackgroundGenerator, ProceduralBackgroundGenerator
from app.services.image.composition_analyzer import CompositionAnalyzer
from app.services.job_service import JobEngine
from app.services.project_service import ProjectService
from app.services.uniqueness.uniqueness_manager import UniquenessManager, compute_phash_numpy
from app.services.verification.preservation_verifier import PreservationVerifier
from app.services.verification.quality_gate_engine import QualityGateEngine
from app.storage.database import Database


def test_upright_product_locks_eye_level_perspective_and_prompt():
    img = Image.new("RGB", (400, 400), color=(255, 255, 255))
    mask_arr = np.zeros((400, 400), dtype=np.uint8)
    mask_arr[40:340, 140:260] = 255  # Tall upright bottle (aspect = 0.40)
    mask = Image.fromarray(mask_arr, mode="L")

    comp = CompositionAnalyzer.analyze(img, mask)
    assert comp.perspective_estimate == "tabletop_eye_level"

    planner = ScenePlanningEngine()
    concepts = planner.plan_batch(
        project_id="upright_test",
        total_quantity=6,
        style_preset="automatic",
        composition=comp,
    )
    assert len(concepts) == 6
    for c in concepts:
        prompt_l = c.positive_prompt.lower()
        assert "top-down" not in prompt_l
        assert "elevated three-quarter" not in prompt_l
        assert "floating shelf" not in prompt_l
        assert "top-down view" in c.negative_prompt.lower()


def test_grounded_contact_shadow_preserves_opaque_rgb_and_darkens_only_base():
    w, h = 240, 240
    src_arr = np.full((h, w, 3), 245, dtype=np.uint8)
    src_arr[40:180, 85:155] = [210, 95, 50]
    src_img = Image.fromarray(src_arr, mode="RGB")

    mask_arr = np.zeros((h, w), dtype=np.uint8)
    mask_arr[40:180, 85:155] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    bg_arr = np.full((h, w, 3), 200, dtype=np.uint8)
    bg_img = Image.fromarray(bg_arr, mode="RGB")

    comp = Compositor(strict_mode=True)
    out = comp.composite(
        src_img,
        mask_img,
        bg_img,
        apply_shadow=True,
        lighting_hint="softbox from left",
    )

    verif = PreservationVerifier(strict_tolerance=0).verify(src_img, mask_img, out)
    assert verif.passed is True
    assert verif.opaque_match_percentage == 100.0

    out_arr = np.array(out)
    # Directly underneath the bottle base should receive contact darkening
    assert int(out_arr[183, 120, 0]) < 185
    # Near the top cap on the background should stay untouched (no full-silhouette halo)
    assert int(out_arr[42, 70, 0]) == 200


def test_cross_session_restart_never_repeats_last_photo_traits(tmp_path: Path, monkeypatch):
    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)
    proj_svc = ProjectService(path_manager=test_paths)

    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)
    monkeypatch.setattr(settings, "quality_mode", "standard")
    monkeypatch.setattr(settings, "candidates_per_output", 2)

    w, h = 160, 160
    src_arr = np.full((h, w, 3), 235, dtype=np.uint8)
    src_arr[30:130, 50:110] = [190, 65, 45]
    src_path = tmp_path / "bottle.png"
    Image.fromarray(src_arr).save(src_path)

    mask_arr = np.zeros((h, w), dtype=np.uint8)
    mask_arr[30:130, 50:110] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    # Run Session 1 with fresh engine
    p1 = proj_svc.create_project("Session1", src_path, requested_quantity=3, custom_settings={"style_preset": "automatic"})
    mask_img.save(p1.mask_path)
    res1 = JobEngine(generator=ProceduralBackgroundGenerator()).run_job(project_id=p1.id)
    assert res1["completed"] == 3

    last_out_p1 = (p1.outputs_dir / "product_000003.json")
    import json
    last_plan = json.loads(last_out_p1.read_text(encoding="utf-8"))["scene_plan"]
    last_domain = last_plan["fingerprint"].split("|")[0]
    last_pal = last_plan["fingerprint"].split("|")[1].split("+")[0]
    last_mood = PALETTE_MOOD_GROUPS.get(last_pal, last_pal)

    # Simulate fresh app restart: brand new JobEngine + ScenePlanningEngine reading SQLite
    p2 = proj_svc.create_project("Session2", src_path, requested_quantity=2, custom_settings={"style_preset": "automatic"})
    mask_img.save(p2.mask_path)
    res2 = JobEngine(generator=ProceduralBackgroundGenerator()).run_job(project_id=p2.id)
    assert res2["completed"] == 2

    first_out_p2 = json.loads((p2.outputs_dir / "product_000001.json").read_text(encoding="utf-8"))["scene_plan"]
    first_domain = first_out_p2["fingerprint"].split("|")[0]
    first_pal = first_out_p2["fingerprint"].split("|")[1].split("+")[0]
    first_mood = PALETTE_MOOD_GROUPS.get(first_pal, first_pal)

    assert first_domain != last_domain
    assert first_mood != last_mood
    assert first_out_p2["backdrop"] != last_plan["backdrop"]


def test_crisp_architectural_edges_pass_artifact_gate():
    # Sharp two-tone sunlit podium geometry should not fail as digital noise
    w, h = 256, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    # Wall above podium with crisp diagonal shadow beam (legitimate > 50 step edge)
    wall = (yy < 175)
    beam = ((xx + yy * 0.4) > 150) & ((xx + yy * 0.4) < 230)
    arr[wall] = [195, 188, 178]
    arr[wall & beam] = [130, 120, 110]
    arr[~wall] = [235, 226, 212]
    # Add natural micro film variation
    rng = np.random.default_rng(7)
    noise = rng.integers(-6, 7, size=(h, w, 3), dtype=np.int16)
    arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)

    report = QualityGateEngine(min_overall_score=88.0, min_artifact_score=90.0).evaluate_candidate(img, w, h)
    assert report.passed, f"Clean architectural podium rejected unexpectedly: {report.all_rejection_reasons}"


def test_uniqueness_blocks_near_color_clones_of_recent_backgrounds():
    uniq = UniquenessManager(exact_check=True, phash_threshold=12, dhash_threshold=4)
    rng = np.random.default_rng(11)
    bg1 = Image.fromarray(np.clip(np.full((128, 128, 3), 180) + rng.integers(-10, 11, (128, 128, 3)), 0, 255).astype(np.uint8))
    bg_similar_palette = Image.fromarray(np.clip(np.full((128, 128, 3), 178) + rng.integers(-10, 11, (128, 128, 3)), 0, 255).astype(np.uint8))

    uniq.record_accepted(1, "sha_1", compute_phash_numpy(bg1), dhash="0123456789abcdef", candidate_bg=bg1)
    res = uniq.check_candidate(bg_similar_palette, candidate_sha256="sha_2")
    assert res.is_unique is False


def test_job_engine_early_stops_after_two_viable_candidates(tmp_path: Path, monkeypatch):
    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)
    proj_svc = ProjectService(path_manager=test_paths)

    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)
    monkeypatch.setattr(settings, "quality_mode", "maximum_quality")
    monkeypatch.setattr(settings, "candidates_per_output", 4)

    class CountingGenerator(BackgroundGenerator):
        def __init__(self):
            self.calls = 0
            self._inner = ProceduralBackgroundGenerator()

        def generate_background(self, prompt, negative_prompt, seed, width=768, height=768, num_inference_steps=25, guidance_scale=7.5, concept=None, composition=None):
            self.calls += 1
            return self._inner.generate_background(prompt, negative_prompt, seed, width, height, num_inference_steps, guidance_scale, concept, composition)

    src_arr = np.full((140, 140, 3), 235, dtype=np.uint8)
    src_arr[30:110, 45:95] = [195, 70, 45]
    src_path = tmp_path / "p.png"
    Image.fromarray(src_arr).save(src_path)
    mask_arr = np.zeros((140, 140), dtype=np.uint8)
    mask_arr[30:110, 45:95] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    proj = proj_svc.create_project("EarlyStop", src_path, requested_quantity=1)
    mask_img.save(proj.mask_path)

    gen = CountingGenerator()
    res = JobEngine(generator=gen).run_job(project_id=proj.id)
    assert res["completed"] == 1
    assert gen.calls == 2


def test_batch_over_five_completes_without_auto_pause(tmp_path: Path, monkeypatch):
    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)
    proj_svc = ProjectService(path_manager=test_paths)

    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)
    monkeypatch.setattr(settings, "quality_mode", "standard")
    monkeypatch.setattr(settings, "first_review_checkpoint", 5)

    src_arr = np.full((140, 140, 3), 235, dtype=np.uint8)
    src_arr[30:110, 45:95] = [195, 70, 45]
    src_path = tmp_path / "p.png"
    Image.fromarray(src_arr).save(src_path)
    mask_arr = np.zeros((140, 140), dtype=np.uint8)
    mask_arr[30:110, 45:95] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    proj = proj_svc.create_project("ContinuousBatch", src_path, requested_quantity=7)
    mask_img.save(proj.mask_path)

    res = JobEngine(generator=ProceduralBackgroundGenerator()).run_job(project_id=proj.id)
    assert res["status"] == "completed"
    assert res["completed"] == 7
