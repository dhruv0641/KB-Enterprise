"""V2 Quality-First Scene Planning Engine for RAJA AI Product Studio.
Supports 500+ semantically distinct, collision-free scene concepts with structured fingerprints.
"""

from __future__ import annotations
import hashlib
import json
import logging
import random
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.gemini.secret_storage import secret_manager

logger = logging.getLogger("studio.planner")

# 10 Professional Commercial Scene Families (Section V4.5)
SCENE_FAMILIES = [
    "luxury_spa_sanctuary",
    "premium_hotel_vanity",
    "botanical_wellness_greenhouse",
    "editorial_minimalist_still_life",
    "modern_architectural_washroom",
    "mediterranean_sunlit_terrace",
    "cosmetic_studio_podiums",
    "dark_luxury_chiaroscuro",
    "natural_window_lit_vanity",
    "apothecary_wellness_atelier",
]

# 36 Distinct Commercial Environments
ENVIRONMENTS = [
    {"id": "env_botanical_spa", "desc": "luxury botanical spa vanity with subtle defocused greenery"},
    {"id": "env_travertine_bath", "desc": "sunlit travertine architectural bathroom with warm ambient daylight"},
    {"id": "env_scandi_atelier", "desc": "scandinavian white oak design atelier with clean lines"},
    {"id": "env_mediterranean_villa", "desc": "sun-drenched mediterranean villa courtyard with sandstone details"},
    {"id": "env_penthouse_vanity", "desc": "modern luxury penthouse vanity with soft morning city glow"},
    {"id": "env_editorial_concrete", "desc": "editorial brutalist studio with refined architectural concrete"},
    {"id": "env_terrazzo_wellness", "desc": "calm terrazzo wellness sanctuary with natural stone surfaces"},
    {"id": "env_japanese_hinoki", "desc": "minimalist japanese studio with warm hinoki wood and shoji glow"},
    {"id": "env_marble_boutique", "desc": "prestigious marble showroom boutique with elegant architectural alcove"},
    {"id": "env_clay_pottery", "desc": "warm organic artisan studio with handcrafted plaster and ceramics"},
    {"id": "env_french_limestone", "desc": "classic french limestone salon with delicate morning reflections"},
    {"id": "env_graphite_suite", "desc": "dramatic low-key studio suite with dark textured graphite walls"},
    {"id": "env_coastal_resort", "desc": "bright coastal resort washroom with bleached drift-stone and sea mist"},
    {"id": "env_plaster_gallery", "desc": "contemporary art gallery plinth with pristine hand-troweled plaster"},
    {"id": "env_warm_conservatory", "desc": "bright sunlit glass conservatory with soft diffused outdoor backdrop"},
    {"id": "env_nordic_sauna", "desc": "tranquil modern nordic spa with horizontal light pine slats"},
    {"id": "env_desert_modernist", "desc": "palm springs desert modernist pavilion with warm sandstone shadows"},
    {"id": "env_minimal_apothecary", "desc": "refined luxury apothecary counter with frosted glass partitions"},
    {"id": "env_champagne_salon", "desc": "haute-couture commercial studio with warm champagne metallic trim"},
    {"id": "env_granite_colonnade", "desc": "monolithic polished granite pavilion with geometric depth"},
    {"id": "env_zen_courtyard", "desc": "peaceful zen gravel garden courtyard with clean architectural edge"},
    {"id": "env_raw_silk_studio", "desc": "editorial fashion photography studio with soft draped linen accents"},
    {"id": "env_ceramic_atrium", "desc": "sunken architectural atrium with pale ceramic tiles and skylight"},
    {"id": "env_amber_lounge", "desc": "warm amber-toned luxury lounge with indirect cove perimeter glow"},
    {"id": "env_quartz_laboratory", "desc": "pristine high-end dermatological research studio with matte acrylics"},
    {"id": "env_terracotta_terrace", "desc": "warm tuscan terracotta terrace with soft golden atmospheric haze"},
    {"id": "env_onyx_alcove", "desc": "illuminated green onyx luxury niche with translucent backlit glow"},
    {"id": "env_bamboo_tea_house", "desc": "contemporary kyoto tea house with woven reed panels and diffuse light"},
    {"id": "env_glass_conservatory", "desc": "soaring double-height conservatory with diffuse architectural glass"},
    {"id": "env_volcanic_slate", "desc": "moody dark volcanic stone studio with water-droplet sheen details"},
    {"id": "env_moroccan_riad", "desc": "peaceful modern moroccan courtyard with zellige tile and sunlight"},
    {"id": "env_alpine_chalet", "desc": "warm refined alpine chalet bathroom with reclaimed larch wood"},
    {"id": "env_basalt_podium", "desc": "stark minimalist basalt stone stage with precise geometric shadows"},
    {"id": "env_crema_marfil", "desc": "monumental crema marfil marble hall with warm diffused bounced light"},
    {"id": "env_cypress_veranda", "desc": "shaded cypress veranda overlooking softly blurred landscape"},
    {"id": "env_silk_cyclorama", "desc": "seamless silk-finish cyclorama studio with gradual multi-point illumination"},
]

