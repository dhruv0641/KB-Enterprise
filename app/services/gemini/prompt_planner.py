"""Dynamic Randomized Scene Planning Engine for RAJA AI Product Studio.
Eliminates deterministic replay and fixed-period cycling by combining OS-entropy
randomization, combinatorial multi-layer scene synthesis, optional Gemini AI
creative direction, consecutive anti-repetition guards, and global DB history checks.
"""

from __future__ import annotations
import hashlib
import json
import logging
import random
import re
import secrets
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.gemini.secret_storage import secret_manager

logger = logging.getLogger("studio.planner")

# Scene families retained for sidecar taxonomy & compatibility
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

# Combinatorial scene building blocks (open-ended, non-lockstep sampling)
SCENE_DOMAINS: Dict[str, List[Dict[str, Any]]] = {
    "spa_sanctuary": [
        {"env": "quiet botanical spa room", "backdrops": ["steamed frosted glass wall", "fluted limestone alcove", "curved travertine wall", "wet slate shower niche"], "family": "luxury_spa_sanctuary"},
        {"env": "tranquil Nordic timber sauna lounge", "backdrops": ["horizontal pale pine slats", "smoked cedar wall paneling", "frosted skylight window", "dark volcanic stone wall"], "family": "luxury_spa_sanctuary"},
        {"env": "serene Japanese hinoki bathhouse", "backdrops": ["translucent shoji screen", "charred cedar shousugiban wall", "raw river stone alcove", "warm plaster partition"], "family": "apothecary_wellness_atelier"},
    ],
    "mediterranean_sunlit": [
        {"env": "sun-drenched Mediterranean stone courtyard", "backdrops": ["arched limewashed doorway", "weathered terracotta plaster wall", "sunlit pergola shadow wall", "open sky stucco terrace"], "family": "mediterranean_sunlit_terrace"},
        {"env": "coastal seaside villa veranda", "backdrops": ["softly blurred horizon sea mist", "whitewashed stone balustrade", "bleached driftwood shutters", "open sunlit archway"], "family": "mediterranean_sunlit_terrace"},
        {"env": "Moroccan riad sunlit patio", "backdrops": ["iridescent white zellige tile wall", "carved plaster arch recess", "warm adobe clay wall", "dappled courtyard palm shadow"], "family": "mediterranean_sunlit_terrace"},
    ],
    "editorial_studio": [
        {"env": "high-fashion commercial photo studio", "backdrops": ["seamless curved cyclorama wall", "draped sheer linen curtains", "sculptural pleated plaster wall", "graduated studio paper backdrop"], "family": "editorial_minimalist_still_life"},
        {"env": "contemporary art gallery plinth room", "backdrops": ["hand-troweled gallery plaster", "tall minimalist column recess", "curved corridor wall", "recessed shadow-gap wall"], "family": "editorial_minimalist_still_life"},
        {"env": "dramatic low-key chiaroscuro studio", "backdrops": ["deep matte charcoal backdrop", "smoked bronze mirror panel", "dark ribbed acoustic felt wall", "moody obsidian textured wall"], "family": "dark_luxury_chiaroscuro"},
    ],
    "architectural_modern": [
        {"env": "brutalist architectural concrete pavilion", "backdrops": ["board-formed concrete wall", "monolithic granite colonnade", "geometric stepped wall niche", "tall vertical architectural louvers"], "family": "modern_architectural_washroom"},
        {"env": "modern penthouse showroom suite", "backdrops": ["floor-to-ceiling sheer window view", "honed limestone slab wall", "brushed bronze architectural trim", "softly defocused city skylight"], "family": "premium_hotel_vanity"},
        {"env": "desert modernist Palm Springs patio", "backdrops": ["breeze-block geometric shadow wall", "warm sandstone facade", "cantilevered shade overhang", "clear desert horizon haze"], "family": "modern_architectural_washroom"},
    ],
    "organic_botanical": [
        {"env": "glass botanical conservatory", "backdrops": ["diffused conservatory glass panes", "softly blurred tropical greenery", "misty greenhouse glasshouse", "sunlit fern shadow backdrop"], "family": "botanical_wellness_greenhouse"},
        {"env": "artisan pottery and clay workshop", "backdrops": ["raw limewash mud plaster", "minimal empty ceramic alcoves", "textured parchment wall", "warm terracotta clay wall"], "family": "apothecary_wellness_atelier"},
        {"env": "shaded garden stone terrace", "backdrops": ["dappled olive branch shadows", "mossy garden stone wall", "softly blurred wildflower meadow", "weathered limestone garden arch"], "family": "natural_window_lit_vanity"},
    ],
    "luxury_podium": [
        {"env": "haute-couture beauty showroom", "backdrops": ["champagne patinated metal wall", "translucent backlit onyx niche", "fluted cream plaster columns", "velvet-matte tonal studio wall"], "family": "cosmetic_studio_podiums"},
        {"env": "marble boutique display alcove", "backdrops": ["bookmatched pale marble wall", "dual-portal architectural arch", "indirect cove-lit recess", "satin smoked glass partition"], "family": "premium_hotel_vanity"},
        {"env": "clinical luxury skincare atelier", "backdrops": ["matte frosted acrylic partition", "precision anodized metal wall", "ultra-clean alabaster wall", "softly diffused laboratory skylight"], "family": "apothecary_wellness_atelier"},
    ],
}

