"""
shared/asset_discovery.py
─────────────────────────
Unified asset discovery for all project types.

Scans directories with glob patterns — no hardcoded filenames.
Auto-detects the highest version. Works for all project types.

Usage:
    from shared.asset_discovery import AssetDiscovery
    disco = AssetDiscovery("bebe_animaux", "s01e01")
    shots = disco.get_shots()
    images = disco.get_images(shot_id=1)
    voice_refs = disco.get_voice_refs()
"""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from shared.script_schema import Shot, normalize_script

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"


# ── Asset dataclasses ────────────────────────────────────────────────


@dataclass
class ImageAsset:
    path: Path
    rel: str  # relative to ROOT for serving
    variant: str  # A, B, C, D, E, F...
    version: str = ""  # v1, v2, v3...
    seed: str = ""
    style: str = ""  # doodle, notebook, svg...


@dataclass
class VideoAsset:
    path: Path
    rel: str
    variant: str
    version: str = ""
    is_clean: bool = False


@dataclass
class AudioAsset:
    path: Path
    rel: str
    name: str = ""
    duration: float = 0


@dataclass
class VoiceRef:
    path: Path
    rel: str
    character: str
    color: str = "#888"


@dataclass
class Voice:
    name: str
    display: str
    global_sample: str | None = None  # rel path to global sample
    has_per_shot: bool = False


# ── Version sorting ──────────────────────────────────────────────────


# Sentinel marking a tracking.json that failed to parse — used as cache
# value so we don't re-attempt the read + spam warnings on every
# `get_images()` call after the first failure. Distinct from `None`
# (which means "not yet attempted") and from a real `dict` (success).
_TRACKING_CACHE_ERROR = object()

# Verdict states that indicate "user selected this variant" — both
# `approved` (perfect) and `passable` (acceptable not great) are
# considered selecting verdicts. `shared.tracking.update_verdict`
# writes either based on which button the user clicked.
_SELECTING_VERDICTS = ("approved", "passable")


def _version_sort_key(version_str: str) -> tuple:
    """Sort versions deterministically (high to low).

    Recognized formats (high → low) :
      - v9c > v9 > v8c > v8 > ... > v1
        (`c` suffix = "clean", promoted within the same numeric version)
      - hdc > hd
        (legacy high-def variants)
      - seed-based versions (`s42`, `s100`) — sorted by seed value desc
      - free-text versions (e.g. `free`, `v0`, ``) — sorted alphabetically

    Returns a tuple `(group_priority, sub_priority, tiebreaker)` :
      group_priority : 4 = v-numbered, 3 = hd, 2 = seed, 1 = anything else
      sub_priority   : numeric part (negative for `else` so empty < 'a')
      tiebreaker     : 1 if `c` suffix, 0 otherwise (or 0 for non-v).

    T10 fix 2026-05-11 : the previous version returned (-2, 0) for any
    non-matching string, so `'s42'`, `''`, `'free'` all tied — Python's
    stable sort preserved insertion order which is brittle. The new
    grouping gives deterministic strict ordering for every input.
    """
    # Intentionally NOT anchored — `v1_clean` etc. are treated as v1 (group
    # priority 4) to preserve backward compat with legacy production files.
    # Future formats should pick names like `v1c` or use the seed group.
    m = re.match(r"v(\d+)(c?)", version_str)
    if m:
        return (4, int(m.group(1)), 1 if m.group(2) == "c" else 0)
    if version_str == "hdc":
        return (3, 0, 1)
    if version_str == "hd":
        return (3, 0, 0)
    m_seed = re.match(r"s(\d+)", version_str)
    if m_seed:
        return (2, int(m_seed.group(1)), 0)
    # Free-text fallback : alphabetical (negative codepoint of first char
    # for descending compatibility — empty string sorts lowest in its
    # group, longer strings tie-break by length).
    return (1, ord(version_str[0]) if version_str else -1, len(version_str))


# ── Main discovery class ────────────────────────────────────────────