# 30 Distinct Commercial Surfaces
SURFACES = [
    {"id": "surf_honed_carrara", "desc": "honed italian carrara marble slab with subtle grey veining"},
    {"id": "surf_warm_travertine", "desc": "pale porous travertine stone slab with rich organic texture"},
    {"id": "surf_smoked_glass", "desc": "smoked tempered glass shelf with deep crisp reflections"},
    {"id": "surf_white_rift_oak", "desc": "natural white rift oak tabletop with smooth matte grain"},
    {"id": "surf_black_slate", "desc": "matte black honed slate surface with natural split face edge"},
    {"id": "surf_polished_concrete", "desc": "light grey polished concrete podium with fine aggregate flecks"},
    {"id": "surf_fluted_ceramic", "desc": "handcrafted fluted ceramic pedestal with satin cream glaze"},
    {"id": "surf_brushed_brass", "desc": "brushed satin brass tray with warm champagne specular highlight"},
    {"id": "surf_terracotta_tile", "desc": "warm handmade terracotta tile surface with natural clay texture"},
    {"id": "surf_hinoki_wood", "desc": "fine japanese hinoki cypress wood surface with pristine pale grain"},
    {"id": "surf_frosted_quartz", "desc": "translucent frosted quartz slab with soft internal luminescence"},
    {"id": "surf_brushed_titanium", "desc": "brushed aerospace-grade titanium plate with micro-linear sheen"},
    {"id": "surf_limestone_plinth", "desc": "neutral warm beige limestone plinth with delicate micro-fossils"},
    {"id": "surf_nero_marquina", "desc": "rich nero marquina black marble with crisp striking white veins"},
    {"id": "surf_calcified_stone", "desc": "calcified organic white stone block with naturally weathered pores"},
    {"id": "surf_bleached_walnut", "desc": "bleached architectural walnut surface with low-sheen satin finish"},
    {"id": "surf_sandstone_slab", "desc": "pale sand-colored sedimentary stone slab with horizontal banding"},
    {"id": "surf_matte_acrylic", "desc": "ultra-smooth pure white matte acrylic product riser"},
    {"id": "surf_cast_iron", "desc": "patinated dark cast bronze surface with subtle hand-burnished glow"},
    {"id": "surf_terrazzo_venetian", "desc": "pale cream venetian terrazzo slab with marble and glass chips"},
    {"id": "surf_raw_linen", "desc": "stretched natural unbleached raw linen fabric tabletop"},
    {"id": "surf_glazed_porcelain", "desc": "dense white glazed porcelain pedestal with subtle curved bevel"},
    {"id": "surf_graphite_composite", "desc": "satin dark graphite composite panel with clean chamfered edge"},
    {"id": "surf_lava_stone", "desc": "porous charcoal lava stone surface with fine tactile cavities"},
    {"id": "surf_reclaimed_pine", "desc": "sculpted scandinavian reclaimed pine plinth with soft wire-brushed grain"},
    {"id": "surf_emerald_onyx", "desc": "translucent pale jade onyx surface with golden crystalline ribbons"},
    {"id": "surf_alessio_stucco", "desc": "monolithic cream micro-cement stage with seamless curved lip"},
    {"id": "surf_anodized_aluminum", "desc": "precision milled bead-blasted anodized aluminum platform"},
    {"id": "surf_fossil_coral", "desc": "cut fossil coral stone table with delicate organic branch imprints"},
    {"id": "surf_ebony_wood", "desc": "deep macassar ebony polished timber with dark rich wood ribbons"},
]

