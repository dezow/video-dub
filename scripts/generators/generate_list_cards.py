#!/usr/bin/env python3
"""Batch-generate list-cards for a microlearning episode.

Reads the episode's script, extracts every ``technique_intro`` shot (or any
shot tagged as a list-section header), and renders the trio
poster + MP4 + manifest using ``shared.list_card_renderer``.

Default location :
    projects/microlearning_youtube/segments/<episode>/list_cards/

Usage::

    # All techniques of v02 with the default grid pattern
    python scripts/generators/generate_list_cards.py --episode v02_dopamine

    # Try every pattern (smoke test)
    python scripts/generators/generate_list_cards.py --episode v02_dopamine \\
        --pattern grid,dots,diagonal

    # Custom text (single card, ad-hoc)
    python scripts/generators/generate_list_cards.py --text "1. La technique X" \\
        --output-dir /tmp/test --name test1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.list_card_intro_detect import detect_list_card_intros
from shared.list_card_renderer import ListCardSpec, render_list_card

PROJECT_DIR = ROOT / "projects" / "microlearning_youtube"
SCRIPTS_DIR = PROJECT_DIR / "scripts"
SEGMENTS_DIR = PROJECT_DIR / "segments"


# Heuristics to detect a list-card "intro" shot
_NUM_PREFIX_RE = re.compile(r"^\s*(\d+)\s*[\.\):]\s*")            # "1.", "1)", "1:"
_TECHNIQUE_INTRO_RE = re.compile(                                  # "Technique numéro un …"
    r"^(?:technique|étape|raison|secret|astuce|piège|signe|règle|conseil|méthode)\s+"
    r"(?:num[ée]ro\s+)?(?:un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|"
    r"\d+)\b",
    flags=re.IGNORECASE,
)
_NUMBERED_SECTIONS = ("technique_", "etape_", "step_", "raison_")

# Convert "Technique numéro un : le jeûne dopaminergique réaliste."
# into                "1. Le jeûne dopaminergique réaliste."
_FR_NUMERAL = {
    "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
    "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
}
_INTRO_CAPTURE_RE = re.compile(
    r"^(?P<keyword>technique|étape|raison|secret|astuce|piège|signe|règle|conseil|méthode)\s+"
    r"(?:num[ée]ro\s+)?(?P<num>un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|\d+)\s*"
    r"[:\-—]\s*(?P<rest>.+)$",
    flags=re.IGNORECASE,
)


def _normalize_to_short_label(idx: int, text: str) -> str:
    """Turn the verbose script line into a punchy "N. Title" form.

    Examples
    --------
    "Technique numéro un : le jeûne dopaminergique réaliste."
        → "1. Le jeûne dopaminergique réaliste"
    "1. La règle des 5 minutes."
        → "1. La règle des 5 minutes"
    Anything else  → "N. <text>"  using the discovered idx.

    Always strips the trailing period (list-card titles read better without
    it — they're titles, not full sentences).
    """
    text = text.strip()
    m = _INTRO_CAPTURE_RE.match(text)
    if m:
        # Take the captured number if explicit (digit), else use idx
        raw_num = m.group("num").lower()
        num = _FR_NUMERAL.get(raw_num, idx) if raw_num.isalpha() else int(raw_num)
        rest = m.group("rest").strip()
        # Capitalize first letter only ("le jeûne…" → "Le jeûne…")
        if rest:
            rest = rest[0].upper() + rest[1:]
        result = f"{num}. {rest}"
    elif _NUM_PREFIX_RE.match(text):
        result = text  # already in "N." form
    else:
        result = f"{idx}. {text}"
    # Strip trailing period (list-card titles aren't full sentences)
    return result.rstrip(".")


def _extract_list_cards(script: dict) -> list[dict]:
    """Detect list-card intro shots. Three layers (in order of priority) :

    1. Explicit ``"is_list_card": true`` in the shot.
    2. First shot of every section named `technique_<N>`, `etape_<N>`, etc.
    3. Any shot whose text starts with "Technique numéro un", "1.", "Étape 1",
       etc. (regex match).
    """
    out = []
    seq = 0
    sections_seen: set[str] = set()
    for shot in script.get("shots", []):
        text = (shot.get("text") or "").strip()
        if not text:
            continue
        section = shot.get("section", "")
        is_card = False
        if shot.get("is_list_card"):
            is_card = True
        elif (any(section.startswith(p) for p in _NUMBERED_SECTIONS)
              and section not in sections_seen):
            is_card = True
            sections_seen.add(section)
        elif _NUM_PREFIX_RE.match(text) or _TECHNIQUE_INTRO_RE.match(text):
            is_card = True
        if is_card:
            seq += 1
            out.append({
                "idx": seq,
                "shot_id": shot.get("id"),
                "text": text,
                "section": section,
            })
    return out


def _build_spec(text: str, *, pattern: str = "grid",
                accent: str = "#FF6A00",
                bg: str = "#131312",
                line: str = "#3a3a3a",            # lighter than before (#262626 → #3a3a3a)
                text_color: str = "#FFFFFF",
                size: tuple[int, int] = (1920, 1080),
                duration_s: float = 8.0,           # slow + calm by default
                fps: int = 30) -> ListCardSpec:
    return ListCardSpec(
        text=text,
        pattern=pattern,
        accent_color=accent,
        bg_color=bg,
        line_color=line,
        text_color=text_color,
        size=size,
        fps=fps,
        duration_s=duration_s,
        pattern_period_px=120,
        pattern_speed_px_per_loop=120,  # one tile per loop = seamless
        pattern_angle_deg=20.0,         # slight diagonal, less mechanical
    )


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--episode", help="Episode id, e.g. v02_dopamine")
    p.add_argument("--text", help="Single card text (overrides --episode)")
    p.add_argument("--name", help="Output basename (default = derived from idx)")
    p.add_argument("--output-dir", help="Override output dir")
    p.add_argument("--pattern", default="grid",
                   help="Comma-separated pattern names. Default: grid (validated DA). "
                        "Other sober originals: drift_dots, concentric_rings, "
                        "constellation, topo_contours, soft_grid_dots. "
                        "SMM-derivative: dots, diagonal, hexagons, waves, crosses.")
    p.add_argument("--accent", default="#FF6A00")
    p.add_argument("--bg", default="#131312")
    p.add_argument("--line", default="#262626")
    p.add_argument("--text-color", default="#FFFFFF")
    p.add_argument("--size", default="1920x1080", help="WxH (default 1920x1080)")
    p.add_argument("--duration", type=float, default=8.0,
                   help="Loop duration in seconds (default 8.0 — slow & calm)")
    p.add_argument("--fps", type=int, default=30)
    args = p.parse_args()

    w, h = (int(x) for x in args.size.split("x"))
    patterns = [pat.strip() for pat in args.pattern.split(",") if pat.strip()]

    if args.text:
        cards = [{
            "idx": 1,
            "shot_id": None,
            "text": args.text,
            "section": "ad-hoc",
        }]
    elif args.episode:
        script_path = SCRIPTS_DIR / f"script_{args.episode}.json"
        if not script_path.exists():
            sys.exit(f"Script not found: {script_path}")
        script = json.loads(script_path.read_text())
        # Use the SHARED strict detector (single source of truth).
        # The earlier `_extract_list_cards` (kept below for ad-hoc use)
        # combined section-name detection + regex which produced false
        # positives on filler shots like v06 #95 "Andrew Huberman…" or
        # v07 #32 "Un étudiant en médecine…". The strict detector
        # requires the shot text to start with the keyword (technique /
        # étape / règle / etc.) — audited zero false positives across
        # v02-v07 (2026-05-10).
        intros = detect_list_card_intros(script)
        if not intros:
            sys.exit(f"No list-cards detected in {args.episode}. Make sure "
                     "intro shots start with 'Technique numéro N :', "
                     "'Étape N :', or similar.")
        # Map to the legacy `cards` shape (idx + shot_id + text + section)
        # so the rendering loop below stays unchanged. Note `idx` here
        # comes from the strict detector's text-extracted N (not seq) —
        # so v06 with a Huberman filler doesn't bump the real tech 4.
        cards = [
            {"idx": i["n"], "shot_id": i["shot_id"], "text": i["text"],
             "section": i["section"], "short_label": i["short_label"]}
            for i in intros
        ]
    else:
        sys.exit("Pass --episode <ep> or --text '…'")

    if args.output_dir:
        out_dir = Path(args.output_dir)
    elif args.episode:
        out_dir = SEGMENTS_DIR / args.episode / "list_cards"
    else:
        sys.exit("Pass --output-dir when using --text")

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output → {out_dir}")
    print(f"Patterns : {patterns}")
    print(f"Cards : {len(cards)}")

    for c in cards:
        # `short_label` comes from the strict detector and already strips
        # the "Et " prefix and the "Technique numéro X :" boilerplate.
        # For ad-hoc paths (no detector hit) fall back to legacy normaliser.
        c["text"] = c.get("short_label") or _normalize_to_short_label(c["idx"], c["text"])
        for pat in patterns:
            base = args.name or f"technique_{c['idx']}"
            if len(patterns) > 1:
                base = f"{base}_{pat}"
            spec = _build_spec(
                text=c["text"], pattern=pat,
                accent=args.accent, bg=args.bg,
                line=args.line, text_color=args.text_color,
                size=(w, h), duration_s=args.duration, fps=args.fps,
            )
            paths = render_list_card(spec, out_dir, name=base)
            print(f"  ✓ {base:30}  {paths['video'].stat().st_size//1024}K mp4")

    return 0


if __name__ == "__main__":
    sys.exit(main())