SURFACE_MATERIALS: Dict[str, List[str]] = {
    "stone": [
        "Carrara marble", "warm travertine", "Nero Marquina black marble", "pale limestone",
        "Venetian terrazzo", "honed basalt", "raw sandstone", "pale jade onyx",
        "charcoal lava stone", "granite", "alabaster stone", "fossil coral stone",
    ],
    "wood": [
        "white rift oak", "Japanese hinoki cypress", "bleached walnut", "reclaimed Nordic pine",
        "smoked dark oak", "honey teak", "macassar ebony", "natural ash wood",
    ],
    "craft_mineral": [
        "micro-cement stucco", "handmade terracotta tile", "fluted cream ceramic", "glazed porcelain",
        "polished aggregate concrete", "calcified lime plaster", "raw unbleached linen",
    ],
    "modern_metal_glass": [
        "smoked tempered glass", "brushed satin brass", "frosted translucent quartz",
        "bead-blasted aluminum", "pure matte acrylic", "patinated dark bronze",
    ],
}

SURFACE_FINISHES = [
    "honed matte", "raw natural", "lightly weathered", "satin-finish",
    "fine-grained", "chiseled-edge", "smooth beveled", "tactile porous",
    "fluted ribbed", "hand-troweled", "brushed", "curved-lip",
]

STAGE_FORMS = [
    "low cylindrical podium", "stepped two-tier plinth", "broad horizontal stone slab",
    "chamfered podium block", "wide vanity counter", "sculpted pedestal base",
    "curved edge studio ledge", "split-material counter", "minimalist architectural riser",
    "broad matte display plinth",
]

LIGHTING_QUALITIES = [
    "soft diffused", "crisp directional", "raking low-angle", "dappled",
    "dramatic high-contrast", "feathered overcast", "warm bounce", "subtle rim-lit",
    "cross-polarized even", "caustic shimmering", "narrow slit-beam", "airy high-key",
]

LIGHTING_SOURCES = [
    "north window daylight", "golden hour sunbeams", "overhead octabox softbox",
    "window frame gobo shadow", "concealed cove glow", "late afternoon amber rays",
    "cool morning mist light", "skylight shaft", "sunlit foliage shadows",
    "twilight cool-warm dual fill", "water-reflection bounce", "warm tungsten practical glow",
]

LIGHTING_DIRECTIONS = [
    "from left", "from right", "from upper left", "from high right",
    "from behind stage", "grazing across surface", "angled diagonally",
]

EYE_LEVEL_CAMERA_FRAMINGS = [
    "eye-level straight-on 50mm studio view",
    "eye-level 85mm creamy bokeh depth",
    "centered straight-on pedestal camera framing",
    "subtle low-angle 35mm architectural studio view",
    "eye-level editorial close-up with soft blurred wall",
    "clean front-facing commercial studio framing",
]

TABLETOP_CAMERA_FRAMINGS = [
    "slight tabletop three-quarter studio angle",
    "gentle 35mm boutique display framing",
] + EYE_LEVEL_CAMERA_FRAMINGS[:4]

CAMERA_FRAMINGS = EYE_LEVEL_CAMERA_FRAMINGS

PERIPHERAL_ACCENTS = [
    "",
    "soft botanical leaf shadows at corner",
    "distant blurred greenery out of focus",
    "diagonal window shadow stripe across wall",
    "delicate glass caustic shimmer on backdrop",
    "soft sheer linen drape edge at side",
    "subtle misty atmospheric depth behind stage",
    "warm sunset light streak on lower wall",
    "clean architectural shadow reveal on side",
    "soft water ripple reflection in background",
]