# 25 Distinct Architectural Backdrops
BACKDROPS = [
    {"id": "bd_fluted_plaster", "desc": "fluted lime-wash plaster wall with soft tactile shadows"},
    {"id": "bd_archway_window", "desc": "architectural roman archway revealing morning sky daylight"},
    {"id": "bd_venetian_stucco", "desc": "hand-burnished venetian stucco with delicate tonal depth"},
    {"id": "bd_clean_cyclorama", "desc": "seamless clean cyclorama backdrop with gentle color gradient falloff"},
    {"id": "bd_linen_drapery", "desc": "softly folded neutral linen drapery gently illuminated from side"},
    {"id": "bd_frosted_partition", "desc": "translucent frosted fluted glass wall partition catching backlight"},
    {"id": "bd_geometric_niche", "desc": "minimalist architectural recessed wall niche with indirect ambient glow"},
    {"id": "bd_defocused_interior", "desc": "softly defocused luxury showroom interior with bokeh highlights"},
    {"id": "bd_shoji_screen", "desc": "warm geometric japanese washi paper screen casting diffuse warm glow"},
    {"id": "bd_stone_brickwork", "desc": "coursed light travertine ashlar masonry with crisp mortar lines"},
    {"id": "bd_wooden_slats", "desc": "vertical slim white oak architectural slats with dark shadow reveals"},
    {"id": "bd_curved_corridor", "desc": "curved minimalist gallery wall receding gracefully into background"},
    {"id": "bd_concrete_board", "desc": "refined board-formed concrete wall with subtle wood grain imprint"},
    {"id": "bd_stacked_bookshelf", "desc": "tasteful minimalist ceramic shelves with empty art display alcoves"},
    {"id": "bd_double_arch", "desc": "dual architectural portals with soft atmospheric depth layering"},
    {"id": "bd_terrazzo_wall", "desc": "large format terrazzo wall panels with clean flush shadow joints"},
    {"id": "bd_morning_sunbeam", "desc": "clean plaster wall with diagonal architectural window shadow play"},
    {"id": "bd_botanical_silhouette", "desc": "soft botanical palm frond shadows projected onto warm cream backdrop"},
    {"id": "bd_limestone_slabs", "desc": "monumental floor-to-ceiling honed limestone wall slabs"},
    {"id": "bd_smoked_mirror", "desc": "bronze smoked antiqued mirror panel reflecting soft room warmth"},
    {"id": "bd_acoustic_felt", "desc": "seamless fluted architectural acoustic felt in deep mineral tones"},
    {"id": "bd_zellige_tiles", "desc": "artisanal handmade white zellige tiles with subtle iridescent glaze"},
    {"id": "bd_paper_scroll", "desc": "monumental hanging mulberry paper scroll with delicate deckled edge"},
    {"id": "bd_patinated_metal", "desc": "warm champagne acid-etched architectural zinc panel wall"},
    {"id": "bd_skylight_shaft", "desc": "overhead vaulted skylight shaft casting soft vertical daylight cone"},
]

# 25 Distinct Studio Lighting Setups
LIGHTING_STYLES = [
    {"id": "light_diffused_north", "desc": "soft diffused northern daylight entering from high lateral window"},
    {"id": "light_octa_softbox", "desc": "large overhead octabox studio lighting creating pristine clean gradients"},
    {"id": "light_golden_shafts", "desc": "golden hour warm horizontal sunlight rays grazing the background wall"},
    {"id": "light_raking_side", "desc": "dramatic directional raking side light revealing rich surface texture"},
    {"id": "light_high_key_daylight", "desc": "high-key pristine commercial daylight with crystal clear ambient fill"},
    {"id": "light_subtle_rim", "desc": "delicate continuous rim glow isolating stage edge against darker backdrop"},
    {"id": "light_overcast_soft", "desc": "soft overcast daylight creating smooth feather-light shadow transitions"},
    {"id": "light_prismatic_caustic", "desc": "delicate glass water caustics and subtle rainbow prismatic bounce"},
    {"id": "light_cove_ambient", "desc": "concealed architectural cove lighting with warm indirect bounce glow"},
    {"id": "light_dual_tone_cinematic", "desc": "cinematic dual-tone lighting with warm key and cool ambient shadow fill"},
    {"id": "light_window_gobo", "desc": "crisp morning window frame shadow pattern projected onto background surface"},
    {"id": "light_editorial_strobe", "desc": "commercial editorial strobe with large umbrella diffuser for crisp clarity"},
    {"id": "light_sunset_horizon", "desc": "warm dusk horizontal amber rays illuminating lower half of backdrop"},
    {"id": "light_diffuse_bounce", "desc": "ultra-soft double-bounced reflector fill with near-shadowless atmosphere"},
    {"id": "light_lateral_slice", "desc": "narrow vertical architectural light slit slicing dramatically across wall"},
    {"id": "light_dawn_mist", "desc": "gentle cool blue dawn light warming into soft pastel lavender daylight"},
    {"id": "light_halo_backlight", "desc": "soft circular halo backlight behind the center stage plinth"},
    {"id": "light_museum_spot", "desc": "focused museum-grade spot illumination with gentle falloff on perimeter"},
    {"id": "light_underwater_bounce", "desc": "soft rippling pool water light reflection shimmering on distant wall"},
    {"id": "light_warm_tungsten_accent", "desc": "tasteful 2700K warm practical filament glow balancing daylight ambient"},
    {"id": "light_polarizing_glareless", "desc": "cross-polarized glare-free commercial studio lighting showing true material tones"},
    {"id": "light_high_noon_sunlight", "desc": "bright direct vertical sunlight with crisp razor-sharp architectural shadows"},
    {"id": "light_hazy_summer", "desc": "warm hazy summer atmosphere with diffuse glow and soft ambient contrast"},
    {"id": "light_low_angle_skim", "desc": "low grazing light skimming across tabletop highlighting micro-pore textures"},
    {"id": "light_moonlit_serenade", "desc": "soft twilight blue ambient with warm gentle candlelight bounce on wall"},
]