class AssetDiscovery:
    """Unified asset discovery for any project type."""

    def __init__(self, project_id: str, script_name: str, *, strict: bool = True):
        self.project_id = project_id
        self.script_name = script_name
        self._strict = strict
        self.pdir = PROJECTS_DIR / project_id

        # Load config
        config_path = self.pdir / "config.json"
        self.config = (
            json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
        )
        self.project_type = self.config.get("project_type", "episode")
        self.speakers = self.config.get("speakers", {})

        # Load script
        self.script = self._find_script()
        self.format = "unknown"

        # Find assets directory
        self.assets_dir = self._find_assets_dir()

        # Cache
        self._shots = None
        # Lazy caches : populated on first access by the relevant method.
        # T12 fix 2026-05-11 — previously relied on hasattr() probes which
        # made the type-checker complain and obscured the cache lifetime.
        # `None` means "not yet built". `_TRACKING_CACHE_ERROR` is the
        # typed sentinel set by `_discover_episode_images` to skip
        # re-parsing a known-corrupt tracking.json after the first warn.
        self._audio_cache: dict | None = None
        self._tracking_cache: dict | None | object = None

    def _find_script(self) -> dict:
        """Find and load script JSON, checking multiple locations."""
        for path in [
            self.pdir / "scripts" / f"{self.script_name}.json",
            self.pdir / "scripts" / f"script_{self.script_name}.json",
            self.pdir / f"script_{self.script_name}.json",
            self.pdir / f"{self.script_name}.json",
        ]:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        if self._strict:
            checked = ", ".join(
                str(p)
                for p in [
                    self.pdir / "scripts" / f"{self.script_name}.json",
                    self.pdir / "scripts" / f"script_{self.script_name}.json",
                    self.pdir / f"script_{self.script_name}.json",
                    self.pdir / f"{self.script_name}.json",
                ]
            )
            raise FileNotFoundError(
                f"No script found for {self.project_id}/{self.script_name}. Checked: {checked}"
            )
        return {}

    def _find_assets_dir(self) -> Path:
        """Find the assets directory for this script."""
        # Check storyboards/ first, then segments/
        for parent in ["storyboards", "segments"]:
            d = self.pdir / parent / self.script_name
            if d.exists():
                return d
        # Try extracting episode prefix (s01e01 from s01e01_v3_xxx)
        m = re.match(r"(s\d+e\d+)", self.script_name)
        if m:
            for suffix in ["", "_presentation"]:
                d = self.pdir / "segments" / f"{m.group(1)}{suffix}"
                if d.exists():
                    return d
        return self.pdir / "segments" / self.script_name

    # ── Shots ────────────────────────────────────────────────────────

    def get_shots(self) -> list[Shot]:
        """Normalize script into Shot list. Cached."""
        if self._shots is None:
            from shared.script_schema import detect_format

            self._shots = normalize_script(self.script)
            self.format = detect_format(self.script)
        return self._shots

    # ── Images ───────────────────────────────────────────────────────

    def get_images(self, shot_id: int) -> dict[str, list[ImageAsset]]:
        """Find all image variants for a shot.
        Returns dict of variant_letter → list of ImageAsset.
        Auto-discovers by scanning for matching file patterns."""

        shots = self.get_shots()
        if shot_id < 1 or shot_id > len(shots):
            return {}

        shot_idx = shot_id - 1  # 0-based
        result = {}

        if self.format == "shots":
            # Microlearning: shot_NN_{style}_s{seed}.png
            result = self._discover_shot_images(shot_id)
        elif self.format in ("scenes", "lines"):
            # Episode: {NNN}_{speaker}_*.png or scene_{NN}_*.png
            result = self._discover_episode_images(shot_idx, shots[shot_idx])
        elif self.format == "segments":
            # LinkedIn: selfie images
            result = self._discover_linkedin_images(shot_idx)

        return result

    def selected_image_for_shot(self, shot_id: int, *,
                                 channel_order: str = "ZFEDCBA",
                                 skip_channels: tuple[str, ...] = ("W",)
                                 ) -> tuple[Path | None, str | None]:
        """Resolve the canonical image for a shot via the verdict cascade.

        Centralized version of the cascade previously duplicated in
        `generate_scenes._pick_image` and
        `assemble_microlearning._resolve_shot_image` (T14 2026-05-11).

        Cascade :
          1. `selected_image=X` (X ∉ skip_channels) + `verdict_X_image ∈
             {approved, passable}` → honor `verdict_X_image_file` (pinned
             versioned PNG) if present, else AssetDiscovery's latest X.
          2. Scan `channel_order` for any channel with a selecting
             verdict (approved or passable).
          3. Last resort : latest variant for any channel in
             `channel_order`, in order.

        `skip_channels` defaults to ("W",) — word-image is handled
        separately by callers via scene_renderer's word_image_text mode.

        Returns (Path, channel_letter) or (None, None) when no image is
        found on disk.

        Loads tracking.json on first call per AssetDiscovery instance
        (cached via `_tracking_cache`). If tracking.json is missing or
        unparseable, the cascade falls through to step 3 silently.
        """
        images = self.get_images(shot_id)
        line_data = self._line_data_from_tracking(shot_id - 1)

        def _file_for(channel: str) -> Path | None:
            # Honor the verdict's pinned file path (versioned), if any.
            rel = line_data.get(f"verdict_{channel}_image_file") or ""
            if rel:
                p = ROOT / rel
                if p.exists():
                    return p
            assets = images.get(channel, [])
            if assets and assets[0].path:
                p = Path(assets[0].path)
                return p if p.exists() else None
            return None

        sel = line_data.get("selected_image")
        if (sel and sel not in skip_channels
                and line_data.get(f"verdict_{sel}_image") in _SELECTING_VERDICTS):
            f = _file_for(sel)
            if f:
                return f, sel

        for ch in channel_order:
            if ch in skip_channels:
                continue
            if line_data.get(f"verdict_{ch}_image") in _SELECTING_VERDICTS:
                f = _file_for(ch)
                if f:
                    return f, ch

        for ch in channel_order:
            if ch in skip_channels:
                continue
            f = _file_for(ch)
            if f:
                return f, ch
        return None, None

    def _line_data_from_tracking(self, line_idx: int) -> dict:
        """Internal : per-shot tracking line lookup with caching.

        Returns the line_data dict (possibly empty) or {} on any error.
        Errors are logged once per AssetDiscovery instance via the
        existing `_tracking_cache` sentinel mechanism.
        """
        import json as _json
        import warnings as _warnings

        if self._tracking_cache is _TRACKING_CACHE_ERROR:
            return {}
        if self._tracking_cache is None:
            tracking_path = self.pdir / "tracking.json"
            if not tracking_path.exists():
                self._tracking_cache = _TRACKING_CACHE_ERROR
                return {}
            try:
                self._tracking_cache = _json.loads(
                    tracking_path.read_text(encoding="utf-8")
                )
            except (_json.JSONDecodeError, OSError, UnicodeDecodeError) as e:
                _warnings.warn(
                    f"asset_discovery: tracking.json read failed for "
                    f"{tracking_path}: {e!r}",
                    stacklevel=3,
                )
                self._tracking_cache = _TRACKING_CACHE_ERROR
                return {}
        # Episode key in tracking : full `script_name` for microlearning
        # ("v02_dopamine"), or the `s\d+e\d+` prefix for dialogue
        # projects ("s01e01" extracted from "s01e01_v3_xxx").
        _ep_match = re.match(r"(s\d+e\d+)", self.script_name)
        ep_key = _ep_match.group(1) if _ep_match else self.script_name
        return (self._tracking_cache.get("episodes", {})
                .get(ep_key, {})
                .get("lines", {})
                .get(str(line_idx), {}))

    def _discover_shot_images(self, shot_id: int) -> dict[str, list[ImageAsset]]:
        """Discover images for microlearning shots: shot_NN_*.png

        Fixed channel mapping:
          - flux_A, flux (no letter), flux_s{seed} → channel A
          - flux_B → channel B
          - flux_C → channel C
          - flux_D → channel D
          - Other styles (sdxl, svg, etc.) → dynamic letters starting after D
        Versioning: shot_01_flux_B.png and shot_01_flux_B_v1.png are the SAME
        channel B with different versions.
        """
        import re

        # Fixed channel names for Flux variants. Channel Z (added
        # 2026-05-29) is the canonical recipe-driven output produced
        # by `shared.klein_prompt_recipe` + `agents.klein_prompt_writer`
        # (or Claude inline) → meant to supersede A-F as the final DA
        # for the "perfect recipe" workflow. Priority order in
        # `get_selecting_image()` puts Z above F.
        _FIXED_CHANNELS = {
            "flux_A": "A",
            "flux_B": "B",
            "flux_C": "C",
            "flux_D": "D",
            "flux_E": "E",
            "flux_F": "F",
            "flux_Z": "Z",
            "flux_ZA": "ZA",   # v08+ 3-mode variant (Mode A — HERO)
            "flux_ZB": "ZB",   # v08+ 3-mode variant (Mode B — ICON)
            "flux_ZC": "ZC",   # v08+ 3-mode variant (Mode C — METAPHOR)
        }

        # Try BOTH 2-digit (main repo canonical) AND 3-digit (auto pipeline
        # canonical since 2026-05-18 drift fix #8) padding patterns. Auto
        # pipeline episodes (v10+) write shot_001_*.png ; main repo writes
        # shot_01_*.png for sid<100 and shot_100_*.png for sid≥100. Without
        # the 3-digit fallback, generate_scenes.py for v10 was skipping 58/121
        # shots (2026-05-30 incident, v10 audio re-canon work).
        patterns = [
            f"shot_{shot_id:02d}_*.png",  # canonical main repo
            f"shot_{shot_id:03d}_*.png",  # canonical auto pipeline
        ]
        # First pass: collect all files and extract channel + version
        file_info = []  # (img, channel, style, seed, version)
        seen_paths: set = set()
        for pattern in patterns:
            for img in sorted(self.assets_dir.glob(pattern)):
                if str(img) in seen_paths:
                    continue
                seen_paths.add(str(img))
                name = img.stem
                # Compute the prefix length based on which pattern matched
                if name.startswith(f"shot_{shot_id:03d}_"):
                    rest = name[len(f"shot_{shot_id:03d}_") :]
                else:
                    rest = name[len(f"shot_{shot_id:02d}_") :]

                # Extract version suffix (_v1, _v2, etc.)
                version = ""
                ver_match = re.search(r"_v(\d+)$", rest)
                if ver_match:
                    version = f"v{ver_match.group(1)}"
                    rest = rest[: ver_match.start()]

                # Word-images : `shot_NN_word_<slug>.png` → channel W (dedicated).
                # Word-images are user-generated overrides (orange BG + white word)
                # via /api/word_image_generate. Before this rule they squatted
                # E/F dynamic channels because rest started with "word_<word>"
                # and was treated as an unknown style (2026-05-10 fix).
                if rest.startswith("word_"):
                    file_info.append((img, "W", "word", "", version))
                    continue

                # Parse: {style}_s{seed}
                parts = rest.rsplit("_s", 1)
                style = parts[0] if parts else rest
                seed = parts[1] if len(parts) == 2 and parts[1].isdigit() else ""

                # Determine channel letter
                if style in _FIXED_CHANNELS:
                    channel = _FIXED_CHANNELS[style]
                elif style == "flux" or (style == "flux" and seed):
                    # Old format: flux_s42, flux_s100 → channel A
                    channel = "A"
                else:
                    channel = None  # Will be assigned dynamically below

                file_info.append((img, channel, style, seed, version))

        # Assign dynamic letters for non-flux styles (SDXL, SVG, etc.)
        # Start after 'D' to avoid collisions with fixed channels
        used_letters = {"A", "B", "C", "D"}
        dynamic_keys = {}
        for i, (img, channel, style, seed, version) in enumerate(file_info):
            if channel is None:
                key = f"{style}_s{seed}" if seed else style
                if key not in dynamic_keys:
                    next_letter = chr(ord("A") + len(used_letters))
                    dynamic_keys[key] = next_letter
                    used_letters.add(next_letter)
                file_info[i] = (img, dynamic_keys[key], style, seed, version)

        # Compute version labels — ensure uniqueness within each channel
        # Files with _vN keep their version. Files without get unique labels.
        max_ver_by_channel = {}
        for _, channel, _, _, version in file_info:
            if channel and version:
                n = int(version.lstrip("v"))
                max_ver_by_channel[channel] = max(max_ver_by_channel.get(channel, 0), n)

        # Count unversioned files per channel to detect collisions
        unversioned_counter = {}  # channel → running counter

        # Build result
        result = {}
        for img, channel, style, seed, version in file_info:
            if not channel:
                continue
            if channel not in result:
                result[channel] = []
            if not version:
                # Use seed as version label if available (e.g. "s42", "s100")
                if seed:
                    version = f"s{seed}"
                else:
                    # No seed, no _vN: assign incremental version after max existing
                    base = max_ver_by_channel.get(channel, 0)
                    cnt = unversioned_counter.get(channel, 0)
                    version = f"v{base + cnt + 1}"
                    unversioned_counter[channel] = cnt + 1
            result[channel].append(
                ImageAsset(
                    path=img,
                    rel=os.path.relpath(img, ROOT),
                    variant=channel,
                    seed=seed,
                    style=style,
                    version=version,
                )
            )

        # Sort by version descending (newest first)
        for letter in result:
            result[letter].sort(key=lambda a: _version_sort_key(a.version), reverse=True)

        return result

    def _discover_episode_images(self, idx: int, shot: Shot) -> dict[str, list[ImageAsset]]:
        """Discover images for episode shots.

        Supports three naming conventions (checked in priority order):
        1. Per-line: line_000_fraise_A.png (1 image per dialogue line, correct speaker)
        2. Per-scene triple: scene_01_A.png, scene_01_B.png, scene_01_C.png
        3. Legacy: scene_01.png + optionB_seeds/scene_01.png
        """
        result = {}
        scene_id = shot.scene_id
        base_dir = self.assets_dir

        # Priority 1: Per-line naming (line_{NNN}_{speaker}_A/B/C.png)
        # Try 1-based first (Zizi Fruits V-C convention, matches batch `i+1`),
        # then 0-based (legacy V-B convention).
        for candidate_idx in (idx + 1, idx):
            line_prefix = f"line_{candidate_idx:03d}_{shot.speaker}"
            line_files = list(base_dir.glob(f"{line_prefix}_[A-F]*.png"))
            if line_files:
                for img in sorted(line_files):
                    rest = img.stem[len(line_prefix) + 1 :]  # "A", "B_v2", etc.
                    channel = rest[0]
                    ver_match = re.search(r"_v(\d+)$", rest)
                    ver = f"v{ver_match.group(1)}" if ver_match else "v1"
                    if channel not in result:
                        result[channel] = []
                    result[channel].append(
                        ImageAsset(
                            path=img,
                            rel=os.path.relpath(img, ROOT),
                            variant=channel,
                            version=ver,
                        )
                    )
                return result

        # Priority 2+3: Scene-based (existing logic)
        prefix = f"scene_{scene_id:02d}"
        abc_files = list(base_dir.glob(f"{prefix}_[A-F].png"))

        if abc_files:
            # New triple-proposal naming: scene_01_A.png, scene_01_B.png, scene_01_C.png
            for img in sorted(base_dir.glob(f"{prefix}_[A-F]*.png")):
                rest = img.stem[len(prefix) + 1 :]  # "A", "B_v2", etc.
                channel = rest[0]  # First char is the channel letter
                ver_match = re.search(r"_v(\d+)$", rest)
                ver = f"v{ver_match.group(1)}" if ver_match else "v1"
                if channel not in result:
                    result[channel] = []
                result[channel].append(
                    ImageAsset(
                        path=img,
                        rel=os.path.relpath(img, ROOT),
                        variant=channel,
                        version=ver,
                    )
                )
            # Also include legacy scene_01.png as a fallback in channel A
            legacy = base_dir / f"{prefix}.png"
            if legacy.exists():
                if "A" not in result:
                    result["A"] = []
                result["A"].insert(
                    0,
                    ImageAsset(
                        path=legacy,
                        rel=os.path.relpath(legacy, ROOT),
                        variant="A",
                        version="v0",
                    ),
                )
        else:
            # Legacy naming: scene_01.png, scene_01_v2.png (all channel A)
            versions = []
            for img in sorted(base_dir.glob(f"{prefix}*.png")):
                rest = img.stem[len(prefix) :]
                ver_match = re.search(r"_v(\d+)$", rest)
                ver = f"v{ver_match.group(1)}" if ver_match else "v1"
                versions.append((ver, img))
            versions.sort(key=lambda x: _version_sort_key(x[0]), reverse=True)
            if versions:
                result["A"] = [
                    ImageAsset(
                        path=img,
                        rel=os.path.relpath(img, ROOT),
                        variant="A",
                        version=ver,
                    )
                    for ver, img in versions
                ]

            # Legacy B/C: optionB_seeds and optionC_poses dirs
            # T7 fix : use scene_id (1-based from shot.scene_id) not idx+1.
            # When a scene contains multiple dialogue lines, all lines share
            # the same scene_id. Previously `idx + 1` advanced per line and
            # silently skipped the B/C variants of lines 2, 3... of a scene.
            #
            # Defensive fallback : some legacy scripts use `id` instead of
            # `scene_id` → script_schema.normalize_script returns Shot with
            # scene_id=0 (default). In that case fall back to `idx + 1` to
            # preserve historical behavior — at worst we get the OLD bug
            # back, never a silent zero-hit glob (`scene_00*.png`).
            scene_for_glob = scene_id if scene_id > 0 else (idx + 1)
            ep_match = re.match(r"(s\d+e\d+)", self.script_name)
            base_ep = ep_match.group(1) if ep_match else self.script_name
            for var_letter, dir_suffix in [("B", "optionB_seeds"), ("C", "optionC_poses")]:
                var_dir = self.pdir / "segments" / f"{base_ep}_{dir_suffix}"
                if var_dir.exists():
                    for img in sorted(var_dir.glob(f"scene_{scene_for_glob:02d}*.png")):
                        if var_letter not in result:
                            result[var_letter] = []
                        result[var_letter].append(
                            ImageAsset(
                                path=img,
                                rel=os.path.relpath(img, ROOT),
                                variant=var_letter,
                            )
                        )

        # Canal F: check tracking for assigned free images.
        # Errors are narrow-scoped + logged via warnings rather than
        # swallowed silently (T8 fix 2026-05-11).
        #
        # Warnings dedup : we cache the parse failure per tracking_path on
        # the AssetDiscovery instance so repeat `get_images()` calls (one
        # per shot in a 100-shot episode) don't emit 100 identical warnings.
        # Path traversal guard : `assigned_free_image` MUST resolve inside
        # ROOT — an absolute or `..`-bearing path is rejected (a malformed
        # tracking.json that pointed at /etc/passwd would currently work
        # because pathlib.Path("/abs") absorbs the rhs in `ROOT / "/abs"`).
        import json as _json
        import warnings as _warnings

        tracking_path = self.pdir / "tracking.json"
        if not tracking_path.exists():
            return result

        # Use instance-level cache so we parse tracking.json once per
        # AssetDiscovery instance and dedup warnings per failing path.
        # Cache values : None (not yet attempted), _TRACKING_CACHE_ERROR
        # sentinel (parse failed, skip), or the parsed dict.
        if self._tracking_cache is None:
            try:
                self._tracking_cache = _json.loads(
                    tracking_path.read_text(encoding="utf-8")
                )
            except (_json.JSONDecodeError, OSError, UnicodeDecodeError) as e:
                _warnings.warn(
                    f"asset_discovery: tracking.json read failed for "
                    f"{tracking_path} : {e!r} — channel F free-image "
                    "lookup skipped for the rest of this run",
                    stacklevel=3,
                )
                self._tracking_cache = _TRACKING_CACHE_ERROR

        if self._tracking_cache is _TRACKING_CACHE_ERROR:
            return result

        try:
            _ep_match = re.match(r"(s\d+e\d+)", self.script_name)
            _ep_key = _ep_match.group(1) if _ep_match else self.script_name
            _line_data = (
                self._tracking_cache.get("episodes", {}).get(_ep_key, {})
                .get("lines", {}).get(str(idx), {})
            )
            assigned = _line_data.get("assigned_free_image", "")
            if assigned:
                # Path traversal guard : reject absolute paths and `..`
                # escapes. `ROOT / "/etc/passwd"` would silently return
                # /etc/passwd via pathlib semantics — must resolve and
                # check containment.
                try:
                    candidate = (ROOT / assigned).resolve()
                    if not candidate.is_relative_to(ROOT.resolve()):
                        _warnings.warn(
                            f"asset_discovery: assigned_free_image "
                            f"escapes ROOT ({assigned!r}) — rejected",
                            stacklevel=3,
                        )
                    elif candidate.exists():
                        result.setdefault("F", []).append(
                            ImageAsset(
                                path=candidate,
                                rel=assigned,
                                variant="F",
                                version="free",
                            )
                        )
                    else:
                        _warnings.warn(
                            f"asset_discovery: assigned_free_image points "
                            f"to missing file {assigned!r} for line {idx} "
                            f"of {self.script_name}",
                            stacklevel=3,
                        )
                except (OSError, ValueError) as e:
                    _warnings.warn(
                        f"asset_discovery: assigned_free_image path "
                        f"resolution failed for {assigned!r}: {e!r}",
                        stacklevel=3,
                    )
        except (KeyError, TypeError, AttributeError) as e:
            _warnings.warn(
                f"asset_discovery: malformed tracking entry for "
                f"{self.script_name} line {idx}: {e!r}",
                stacklevel=3,
            )

        return result

    def _discover_linkedin_images(self, idx: int) -> dict[str, list[ImageAsset]]:
        """Discover selfie images for LinkedIn."""
        result = {}
        selfies = (
            sorted(self.assets_dir.glob("selfie*.jpeg"))
            + sorted(self.assets_dir.glob("selfie*.jpg"))
            + sorted(self.assets_dir.glob("selfie*.png"))
        )
        selfies = [f for f in selfies if "_ltx" not in f.name]
        for i, sf in enumerate(selfies):
            letter = chr(ord("A") + i)
            # Prefer LTX version if exists
            ltx = self.assets_dir / f"{sf.stem}_ltx.png"
            img = ltx if ltx.exists() else sf
            result[letter] = [
                ImageAsset(
                    path=img,
                    rel=os.path.relpath(img, ROOT),
                    variant=letter,
                )
            ]
        return result

    # ── Videos ───────────────────────────────────────────────────────

    def get_videos(self, shot_id: int) -> dict[str, list[VideoAsset]]:
        """Find video variants for a shot. Episode projects only."""
        shots = self.get_shots()
        if shot_id < 1 or shot_id > len(shots):
            return {}
        idx = shot_id - 1
        shot = shots[idx]
        sid = shot.speaker

        result = {}
        # Scan for {NNN}_{speaker}_ltx_*.mp4
        prefix = f"{idx:03d}_{sid}"
        for vid in sorted(self.assets_dir.glob(f"{prefix}*.mp4")):
            # Extract version
            ver_match = re.search(r"_ltx_(v\d+c?|hdc?)", vid.stem)
            if not ver_match and "_ltx." in vid.name:
                ver = "v1"
            elif ver_match:
                ver = ver_match.group(1)
            else:
                continue
            is_clean = "_clean" in vid.stem
            if "A" not in result:
                result["A"] = []
            result["A"].append(
                VideoAsset(
                    path=vid,
                    rel=os.path.relpath(vid, ROOT),
                    variant="A",
                    version=ver,
                    is_clean=is_clean,
                )
            )

        # Deduplicate: prefer _clean over non-clean for same version
        for letter in result:
            by_ver = {}
            for v in result[letter]:
                key = v.version
                if key not in by_ver or v.is_clean:
                    by_ver[key] = v
            result[letter] = sorted(
                by_ver.values(), key=lambda v: _version_sort_key(v.version), reverse=True
            )

        return result

    # ── Audio ────────────────────────────────────────────────────────

    def _build_audio_cache(self) -> dict:
        """Build cache of all per-shot audio files with a single glob.

        Returns dict: {(shot_id, voice_name) -> Path}
        Keeps the latest versioned file per (shot, voice) pair.

        Cache lifetime : one build per AssetDiscovery instance. Repeat
        callers get the cached dict. To force a rebuild (e.g. after
        external file generation), discard the instance.
        """
        if self._audio_cache is not None:
            return self._audio_cache
        import re

        cache = {}
        for f in sorted(self.assets_dir.glob("shot_*_voice_*.wav")):
            m = re.match(r"shot_(\d+)_voice_(.+?)(_v\d+)?\.wav$", f.name)
            if m:
                shot_id = int(m.group(1))
                voice_name = m.group(2)
                cache[(shot_id, voice_name)] = f  # sorted → last wins (highest version)
        self._audio_cache = cache
        return cache

    def get_audio(self, shot_id: int, voice_name: str = None) -> AudioAsset | None:
        """Find audio for a shot. Per-shot if available, else per-line."""
        shots = self.get_shots()
        if shot_id < 1 or shot_id > len(shots):
            return None
        idx = shot_id - 1
        shot = shots[idx]

        # Per-shot audio (microlearning): uses cached glob results
        if voice_name:
            cache = self._build_audio_cache()
            f = cache.get((shot_id, voice_name))
            if f:
                return AudioAsset(path=f, rel=os.path.relpath(f, ROOT), name=voice_name)

        # Episode audio
        # Try V-C convention first: line_{NNN}_{speaker}.wav (1-indexed, matches image naming)
        # then legacy V-B: {NNN}_{speaker}.wav (0-indexed)
        sid = shot.speaker
        for candidate in (
            self.assets_dir / f"line_{idx + 1:03d}_{sid}.wav",  # V-C 1-based
            self.assets_dir / f"{idx:03d}_{sid}.wav",  # V-B legacy 0-based
        ):
            if candidate.exists():
                # Fast duration via file size (24kHz mono 16-bit = 48000 B/s; fallback soundfile)
                try:
                    size = candidate.stat().st_size
                    # WAV header = 44 bytes, then PCM samples
                    dur = max(0.0, (size - 44) / 48000.0)
                except Exception:
                    dur = 0
                return AudioAsset(
                    path=candidate,
                    rel=os.path.relpath(candidate, ROOT),
                    name=sid,
                    duration=round(dur, 2),
                )

        return None

    # ── Voice references ─────────────────────────────────────────────

    def get_voice_refs(self) -> list[VoiceRef]:
        """Find all voice reference files in the assets directory."""
        refs = []
        speaker_colors = {}
        colors = ["#ff6b6b", "#ffe66d", "#a78bfa", "#4ecdc4", "#f59e0b", "#58a6ff"]
        for i, sid in enumerate(self.speakers):
            speaker_colors[sid] = colors[i % len(colors)]

        for f in sorted(self.assets_dir.glob("voice_ref_*.wav")):
            char = f.stem.replace("voice_ref_", "")
            refs.append(
                VoiceRef(
                    path=f,
                    rel=os.path.relpath(f, ROOT),
                    character=char,
                    color=speaker_colors.get(char, "#888"),
                )
            )
        return refs

    # ── Voices (global samples + per-shot detection) ─────────────────

    def get_voices(self) -> list[Voice]:
        """Find all available voice options."""
        voices = []
        voice_dir = self.pdir / "segments" / "voice_samples"
        if not voice_dir.exists():
            return voices

        # Find global samples (excluding clones, refs, archived, and versioned _v1/_v2)
        for f in sorted(voice_dir.glob("*.wav")):
            if "_clone" in f.name:
                continue
            if f.name.startswith("ref_"):
                continue
            if re.search(r"_v\d+\.wav$", f.name):
                continue
            vname_raw = f.stem
            # Derive a short voicename for per-shot lookup
            # e.g., v3_design_podcast_s100 → podcast100
            voicename = vname_raw
            # Strip versioned prefixes: v3_design_, v4_design_, v5_design_, etc.
            voicename = re.sub(r"^v\d+_design_", "", voicename)
            for prefix in ["voice_"]:
                if voicename.startswith(prefix):
                    voicename = voicename[len(prefix) :]
            voicename = voicename.replace("_s", "").replace("_", "")

            # Check if per-shot audio exists for this voice
            has_per_shot = (self.assets_dir / f"shot_01_voice_{voicename}.wav").exists()
            # Also try the raw name as voicename
            if not has_per_shot:
                # Try matching by scanning
                for candidate in self.assets_dir.glob("shot_01_voice_*.wav"):
                    cname = (
                        candidate.stem.split("_voice_")[1] if "_voice_" in candidate.stem else ""
                    )
                    if cname and cname in vname_raw:
                        voicename = cname
                        has_per_shot = True
                        break

            voices.append(
                Voice(
                    name=voicename,
                    display=voicename.replace("_", " ").title(),
                    global_sample=os.path.relpath(f, ROOT),
                    has_per_shot=has_per_shot,
                )
            )
        return voices

    def get_per_shot_audio_map(self, voice_name: str) -> dict[int, str]:
        """Return {shot_id: rel_path} for all per-shot clips of a voice."""
        result = {}
        for f in sorted(self.assets_dir.glob(f"shot_*_voice_{voice_name}.wav")):
            m = re.match(r"shot_(\d+)_voice_", f.name)
            if m:
                result[int(m.group(1))] = os.path.relpath(f, ROOT)
        return result

    # ── LinkedIn cut segments ────────────────────────────────────────

    def get_cut_segments(self) -> list[dict]:
        """For LinkedIn cut mode: return cut segment data with asset paths."""
        cut_dir = self.assets_dir / "cut_segments"
        if not cut_dir.exists():
            return []

        segments_json = cut_dir / "segments.json"
        if not segments_json.exists():
            return []

        segments = json.loads(segments_json.read_text(encoding="utf-8"))
        result = []
        for i, seg in enumerate(segments):
            tts = cut_dir / f"tts_{i:03d}.wav"
            # Auto-discover highest version depadded video
            dep = None
            for v in range(9, -1, -1):
                candidate = cut_dir / f"depadded_{i:03d}_v{v}_clean.mp4"
                if candidate.exists():
                    dep = candidate
                    break
            if not dep or not dep.exists():
                dep = cut_dir / f"depadded_{i:03d}_clean.mp4"
            if not dep.exists():
                dep = cut_dir / f"depadded_{i:03d}.mp4"
            ltx = cut_dir / f"ltx_{i:03d}.mp4"

            result.append(
                {
                    "index": i,
                    "text": seg.get("text", ""),
                    "est_duration": seg.get("est_duration", 0),
                    "tts": os.path.relpath(tts, ROOT) if tts.exists() else None,
                    "video": os.path.relpath(dep, ROOT)
                    if dep.exists()
                    else (os.path.relpath(ltx, ROOT) if ltx.exists() else None),
                    "tts_exists": tts.exists(),
                    "video_exists": dep.exists() or ltx.exists(),
                }
            )
        return result

    # ── Script listing (for sidebar navigation) ──────────────────────

    def list_scripts(self) -> list[dict]:
        """List all scripts in this project for navigation."""
        scripts = []
        seen = set()
        scripts_dir = self.pdir / "scripts"
        files = list(scripts_dir.glob("*.json")) if scripts_dir.exists() else []
        files += list(self.pdir.glob("script_*.json"))

        for sf in sorted(files):
            name = sf.stem.replace("script_", "")
            if name in seen or "optionB" in name or "optionC" in name:
                continue
            # Skip version variants if base exists
            vm = re.match(r"(s\d+e\d+)_v\d+", name)
            if vm and (self.pdir / f"script_{vm.group(1)}.json").exists():
                continue
            seen.add(name)
            try:
                data = json.loads(sf.read_text(encoding="utf-8"))
                title = data.get("title", data.get("author", name))
                status = data.get("status", "")
            except Exception:
                title, status = name, ""
            scripts.append(
                {
                    "name": name,
                    "title": title,
                    "status": status,
                    "active": name == self.script_name,
                }
            )
        return scripts