COLOR_HARMONIES: List[Tuple[str, List[str]]] = [
    ("warm_sand", ["warm travertine", "ivory", "pale sand", "soft oat"]),
    ("cool_mineral", ["mineral grey", "chalk white", "cool slate", "pale ash"]),
    ("botanical_green", ["soft sage green", "eucalyptus", "raw linen", "warm clay"]),
    ("terracotta_sun", ["terracotta", "warm apricot", "sun-baked sand", "cream"]),
    ("dark_luxury", ["deep graphite", "charcoal", "patinated bronze", "warm grey"]),
    ("rose_pearl", ["dusty rose", "champagne gold", "pale cashmere", "warm pearl"]),
    ("nordic_wood", ["nordic pine", "pale celadon", "linen white", "birch"]),
    ("coastal_blue", ["pale azure", "sea mist", "warm limestone", "pure white"]),
    ("pure_alabaster", ["alabaster", "soft fog grey", "warm white", "subtle silver"]),
    ("desert_ochre", ["warm camel", "desert sand", "biscuit", "golden ochre"]),
    ("kyoto_natural", ["cypress wood", "washi cream", "warm bamboo", "matcha green"]),
    ("emerald_stone", ["pale jade", "white marble", "forest shadow", "brushed brass"]),
    ("obsidian_moody", ["honed obsidian", "cool flint", "smoky quartz", "bright rim"]),
    ("blush_coral", ["warm blush", "soft clay", "coral powder", "milk white"]),
    ("provence_violet", ["muted lavender", "limestone grey", "pale wheat", "ivory"]),
    ("copper_earth", ["warm copper", "sienna", "biscuit", "pale terracotta"]),
    ("glacial_cool", ["arctic mist", "pale cyan", "frosted glass", "pure white"]),
    ("amber_cognac", ["warm amber", "cognac", "smoked oak", "golden beige"]),
    ("volcanic_slate", ["volcanic charcoal", "slate blue", "ash grey", "chalk white"]),
    ("forest_moss", ["granite grey", "forest lichen", "wet stone", "silver"]),
    ("honey_walnut", ["honey teak", "warm sand", "oatmeal", "soft cream"]),
    ("porcelain_bloom", ["porcelain white", "subtle petal pink", "dewdrop green", "cream"]),
]

ACCENT_TINTS = [
    "ivory", "warm amber", "cool mist", "sage", "terracotta", "charcoal",
    "champagne", "pale azure", "dusty rose", "slate blue", "ochre", "cream",
    "soft lavender", "emerald tint", "espresso", "pearl",
]

STYLE_BIAS_MAP: List[Tuple[str, Dict[str, Any]]] = [
    ("marble", {
        "domains": ["luxury_podium", "architectural_modern", "editorial_studio"],
        "materials": ["stone"],
        "palette_families": ["pure_alabaster", "cool_mineral", "dark_luxury", "emerald_stone", "rose_pearl", "warm_sand"],
        "style_tag": "marble podium",
    }),
    ("minimalist", {
        "domains": ["editorial_studio", "architectural_modern"],
        "materials": ["craft_mineral", "stone", "modern_metal_glass"],
        "palette_families": ["cool_mineral", "pure_alabaster", "obsidian_moody", "warm_sand", "glacial_cool"],
        "style_tag": "minimalist studio",
    }),
    ("sunlit interior", {
        "domains": ["mediterranean_sunlit", "organic_botanical", "luxury_podium"],
        "materials": ["wood", "stone", "craft_mineral"],
        "palette_families": ["warm_sand", "terracotta_sun", "honey_walnut", "coastal_blue", "blush_coral"],
        "style_tag": "sunlit boutique interior",
    }),
    ("organic", {
        "domains": ["organic_botanical", "spa_sanctuary", "mediterranean_sunlit"],
        "materials": ["craft_mineral", "wood", "stone"],
        "palette_families": ["botanical_green", "terracotta_sun", "kyoto_natural", "forest_moss", "desert_ochre", "copper_earth"],
        "style_tag": "organic natural craft",
    }),
    ("architectural", {
        "domains": ["architectural_modern", "editorial_studio", "luxury_podium"],
        "materials": ["stone", "modern_metal_glass", "craft_mineral"],
        "palette_families": ["cool_mineral", "dark_luxury", "obsidian_moody", "volcanic_slate", "pure_alabaster"],
        "style_tag": "architectural geometry",
    }),
    ("golden hour", {
        "domains": ["mediterranean_sunlit", "organic_botanical", "editorial_studio"],
        "materials": ["stone", "wood", "craft_mineral"],
        "palette_families": ["amber_cognac", "terracotta_sun", "desert_ochre", "copper_earth", "honey_walnut", "rose_pearl"],
        "style_tag": "golden hour warm sunlight",
    }),
]