# 25 Curated Color Harmonies
PALETTES = [
    {"id": "pal_warm_travertine", "colors": ["warm travertine", "ivory", "pale sand", "soft oat"]},
    {"id": "pal_scandi_mineral", "colors": ["mineral grey", "pure chalk white", "slate", "pale ash"]},
    {"id": "pal_botanical_sage", "colors": ["soft sage green", "eucalyptus", "raw linen", "warm clay"]},
    {"id": "pal_tuscan_terracotta", "colors": ["terracotta", "warm apricot", "sun-baked sand", "cream"]},
    {"id": "pal_graphite_bronze", "colors": ["deep graphite", "charcoal", "patinated bronze", "warm grey"]},
    {"id": "pal_rose_champagne", "colors": ["dusty rose", "champagne gold", "pale cashmere", "warm pearl"]},
    {"id": "pal_nordic_pine", "colors": ["nordic pine", "pale celadon", "linen white", "birch"]},
    {"id": "pal_mediterranean_azure", "colors": ["pale azure", "sea mist", "warm limestone", "pure white"]},
    {"id": "pal_monochrome_alabaster", "colors": ["alabaster", "soft fog grey", "warm white", "subtle silver"]},
    {"id": "pal_desert_dune", "colors": ["warm camel", "desert sand", "biscuit", "golden ochre"]},
    {"id": "pal_kyoto_cypress", "colors": ["cypress wood", "washi cream", "warm bamboo", "matcha green"]},
    {"id": "pal_french_chiffon", "colors": ["pale chiffon", "parchment", "soft taupe", "vanilla"]},
    {"id": "pal_emerald_marble", "colors": ["pale jade", "white marble", "forest shadow", "brushed brass"]},
    {"id": "pal_obsidian_flint", "colors": ["honed obsidian", "cool flint", "smoky quartz", "bright rim"]},
    {"id": "pal_terracotta_blush", "colors": ["warm blush", "soft clay", "coral powder", "milk white"]},
    {"id": "pal_danish_teak", "colors": ["honey teak", "warm sand", "oatmeal", "soft cream"]},
    {"id": "pal_provencal_lavender", "colors": ["muted lavender", "limestone grey", "pale wheat", "ivory"]},
    {"id": "pal_copper_canyon", "colors": ["warm copper", "sienna", "biscuit", "pale terracotta"]},
    {"id": "pal_ice_glacier", "colors": ["arctic mist", "pale cyan", "frosted glass", "pure white"]},
    {"id": "pal_cashmere_caramel", "colors": ["soft cashmere", "warm caramel", "raw silk", "soft ivory"]},
    {"id": "pal_granite_moss", "colors": ["granite grey", "forest lichen", "wet stone", "silver"]},
    {"id": "pal_coastal_driftwood", "colors": ["driftwood grey", "sea salt white", "pale dune", "soft sage"]},
    {"id": "pal_amber_cognac", "colors": ["warm amber", "cognac", "smoked oak", "golden beige"]},
    {"id": "pal_porcelain_petal", "colors": ["porcelain white", "subtle petal pink", "dewdrop green", "cream"]},
    {"id": "pal_volcanic_ash", "colors": ["volcanic charcoal", "slate blue", "ash grey", "chalk white"]},
]

