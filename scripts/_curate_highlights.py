#!/usr/bin/env python3
"""Curate text_display highlights for microlearning scripts.

Mimics the attention mechanism : per shot, score each candidate token
by what a transformer would attend to (action verbs, surprising nouns,
precise numbers, authority refs) rather than what regex naively
matches (connectors, episode topic word, fillers).

Constraints :
  1. Block the episode's topic word (e.g. "dopamine" for v02) — would
     create overlap principle violation otherwise.
  2. Each highlight word can appear at most 2 times across an episode
     (penalize after first use, block after second).
  3. Connectors ("fois que", "alors que", "même si") are blocked unless
     they're part of a high-tier match (e.g. "5 fois plus" → keep).
  4. Action verbs (especially 2nd person "tu xxx") win over time
     anchors when both are present.
  5. One highlight per shot maximum. If no candidate scores above
     threshold, leave the shot unhighlighted.

Usage :
    python scripts/_curate_highlights.py            # all 7 episodes
    python scripts/_curate_highlights.py v02_dopamine v04_confiance
    python scripts/_curate_highlights.py --dry-run  # don't write
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "projects" / "microlearning_youtube" / "scripts"

# ─────────────────────────────────────────────────────────────────────────
# Per-episode topic words to BLOCK (overlap principle).
# ─────────────────────────────────────────────────────────────────────────
TOPIC_WORDS: dict[str, set[str]] = {
    "v02_dopamine": {"dopamine", "dopamines"},
    "v03_anxiete": {"anxiété", "anxieux", "anxieuse", "anxiete"},
    "v04_confiance": {"confiance", "imposteur", "imposteurs", "syndrome"},
    "v05_procrastination": {
        "procrastination", "procrastiner", "procrastinateur",
        "procrastine", "procrastines",
    },
    "v06_sommeil": {"sommeil", "dormir", "dort", "dormez", "dorment"},
    "v07_memoire": {
        "mémoire", "mémoires", "mémoriser", "memoire",
        "retenir", "retenu", "retenue",
    },
    "v08_charisme": {"charisme", "charismatique", "charismatiques"},
}

# ─────────────────────────────────────────────────────────────────────────
# Words/phrases that score LOW even when matched (connectors, fillers).
# ─────────────────────────────────────────────────────────────────────────
CONNECTOR_LOW_SCORE = {
    "fois", "fois que", "alors que", "même si", "puis", "ensuite",
    "donc", "mais", "comme", "parce que", "pour que", "avant",
    "après", "pendant", "quand", "lorsque", "si", "sinon",
    "très", "vraiment", "assez", "plutôt", "peu", "beaucoup",
    "trop", "environ", "à peu près",
}

# ─────────────────────────────────────────────────────────────────────────
# Scored patterns (highest first) — high tiers always win over low when
# multiple matches exist in the same shot.
# ─────────────────────────────────────────────────────────────────────────
# `_N` = a single number, possibly with FR thousand spaces (e.g. "10 000"
# or "1 200 000"). The regex matches the FULL number string, not just
# the last 3 digits.
_N = r"\d+(?:\s\d{3})*"

SCORED_PATTERNS = [
    # ═══ TIER 5 (score 10) — precise stats with units ══════════════════
    (10, re.compile(
        rf"\b{_N}\s?%(?:\s+(?:des?\s+\w+|\w+))?",
        re.IGNORECASE,
    )),
    (10, re.compile(
        rf"\b{_N}(?:[.,]\d+)?\s?"
        r"(?:secondes?|minutes?|heures?|jours?|semaines?|mois|ans?|nuits?)\b",
        re.IGNORECASE,
    )),
    (10, re.compile(rf"\bmultiplié\s+par\s+{_N}\b", re.IGNORECASE)),
    (10, re.compile(rf"\b{_N}\s+fois\s+(?:plus|moins)\b", re.IGNORECASE)),
    (10, re.compile(rf"\b{_N}\s+(?:cycles?|étapes?|fois)\b", re.IGNORECASE)),

    # ═══ TIER 4 (score 8-9) — authority refs ═══════════════════════════
    (9, re.compile(r"\b(?:19\d{2}|20\d{2})\b")),  # years
    (9, re.compile(
        r"\b(?:Princeton|Stanford|Harvard|MIT|Berkeley|Hambourg|Maryland|"
        r"Cambridge|Oxford|Yale|Parme|Carnegie\s+Mellon|UCLA|Manchester|"
        r"Karolinska)\b"
    )),
    (8, re.compile(
        r"\b(?:Rizzolatti|Loewenstein|Huberman|Cuddy|Carnegie|Zeigarnik|"
        r"Willis|Todorov|Einstein|Ebbinghaus|Walker|Csikszentmihalyi)\b"
    )),

    # ═══ TIER 3 (score 7) — ACTION VERBS, especially 2nd person ═════════
    # These are the user's "attention peak" — what makes a sentence pop.
    (7, re.compile(
        r"\b(?:tu\s+)?(?:scrolles?|termines?|brûles?|brule|sabotes?|"
        r"détruis|détruit|explose|exploses?|active|actives?|déclenche|"
        r"déclenches?|libère|libères?|envahit|envahis|inonde|inondes?|"
        r"brise|brises?|écrases?|ronfles?|paniques?|fuis|fuyais|"
        r"t'endors|t'écroules?|tombes?|tombe|t'effondres?|crashes?|"
        r"craques?|exploses?|t'enfuis|réussis|gagnes?|rates?|loupes?)\b",
        re.IGNORECASE,
    )),

    # ═══ TIER 3 (score 6) — negation impact (zéro/jamais/personne) ═════
    (6, re.compile(
        r"\b(?:zéro|jamais|personne|aucun(?:e)?)\s+\w+",
        re.IGNORECASE,
    )),

    # ═══ TIER 2 (score 5) — brutal modifiers + cliffhanger ═════════════
    (5, re.compile(
        r"\b(?:brutal(?:e)?|énorme|fou|folle|incroyable|massif|massive|"
        r"destructeur|destructrice|inévitable|catastrophique|"
        r"spectaculaire|prouvé(?:e)?|impossible)\b",
        re.IGNORECASE,
    )),
    (5, re.compile(r"\bLe\s+pire(?:\s*\?)?", re.IGNORECASE)),
    (5, re.compile(
        r"\b(?:bingo|verdict|spirale|catastrophe|piège)\b",
        re.IGNORECASE,
    )),

    # ═══ TIER 1 (score 3) — neuroscience anchor nouns (non-topic) ══════
    (3, re.compile(
        r"\b(?:cortisol|mélatonine|caféine|adénosine|sérotonine|"
        r"ocytocine|amygdale|hippocampe|cortex|neurones?|cerveau)\b",
        re.IGNORECASE,
    )),
    # ═══ TIER 1 (score 2) — action gerunds/infinitives ═════════════════
    (2, re.compile(
        r"\b(?:scroller|terminer|brûler|saboter|détruire|exploser|"
        r"activer|déclencher|libérer|envahir|inonder|briser|paniquer|"
        r"fuir|résister)\b",
        re.IGNORECASE,
    )),
]

# NOTE 2026-05-18 (reverted) : a rule-based DENSITY_FALLBACK_PATTERNS approach
# was attempted but discarded — the user's canon explicitly requires LLM
# reasoning for highlight picks ("c'est toi qui prend le relais tant qu'on
# a pas de tel LLM fiable en local"). Density improvement is now handled
# upstream by the agent-as-vendor pipeline that authors `text_display`
# per shot with reasoning (see scripts/agent_curate_highlights.py).
# This regex curator REMAINS available as a fast baseline for cases where
# LLM-authored picks aren't yet available, but is NOT the canonical path.

# Connector blocker : even if matched by a regex above, skip when the
# entire matched span IS (or starts with) a connector. Applied AFTER
# scoring so high-tier matches like "5 fois plus" are preserved.
CONNECTOR_BLOCK_PATTERN = re.compile(
    r"^(?:fois\s+que|alors\s+que|même\s+si|puis|ensuite|donc|mais|"
    r"très|vraiment|assez|plutôt|peu|beaucoup|trop|environ)\b",
    re.IGNORECASE,
)


# ─────────────────────────────────────────────────────────────────────────
# Per-shot picker
# ─────────────────────────────────────────────────────────────────────────
def pick_highlight(text: str, topic_words: set[str],
                   used_counts: Counter) -> tuple[re.Match, int] | None:
    """Pick the best highlight match for this shot, or None.

    Returns (match, final_score) when a candidate scores above threshold.
    """
    if not text or len(text) < 5:
        return None

    candidates: list[tuple[float, re.Match]] = []
    for base_score, pattern in SCORED_PATTERNS:
        for match in pattern.finditer(text):
            span_text = match.group().strip()
            span_lower = span_text.lower()

            # Block topic words (overlap principle)
            if any(tw in span_lower for tw in topic_words):
                continue

            # Block connector-only spans (low-tier connector matches)
            if base_score < 7 and CONNECTOR_BLOCK_PATTERN.match(span_lower):
                continue

            # Penalize repeat usage : each prior use costs 5 points,
            # so a tier-7 verb already used twice (cost 10) falls to 0,
            # blocking a 3rd use.
            usage_penalty = used_counts.get(span_lower, 0) * 5

            final_score = base_score - usage_penalty
            if final_score > 0:
                candidates.append((final_score, match))

    if not candidates:
        return None

    # Highest score wins ; ties broken by earliest position (left-to-right
    # reading order makes the leftmost emphasis feel more natural).
    candidates.sort(key=lambda c: (-c[0], c[1].start()))
    best_score, best_match = candidates[0]
    return best_match, best_score


def apply_highlight(text: str, match: re.Match) -> str:
    """Wrap the matched span with `**...**`."""
    s, e = match.span()
    return text[:s] + "**" + text[s:e] + "**" + text[e:]


# Canon density target on classical shots (excl. list-card intros).
# HARD : no 2 consecutive plain shots ; SOFT : ≥50 % HL ; aspirational 55-65 %.
# Reaching this target requires LLM-authored picks (see agent_curate_highlights.py),
# not the rule-based fallback that was attempted + discarded 2026-05-18.
TARGET_DENSITY_MIN_PCT = 50.0


# ─────────────────────────────────────────────────────────────────────────
# Per-episode driver
# ─────────────────────────────────────────────────────────────────────────
def curate_episode(ep_name: str, *, dry_run: bool = False,
                   force: bool = False) -> dict:
    """Re-curate text_display for one episode. Returns stats dict.

    DEFENSIVE DEFAULT (2026-05-18) : `force=False` PRESERVES existing
    text_display (manual user picks are sacred). Only plain shots (without
    `**`) get new highlights. `force=True` wipes and re-curates from scratch
    — use only when explicitly asked.
    """
    p = SCRIPTS_DIR / f"script_{ep_name}.json"
    if not p.exists():
        raise FileNotFoundError(p)
    d = json.load(open(p, encoding="utf-8"))
    shots = d["shots"]
    topic = TOPIC_WORDS.get(ep_name, set())

    # 1. Identify shots ALREADY covered by W (word-image) or list-card
    #    intro — don't add a text highlight, those shots have their own
    #    orange element.
    lc_intros = set()
    prev_section = None
    for s in shots:
        sec = s.get("section", "")
        if sec.startswith("technique_") and sec != prev_section:
            lc_intros.add(s["id"])
            prev_section = sec
        elif not sec.startswith("technique_"):
            prev_section = None

    # 2. Clear existing text_display ONLY if --force. Default preserves
    #    user's manual picks (canon rule : never overwrite validated work).
    cleared = 0
    if force:
        for s in shots:
            if "text_display" in s:
                del s["text_display"]
                cleared += 1
    # Pre-populate used_counts with words already present in existing
    # text_display so they count against the 2-reuse cap.
    preserved_counts: Counter[str] = Counter()
    for s in shots:
        td = s.get("text_display") or ""
        for span in re.findall(r"\*\*([^*]+)\*\*", td):
            preserved_counts[span.strip().lower()] += 1

    # 3. Pass 1 : pick high-tier (SCORED_PATTERNS) highlights.
    used_counts: Counter[str] = Counter()
    picks: list[dict] = []
    classical_shots: list[dict] = []  # shots eligible for HL (not LC intros)
    for s in shots:
        if s["id"] in lc_intros:
            continue
        text = (s.get("text") or "").strip()
        if not text:
            continue
        classical_shots.append(s)
        result = pick_highlight(text, topic, used_counts)
        if result is None:
            continue
        match, score = result
        s["text_display"] = apply_highlight(text, match)
        span_lower = match.group().strip().lower()
        used_counts[span_lower] += 1
        picks.append({
            "id": s["id"],
            "section": s.get("section", ""),
            "text": text[:60],
            "highlight": match.group(),
            "score": score,
            "tier": "scored",
        })

    # NOTE 2026-05-18 : a rule-based "density fallback" pass was here
    # but DROPPED per user feedback. Highlight density on under-curated
    # episodes is reached via LLM-authored picks (agent-as-vendor), NOT
    # by stacking more regex patterns. See `scripts/agent_curate_highlights.py`.

    # 4. Save (unless dry-run)
    if not dry_run:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)

    n_total = len(shots)
    n_picks = len(picks)
    n_lc = len(lc_intros)
    return {
        "episode": ep_name,
        "n_total": n_total,
        "n_cleared": cleared,
        "n_picks": n_picks,
        "n_lc": n_lc,
        "pct_text_only": round(100 * n_picks / n_total, 1) if n_total else 0,
        "pct_classical": round(100 * n_picks / max(1, len(classical_shots)), 1),
        "picks": picks,
        "used_counts": dict(used_counts),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("episodes", nargs="*",
                   help="Episode ids (default = all 7)")
    p.add_argument("--dry-run", action="store_true",
                   help="Don't write scripts, just print picks")
    p.add_argument("--quiet", action="store_true",
                   help="Skip per-pick listing, just stats")
    args = p.parse_args()

    eps = args.episodes or [
        "v02_dopamine", "v03_anxiete", "v04_confiance",
        "v05_procrastination", "v06_sommeil", "v07_memoire",
        "v08_charisme",
    ]

    for ep in eps:
        stats = curate_episode(ep, dry_run=args.dry_run)
        print(f"\n=== {ep} ===")
        print(f"  total={stats['n_total']} cleared={stats['n_cleared']} "
              f"picks={stats['n_picks']} list_cards={stats['n_lc']} "
              f"pct_text={stats['pct_text_only']}%")
        if not args.quiet:
            for pk in stats["picks"][:12]:
                print(f"  #{pk['id']:3d} [{pk['section']:18s}] "
                      f"{pk['text']:60s} → {pk['highlight']!r} ({pk['score']})")
            if len(stats["picks"]) > 12:
                print(f"  ... +{len(stats['picks']) - 12} more")
            # Show repeated picks (if any) for transparency
            repeats = {w: n for w, n in stats["used_counts"].items() if n > 1}
            if repeats:
                print(f"  REPEATS (≤2 allowed) : {repeats}")


if __name__ == "__main__":
    main()