PALETTE_MOOD_GROUPS: Dict[str, str] = {
    "warm_sand": "warm_neutral",
    "desert_ochre": "warm_neutral",
    "honey_walnut": "warm_neutral",
    "terracotta_sun": "terracotta_amber",
    "copper_earth": "terracotta_amber",
    "amber_cognac": "terracotta_amber",
    "botanical_green": "botanical_green",
    "kyoto_natural": "botanical_green",
    "emerald_stone": "botanical_green",
    "forest_moss": "botanical_green",
    "coastal_blue": "coastal_cool",
    "glacial_cool": "coastal_cool",
    "dark_luxury": "dark_moody",
    "obsidian_moody": "dark_moody",
    "volcanic_slate": "dark_moody",
    "rose_pearl": "soft_pastel",
    "blush_coral": "soft_pastel",
    "porcelain_bloom": "soft_pastel",
    "provence_violet": "soft_pastel",
    "cool_mineral": "clean_neutral",
    "pure_alabaster": "clean_neutral",
    "nordic_wood": "clean_neutral",
}

DEFAULT_NEGATIVE_PROMPT = (
    "product, duplicate product, bottle, container, flask, tube, packaging, jar, box, "
    "person, human, face, hands, body, fingers, "
    "text, watermark, logo, brand, typography, words, letters, font, signature, label, "
    "top-down view, flat lay, overhead shot, bird-eye angle, floating object, cluttered shelves, "
    "blurry, bad perspective, oversaturated, amateur, noisy, low quality, "
    "distorted, fake, flat gradient, 3d render, illustration, synthetic texture, duplicate replica"
)

FORBIDDEN_PROMPT_TERMS = (
    "bottle", "jar", "tube", "flask", "packaging", "label", "logo", "watermark",
    "text", "typography", "person", "human", "hand", "face", "product",
)