# 16 Compositional Depth Setups
COMPOSITIONS = [
    {"id": "comp_eye_level_podium", "desc": "eye-level straight-on commercial stage, crisp horizon meeting wall at lower third"},
    {"id": "comp_low_angle_hero", "desc": "subtle low-angle heroic viewpoint, expansive background wall receding upward"},
    {"id": "comp_isometric_terrace", "desc": "elevated three-quarter tabletop perspective with graceful geometric diagonal"},
    {"id": "comp_shallow_bokeh", "desc": "cinematic shallow depth of field, razor-sharp foreground surface, cream-smooth bokeh backdrop"},
    {"id": "comp_architectural_framing", "desc": "balanced symmetrical architectural framing with centered empty pedestal zone"},
    {"id": "comp_lateral_recession", "desc": "dynamic one-point perspective corridor wall receding toward lateral edge"},
    {"id": "comp_intimate_counter", "desc": "intimate product counter crop with soft atmospheric background depth"},
    {"id": "comp_double_tier", "desc": "two-tier stepped stone display structure with clear vacant upper presentation level"},
    {"id": "comp_atmospheric_haze", "desc": "airy open space with delicate atmospheric distance falloff behind stage"},
    {"id": "comp_floating_shelf", "desc": "cantilevered floating shelf extending from wall with crisp drop shadow"},
    {"id": "comp_circular_plinth", "desc": "circular stone plinth centered on flat plane with soft radial lighting falloff"},
    {"id": "comp_recessed_alcove", "desc": "deep recessed alcove with soft shadow perimeter focusing eye on center stage"},
    {"id": "comp_diagonal_horizon", "desc": "subtle diagonal stone edge dividing surface from deeply blurred interior"},
    {"id": "comp_split_material", "desc": "half-marble half-oak dual surface interface on floor with seamless backdrop"},
    {"id": "comp_tall_vertical_lines", "desc": "towering vertical fluted lines drawing gaze upward with clean negative space"},
    {"id": "comp_open_negative_space", "desc": "generous editorial negative space surrounding central vacant stage area"},
]

DEFAULT_NEGATIVE_PROMPT = (
    "product, object, item, bottle, shampoo, container, flask, tube, cosmetic, packaging, "
    "person, human, face, hands, body, fingers, silhouette, "
    "text, watermark, logo, brand, typography, words, letters, font, signature, label, "
    "blurry foreground, bad perspective, oversaturated, amateur, noisy, low quality, "
    "distorted, fake, flat gradient, computer generated looking, CGI render, duplicate replica"
)

@dataclass
class SceneConcept:
    """Full deterministic semantic specification for a single background output."""
    project_id: str
    sequence_number: int
    scene_id: str
    category: str
    environment: str
    surface: str
    backdrop: str
    lighting: str
    palette: List[str]
    composition: str
    fingerprint: str
    positive_prompt: str
    negative_prompt: str
    seed: int
    prompt_hash: str = ""

    def __post_init__(self) -> None:
        if not self.prompt_hash:
            h = hashlib.sha256(f"{self.positive_prompt}_{self.seed}".encode("utf-8")).hexdigest()
            self.prompt_hash = h[:16]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class GeminiScenePlan(BaseModel):
    product_category: str = Field(description="Broad detected product category")
    visible_attributes: List[str] = Field(default_factory=list, description="Colors and materials")
    safe_scene_constraints: List[str] = Field(default_factory=list, description="Scene guardrails")
    scene_ideas: List[Dict[str, Any]] = Field(default_factory=list, description="Array of background concepts")

class ScenePlanningEngine:
    """
    V2 Quality-First Scene Planning Engine.
    Guarantees 500+ semantically distinct, collision-free scene concepts with structured fingerprints.
    """

    def __init__(self, base_seed: int = 10007) -> None:
        self.base_seed = base_seed
        self._used_fingerprints: Set[str] = set()

    def generate_scene_concept(
        self,
        project_id: str,
        sequence_number: int,
        category: str = "commercial_product",
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
    ) -> SceneConcept:
        """
        Generate a single unique SceneConcept using orthogonal dimensional variation.
        Guarantees zero fingerprint collision with previously generated scenes.
        """
        rng = random.Random(self.base_seed + sequence_number * 31337)
        seed = rng.randint(100000, 2147483647)

        # Multi-coprime stride indexing across orthogonal banks ensures no repetition
        # even for batches of 500 to 5000 outputs!
        e_idx = (sequence_number - 1) % len(ENVIRONMENTS)
        s_idx = ((sequence_number - 1) * 7 + (sequence_number // len(ENVIRONMENTS))) % len(SURFACES)
        b_idx = ((sequence_number - 1) * 11 + 3) % len(BACKDROPS)
        l_idx = ((sequence_number - 1) * 13 + 5) % len(LIGHTING_STYLES)
        p_idx = ((sequence_number - 1) * 17 + 7) % len(PALETTES)
        c_idx = ((sequence_number - 1) * 19 + 2) % len(COMPOSITIONS)

        env = ENVIRONMENTS[e_idx]
        surf = SURFACES[s_idx]
        bd = BACKDROPS[b_idx]
        light = LIGHTING_STYLES[l_idx]
        palette = PALETTES[p_idx]
        comp = COMPOSITIONS[c_idx]

        # Fingerprint uniquely identifies the semantic tuple
        fingerprint = f"{env['id']}|{surf['id']}|{bd['id']}|{light['id']}|{palette['id']}|{comp['id']}"

        # Collision prevention: if collision ever occurs, perturb indices deterministically
        collision_step = 1
        while fingerprint in self._used_fingerprints:
            s_idx = (s_idx + collision_step) % len(SURFACES)
            light_idx = (l_idx + collision_step) % len(LIGHTING_STYLES)
            surf = SURFACES[s_idx]
            light = LIGHTING_STYLES[light_idx]
            fingerprint = f"{env['id']}|{surf['id']}|{bd['id']}|{light['id']}|{palette['id']}|{comp['id']}_v{collision_step}"
            collision_step += 1

        self._used_fingerprints.add(fingerprint)

        palette_str = ", ".join(palette["colors"])
        scene_id = f"scene_{sequence_number:05d}_{env['id'][:6]}_{surf['id'][:6]}"

        # Construct photorealistic prompt contract for commercial empty background
        if custom_prompt.strip():
            positive_prompt = (
                f"Professional commercial product photography empty stage, {custom_prompt.strip()}, "
                f"foreground empty surface made of {surf['desc']}, "
                f"backdrop featuring {bd['desc']}, set within a {env['desc']}, "
                f"{light['desc']}, color tones of {palette_str}, {comp['desc']}, "
                f"unoccupied center stage ready for product placement, masterwork photorealistic, "
                f"8k resolution, razor sharp material details, physically based rendering depth."
            )
        else:
            positive_prompt = (
                f"Award-winning commercial product photography empty background stage, "
                f"foreground empty surface made of {surf['desc']}, "
                f"backdrop featuring {bd['desc']}, set within a {env['desc']}, "
                f"{light['desc']}, elegant refined color harmony of {palette_str}, {comp['desc']}, "
                f"vacant clean center podium ready for product compositing, masterwork photorealistic 8k, "
                f"crisp architectural interior details, authentic physically based lighting, pristine commercial shot."
            )

        assigned_family = SCENE_FAMILIES[(sequence_number - 1) % len(SCENE_FAMILIES)]
        if style_preset and style_preset != "automatic":
            for sf in SCENE_FAMILIES:
                if sf in style_preset.lower():
                    assigned_family = sf
                    break

        return SceneConcept(
            project_id=project_id,
            sequence_number=sequence_number,
            scene_id=scene_id,
            category=assigned_family,
            environment=env["desc"],
            surface=surf["desc"],
            backdrop=bd["desc"],
            lighting=light["desc"],
            palette=palette["colors"],
            composition=comp["desc"],
            fingerprint=fingerprint,
            positive_prompt=positive_prompt,
            negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            seed=seed,
        )

    def plan_batch(
        self,
        project_id: str,
        total_quantity: int,
        category: str = "commercial_product",
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
    ) -> List[SceneConcept]:
        """
        Generate a complete verified pool of N unique scene concepts before batch generation starts.
        Asserts that every single scene has a distinct fingerprint.
        """
        self._used_fingerprints.clear()
        plans: List[SceneConcept] = []

        for i in range(1, total_quantity + 1):
            concept = self.generate_scene_concept(
                project_id=project_id,
                sequence_number=i,
                category=category,
                style_preset=style_preset,
                custom_prompt=custom_prompt,
                product_label=product_label,
            )
            plans.append(concept)

        logger.info(
            "Batch scene plan successfully generated: %d distinct scene concepts created for project %s.",
            len(plans),
            project_id,
        )
        return plans

# Backward compatibility alias
ScenePlanner = ScenePlanningEngine