@dataclass
class SceneConcept:
    """Semantic and visual specification for a single unique background output."""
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
    Randomized Scene Planning Engine.
    - Uses OS cryptographic entropy (`secrets.SystemRandom`) by default so runs never replay.
    - Optionally routes through Gemini AI when enabled & configured.
    - Synthesizes scenes from non-lockstep combinatorial components with sliding-window
      anti-repetition and global DB history exclusion.
    """

    def __init__(self, base_seed: Optional[int] = None) -> None:
        self.base_seed = base_seed
        self._sys_rng = secrets.SystemRandom()
        self._used_fingerprints: Set[str] = set()
        self._used_prompt_hashes: Set[str] = set()
        self._recent_domains: List[str] = []
        self._recent_categories: List[str] = []
        self._recent_materials: List[str] = []
        self._recent_backdrops: List[str] = []
        self._recent_palettes: List[str] = []
        self._recent_color_moods: List[str] = []
        self._recent_lightings: List[str] = []
        self._recent_summaries: List[str] = []
        self._deck_cache: Dict[str, List[Any]] = {}

    def _get_rng(self, project_id: str, sequence_number: int, attempt_nonce: int = 0) -> random.Random | secrets.SystemRandom:
        if self.base_seed is None:
            return self._sys_rng
        salt = int(hashlib.sha256(f"{project_id}:{sequence_number}:{attempt_nonce}".encode("utf-8")).hexdigest()[:8], 16)
        return random.Random(self.base_seed + salt + sequence_number * 31337 + attempt_nonce * 7919)

    def load_used_history(self, records: Iterable[Dict[str, Any]]) -> None:
        """Seed planner history and recent-exclusion windows from persisted DB outputs."""
        rec_list = list(records)
        for rec in rec_list:
            fp = rec.get("scene_fingerprint")
            if fp:
                self._used_fingerprints.add(str(fp))
                domain_prefix = str(fp).split("|")[0]
                if domain_prefix in SCENE_DOMAINS:
                    self._recent_domains.append(domain_prefix)
                parts = str(fp).split("|")
                if len(parts) >= 2 and parts[1]:
                    pal_id = parts[1].split("+")[0]
                    self._recent_palettes.append(pal_id)
                    mood = PALETTE_MOOD_GROUPS.get(pal_id)
                    if mood:
                        self._recent_color_moods.append(mood)
            ph = rec.get("prompt_hash")
            if ph:
                self._used_prompt_hashes.add(str(ph))

            cat = rec.get("scene_category")
            if cat:
                self._recent_categories.append(str(cat))
            bd = rec.get("scene_backdrop")
            if bd:
                self._recent_backdrops.append(str(bd))
            surf = str(rec.get("scene_surface") or "")
            if surf:
                for grp_items in SURFACE_MATERIALS.values():
                    for mat in grp_items:
                        if mat in surf:
                            self._recent_materials.append(mat)
                            break
            light = str(rec.get("scene_lighting") or "")
            if light:
                for src in LIGHTING_SOURCES:
                    if src in light:
                        self._recent_lightings.append(src)
                        break
            env = str(rec.get("scene_environment") or "")
            if surf or bd or env:
                self._recent_summaries.append(f"{surf} | {bd} | {env}")

        for lst in (
            self._recent_domains,
            self._recent_categories,
            self._recent_materials,
            self._recent_backdrops,
            self._recent_palettes,
            self._recent_color_moods,
            self._recent_lightings,
            self._recent_summaries,
        ):
            if len(lst) > 25:
                del lst[:-25]

    def _draw_from_deck(
        self,
        deck_key: str,
        items: List[Any],
        rng: random.Random | secrets.SystemRandom,
        recent_list: Optional[List[str]] = None,
        recent_window: int = 3,
        key_fn=None,
    ) -> Any:
        """Draw without replacement from a shuffled deck while avoiding recent repeats."""
        if not items:
            raise ValueError(f"Empty item pool for {deck_key}")

        deck = self._deck_cache.get(deck_key)
        if not deck:
            deck = list(items)
            rng.shuffle(deck)
            self._deck_cache[deck_key] = deck

        recent_set = set(recent_list[-recent_window:]) if recent_list else set()
        chosen_idx = 0
        for idx, candidate in enumerate(deck):
            cand_id = key_fn(candidate) if key_fn else str(candidate)
            if cand_id not in recent_set:
                chosen_idx = idx
                break

        chosen = deck.pop(chosen_idx)
        chosen_id = key_fn(chosen) if key_fn else str(chosen)
        if recent_list is not None:
            recent_list.append(chosen_id)
            if len(recent_list) > 25:
                del recent_list[:-25]
        return chosen

    def _resolve_style_bias(self, style_preset: str) -> Dict[str, Any]:
        style_lower = (style_preset or "automatic").strip().lower()
        for key, spec in STYLE_BIAS_MAP:
            if key in style_lower:
                return spec
        return {}

    def _remember_concept(self, concept: SceneConcept) -> None:
        self._used_fingerprints.add(concept.fingerprint)
        if concept.prompt_hash:
            self._used_prompt_hashes.add(concept.prompt_hash)
        if concept.category:
            self._recent_categories.append(concept.category)
            if len(self._recent_categories) > 25:
                del self._recent_categories[:-25]
        self._recent_summaries.append(f"{concept.surface} | {concept.backdrop} | {concept.environment}")
        if len(self._recent_summaries) > 30:
            del self._recent_summaries[:-30]

    def _sanitize_gemini_text(self, value: str) -> str:
        clean = re.sub(r"\s+", " ", (value or "").strip())
        for term in FORBIDDEN_PROMPT_TERMS:
            clean = re.sub(rf"\b{re.escape(term)}s?\b", "", clean, flags=re.IGNORECASE)
        return re.sub(r"\s{2,}", " ", clean).strip(" ,;.")

    def _call_gemini_for_batch(
        self,
        count: int,
        style_preset: str,
        custom_prompt: str,
        product_label: str,
    ) -> List[Dict[str, Any]]:
        """Request novel, non-repeating scene concepts from Gemini when enabled."""
        if not getattr(settings, "gemini_enabled", False):
            return []
        api_key = secret_manager.get_gemini_api_key()
        if not api_key:
            return []

        model_id = (getattr(settings, "gemini_model_id", "gemini-2.5-flash") or "gemini-2.5-flash").strip()
        nonce = secrets.token_hex(6)
        recent_avoid = "; ".join(self._recent_summaries[-10:]) or "none yet"
        style_desc = custom_prompt.strip() if custom_prompt.strip() else style_preset

        instruction = (
            f"You are an editorial product-set director. Creative nonce: {nonce}. "
            f"Generate {count} COMPLETELY DIFFERENT empty studio/environment background scenes "
            f"for product photography (label hint: '{product_label or 'commercial product'}', "
            f"style preference: '{style_desc}').\n"
            "STRICT RULES:\n"
            "1. NEVER include any product, bottle, jar, container, person, hand, logo, or text in the scene.\n"
            "2. Keep the center foreground surface open and unobstructed so a product can be composited there.\n"
            "3. Every scene MUST differ sharply from all others in location, surface material, architectural/natural backdrop, lighting angle/mood, color palette, and camera framing.\n"
            f"4. Do NOT repeat or closely resemble these recently used scenes: {recent_avoid}.\n"
            "5. Keep each field concise (3-8 words) so total prompt fits 65 CLIP tokens.\n"
            "Return JSON matching: {\"scene_ideas\": [{\"category\": str, \"environment\": str, \"surface\": str, \"backdrop\": str, \"lighting\": str, \"palette\": [str, str, str, str], \"composition\": str}]}"
        )

        payload = {
            "contents": [{"parts": [{"text": instruction}]}],
            "generationConfig": {
                "temperature": 1.2,
                "topP": 0.95,
                "responseMimeType": "application/json",
            },
        }

        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            ideas = parsed.get("scene_ideas", [])
            return ideas if isinstance(ideas, list) else []
        except Exception as exc:
            logger.warning("Gemini scene planning fallback to local randomizer (%s): %s", model_id, exc)
            return []

    def _build_concept_from_parts(
        self,
        project_id: str,
        sequence_number: int,
        family: str,
        env_desc: str,
        surface_desc: str,
        backdrop_desc: str,
        lighting_desc: str,
        palette_id: str,
        palette_colors: List[str],
        comp_desc: str,
        accent_desc: str,
        style_preset: str,
        custom_prompt: str,
        seed: int,
        domain_key: str,
    ) -> SceneConcept:
        style_hash = hashlib.sha256(
            f"{style_preset.strip().lower()}|{custom_prompt.strip().lower()}".encode("utf-8")
        ).hexdigest()[:10]
        base_fp_raw = f"{domain_key}|{env_desc}|{surface_desc}|{backdrop_desc}|{lighting_desc}|{palette_id}|{comp_desc}|{style_hash}".lower()
        fp_digest = hashlib.sha256(base_fp_raw.encode("utf-8")).hexdigest()[:16]
        fingerprint = f"{domain_key}|{palette_id}|{fp_digest}"

        # Put unique visual elements FIRST so SD 1.5 CLIP (77-token cap) never
        # truncates environment, backdrop, lighting, or colors.
        palette_str = ", ".join(palette_colors[:3])
        accent_part = f"{accent_desc}, " if accent_desc else ""
        style_bias = self._resolve_style_bias(style_preset)
        style_tag = f"{style_bias['style_tag']}, " if style_bias.get("style_tag") else ""

        if custom_prompt.strip():
            positive_prompt = (
                f"{custom_prompt.strip()}, empty {surface_desc}, {backdrop_desc}, "
                f"{env_desc}, {lighting_desc}, {accent_part}"
                f"colors {palette_str}, {comp_desc}, commercial product photo"
            )
        else:
            positive_prompt = (
                f"{style_tag}empty {surface_desc}, {backdrop_desc}, {env_desc}, "
                f"{lighting_desc}, {accent_part}"
                f"colors {palette_str}, {comp_desc}, real commercial product photograph"
            )

        scene_slug = re.sub(r"[^a-z0-9]+", "_", domain_key.lower()).strip("_")[:10] or "scene"
        scene_id = f"scene_{sequence_number:05d}_{scene_slug}_{fp_digest[:6]}"

        return SceneConcept(
            project_id=project_id,
            sequence_number=sequence_number,
            scene_id=scene_id,
            category=family,
            environment=env_desc,
            surface=surface_desc,
            backdrop=backdrop_desc,
            lighting=lighting_desc,
            palette=palette_colors,
            composition=comp_desc,
            fingerprint=fingerprint,
            positive_prompt=positive_prompt,
            negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            seed=seed,
        )

    def _synthesize_local_concept(
        self,
        project_id: str,
        sequence_number: int,
        style_preset: str,
        custom_prompt: str,
        attempt_nonce: int = 0,
        composition: Optional[Any] = None,
    ) -> SceneConcept:
        rng = self._get_rng(project_id, sequence_number, attempt_nonce)
        style_bias = self._resolve_style_bias(style_preset)

        allowed_domains = style_bias.get("domains") or list(SCENE_DOMAINS.keys())
        domain_key = self._draw_from_deck(
            f"domain:{','.join(sorted(allowed_domains))}",
            allowed_domains,
            rng,
            recent_list=self._recent_domains,
            recent_window=min(4, max(1, len(allowed_domains) - 1)),
        )
        # Prefer environments whose category was not just used in recent shots
        domain_entries = SCENE_DOMAINS[domain_key]
        recent_cats = set(self._recent_categories[-2:])
        cat_filtered = [e for e in domain_entries if e["family"] not in recent_cats] or domain_entries
        domain_entry = self._draw_from_deck(
            f"env:{domain_key}",
            cat_filtered,
            rng,
            key_fn=lambda d: d["env"],
        )
        env_desc = domain_entry["env"]
        family = domain_entry["family"]

        # Backdrop: draw from this environment's backdrops without mixing decks across environments
        backdrop_pool = list(domain_entry["backdrops"])
        backdrop_desc = self._draw_from_deck(
            f"bd:{domain_key}:{env_desc}",
            backdrop_pool,
            rng,
            recent_list=self._recent_backdrops,
            recent_window=4,
        )

        # Surface: Material + Finish + Stage Geometry (combinatorial)
        mat_groups = style_bias.get("materials") or list(SURFACE_MATERIALS.keys())
        all_materials = [m for grp in mat_groups for m in SURFACE_MATERIALS[grp]]
        material = self._draw_from_deck(
            f"mat:{','.join(sorted(mat_groups))}",
            all_materials,
            rng,
            recent_list=self._recent_materials,
            recent_window=min(6, max(1, len(all_materials) - 1)),
        )
        finish = self._draw_from_deck("finishes", SURFACE_FINISHES, rng)
        stage_form = self._draw_from_deck("stage_forms", STAGE_FORMS, rng)
        surface_desc = f"{finish} {material} {stage_form}"

        # Lighting: Quality + Source + Direction
        l_qual = self._draw_from_deck("l_qual", LIGHTING_QUALITIES, rng)
        l_src = self._draw_from_deck(
            "l_src", LIGHTING_SOURCES, rng, recent_list=self._recent_lightings, recent_window=4
        )
        l_dir = rng.choice(LIGHTING_DIRECTIONS)
        lighting_desc = f"{l_qual} {l_src} {l_dir}"

        # Palette: Exclude recent color moods so consecutive shots contrast distinctly
        allowed_pal_names = set(style_bias.get("palette_families") or [])
        pal_pool = [p for p in COLOR_HARMONIES if not allowed_pal_names or p[0] in allowed_pal_names]
        recent_moods = set(self._recent_color_moods[-2:])
        mood_filtered = [
            p for p in pal_pool if PALETTE_MOOD_GROUPS.get(p[0], p[0]) not in recent_moods
        ] or pal_pool
        pal_id, pal_base = self._draw_from_deck(
            f"pal:{','.join(sorted(allowed_pal_names)) or 'all'}",
            mood_filtered,
            rng,
            recent_list=self._recent_palettes,
            recent_window=5,
            key_fn=lambda p: p[0],
        )
        self._recent_color_moods.append(PALETTE_MOOD_GROUPS.get(pal_id, pal_id))
        if len(self._recent_color_moods) > 25:
            del self._recent_color_moods[:-25]

        palette_colors = list(pal_base)
        # Shuffle secondary tone order & occasionally inject an accent tint for fresh contrast
        tail = palette_colors[1:]
        rng.shuffle(tail)
        palette_colors = [palette_colors[0]] + tail
        extra_tint = rng.choice(ACCENT_TINTS)
        if extra_tint not in palette_colors and rng.random() < 0.65:
            palette_colors[-1] = extra_tint
            pal_id = f"{pal_id}+{extra_tint.replace(' ', '_')}"

        # Match camera angle strictly to product geometry
        use_eye_level = True
        if composition is not None:
            aspect = float(getattr(composition, "aspect_ratio", 1.0))
            persp = getattr(composition, "perspective_estimate", "tabletop_eye_level")
            use_eye_level = (aspect < 0.90) or (persp == "tabletop_eye_level")
        cam_pool = EYE_LEVEL_CAMERA_FRAMINGS if use_eye_level else TABLETOP_CAMERA_FRAMINGS
        comp_desc = self._draw_from_deck(f"camera:{use_eye_level}", cam_pool, rng)
        accent_desc = rng.choice(PERIPHERAL_ACCENTS) if rng.random() < 0.70 else ""
        seed = rng.randint(100000, 2147483647)

        return self._build_concept_from_parts(
            project_id=project_id,
            sequence_number=sequence_number,
            family=family,
            env_desc=env_desc,
            surface_desc=surface_desc,
            backdrop_desc=backdrop_desc,
            lighting_desc=lighting_desc,
            palette_id=pal_id,
            palette_colors=palette_colors,
            comp_desc=comp_desc,
            accent_desc=accent_desc,
            style_preset=style_preset,
            custom_prompt=custom_prompt,
            seed=seed,
            domain_key=domain_key,
        )

    def generate_scene_concept(
        self,
        project_id: str,
        sequence_number: int,
        category: str = "commercial_product",
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
        composition: Optional[Any] = None,
    ) -> SceneConcept:
        """
        Generate a single unique randomized SceneConcept guaranteed not to collide
        with any previously generated fingerprint or prompt hash.
        """
        # Try single-shot Gemini creative idea first when enabled in production mode
        if self.base_seed is None and getattr(settings, "gemini_enabled", False):
            ideas = self._call_gemini_for_batch(
                count=1,
                style_preset=style_preset,
                custom_prompt=custom_prompt,
                product_label=product_label,
            )
            if ideas:
                concept = self._concept_from_gemini_idea(
                    ideas[0], project_id, sequence_number, style_preset, custom_prompt
                )
                if concept and concept.fingerprint not in self._used_fingerprints:
                    self._remember_concept(concept)
                    return concept

        for attempt in range(64):
            concept = self._synthesize_local_concept(
                project_id=project_id,
                sequence_number=sequence_number,
                style_preset=style_preset,
                custom_prompt=custom_prompt,
                attempt_nonce=attempt,
                composition=composition,
            )
            if (
                concept.fingerprint not in self._used_fingerprints
                and concept.prompt_hash not in self._used_prompt_hashes
            ):
                self._remember_concept(concept)
                return concept

        # Ultimate entropy tie-breaker if combinatorial retries ever collide
        rng = self._get_rng(project_id, sequence_number, 9999)
        concept.fingerprint = f"{concept.fingerprint}_{rng.randint(100000, 999999)}"
        concept.seed = rng.randint(100000, 2147483647)
        concept.prompt_hash = ""
        concept.__post_init__()
        self._remember_concept(concept)
        return concept

    def _concept_from_gemini_idea(
        self,
        idea: Dict[str, Any],
        project_id: str,
        sequence_number: int,
        style_preset: str,
        custom_prompt: str,
    ) -> Optional[SceneConcept]:
        try:
            env = self._sanitize_gemini_text(str(idea.get("environment", "")))
            surf = self._sanitize_gemini_text(str(idea.get("surface", "")))
            bd = self._sanitize_gemini_text(str(idea.get("backdrop", "")))
            light = self._sanitize_gemini_text(str(idea.get("lighting", "")))
            comp = self._sanitize_gemini_text(str(idea.get("composition", "")))
            cat = self._sanitize_gemini_text(str(idea.get("category", "editorial_minimalist_still_life")))
            raw_pal = idea.get("palette", [])
            palette = [self._sanitize_gemini_text(str(c)) for c in raw_pal if str(c).strip()]
            if not (env and surf and bd and light and comp) or len(palette) < 3:
                return None
            seed = self._sys_rng.randint(100000, 2147483647)
            pal_id = hashlib.sha256("|".join(palette).encode("utf-8")).hexdigest()[:8]
            return self._build_concept_from_parts(
                project_id=project_id,
                sequence_number=sequence_number,
                family=cat or "editorial_minimalist_still_life",
                env_desc=env,
                surface_desc=surf,
                backdrop_desc=bd,
                lighting_desc=light,
                palette_id=f"gem_{pal_id}",
                palette_colors=palette[:4],
                comp_desc=comp,
                accent_desc="",
                style_preset=style_preset,
                custom_prompt=custom_prompt,
                seed=seed,
                domain_key="gemini",
            )
        except Exception:
            return None

    def plan_batch(
        self,
        project_id: str,
        total_quantity: int,
        category: str = "commercial_product",
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
        preserve_history: bool = True,
        composition: Optional[Any] = None,
    ) -> List[SceneConcept]:
        """
        Generate a complete verified pool of N distinct randomized scene concepts.
        Preserves previously loaded global history by default so new batches never
        replay earlier projects.
        """
        if not preserve_history:
            self._used_fingerprints.clear()
            self._used_prompt_hashes.clear()

        plans: List[SceneConcept] = []
        gemini_ideas: List[Dict[str, Any]] = []

        if self.base_seed is None and getattr(settings, "gemini_enabled", False) and total_quantity > 0:
            # Fetch in bounded chunks to avoid oversized JSON prompts
            remaining = total_quantity
            while remaining > 0:
                chunk = min(remaining, 15)
                fetched = self._call_gemini_for_batch(
                    count=chunk,
                    style_preset=style_preset,
                    custom_prompt=custom_prompt,
                    product_label=product_label,
                )
                if not fetched:
                    break
                gemini_ideas.extend(fetched)
                remaining -= len(fetched)

        for i in range(1, total_quantity + 1):
            concept: Optional[SceneConcept] = None
            if (i - 1) < len(gemini_ideas):
                cand = self._concept_from_gemini_idea(
                    gemini_ideas[i - 1], project_id, i, style_preset, custom_prompt
                )
                if cand and cand.fingerprint not in self._used_fingerprints and cand.prompt_hash not in self._used_prompt_hashes:
                    self._remember_concept(cand)
                    concept = cand

            if concept is None:
                concept = self.generate_scene_concept(
                    project_id=project_id,
                    sequence_number=i,
                    category=category,
                    style_preset=style_preset,
                    custom_prompt=custom_prompt,
                    product_label=product_label,
                    composition=composition,
                )
            plans.append(concept)

        logger.info(
            "Batch scene plan generated: %d unique randomized concepts for project %s (style='%s').",
            len(plans),
            project_id,
            style_preset,
        )
        return plans

# Backward compatibility alias
ScenePlanner = ScenePlanningEngine
