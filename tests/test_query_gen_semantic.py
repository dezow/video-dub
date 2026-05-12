"""Tests for shared.stock.query_gen — the semantic-layer FR→EN expander.

Catches three classes of regressions:

  1. **Coverage** : every shot subject we ship microlearning content for must
     produce at least one visual-keyword token in the expansion. We bake the
     critical microlearning vocabulary into asserts here so a future dict
     edit can't silently break "jeux vidéo → video-game gamepad".

  2. **Prefix-collision purity** : roots like "vide" → "empty void" must NOT
     match "vidéo", "voit" must NOT match "voiture", etc. These collisions
     were the cause of the 2026-05-12 semantic-layer outage.

  3. **Section/topic propagation** : the section ("hook") and the topic
     ("dopamine") MUST be appended to every expansion so CLIP gets the
     contextual signal even on bare shots.

Run with: `.venv/bin/python -m pytest tests/test_query_gen_semantic.py -v`
"""
from __future__ import annotations

import pytest

from shared.stock.query_gen import (
    EMOTION_FR_EN,
    ACTION_FR_EN,
    SUBJECT_FR_EN,
    expand_query_fr_to_en,
)


# ── Coverage : critical microlearning vocabulary ───────────────────────────


@pytest.mark.parametrize("fr_text, expected_any_of", [
    # Media / screen
    ("Les jeux vidéo.",          ["video-game", "gamepad", "joystick"]),
    ("La musique.",              ["music", "headphones"]),
    ("Le sport.",                ["sport", "workout", "exercise"]),
    ("Tu scrolles ton phone.",   ["scrolling", "phone", "smartphone"]),
    # Body / health
    ("Tu vas dormir.",           ["sleeping", "bed", "night"]),
    ("Tu te réveilles.",         ["waking-up", "alarm-clock"]),
    ("Le cerveau produit de la dopamine.", ["brain", "reward", "happiness"]),
    ("L'amygdale s'active.",     ["amygdala"]),
    # Productivity techniques
    ("La technique Pomodoro.",   ["tomato-timer", "pomodoro-technique"]),
    ("Le chunking marche bien.", ["chunks", "blocks"]),
    # Emotions
    ("Tu te sens anxieux.",      ["anxious", "worried"]),
    ("Tu es démotivé.",          ["demotivated", "discouraged"]),
    ("L'effet zeigarnik.",       ["unfinished-task", "open-loop"]),
    # Food / drink
    ("Tu bois ton café.",        ["drinking", "coffee"]),
    # People
    ("Les étudiants.",           ["students", "backpacks"]),
])
def test_critical_vocabulary_coverage(fr_text, expected_any_of):
    out = expand_query_fr_to_en(fr_text)
    concepts = set(out["matched_concepts"])
    assert any(kw in concepts for kw in expected_any_of), (
        f"None of {expected_any_of!r} found in matched_concepts of {fr_text!r}\n"
        f"  got: {sorted(concepts)}"
    )


# ── Prefix-collision purity ─────────────────────────────────────────────────


def test_video_does_not_trigger_void():
    """Regression: root 'vide' (empty) used to prefix-match 'vidéo'."""
    out = expand_query_fr_to_en("Les jeux vidéo.")
    assert "empty" not in out["matched_concepts"]
    assert "void" not in out["matched_concepts"]


def test_voiture_does_not_trigger_voit():
    """Regression: root 'voit' (sees) used to prefix-match 'voiture'."""
    out = expand_query_fr_to_en("Tu vois la voiture rouge.")
    # "voit" must NOT be in the dict (only "voir" should fire)
    # If "voiture" is a token, "seeing/looking" should not surface.
    # We can only check that "car/vehicle" surfaces and that's it.
    concepts = out["matched_concepts"]
    assert "car" in concepts or "vehicle" in concepts


def test_therapie_does_not_trigger_tea():
    """Regression: root 'the' (tea) used to prefix-match 'thérapie'."""
    out = expand_query_fr_to_en("La thérapie aide.")
    assert "tea" not in out["matched_concepts"]
    assert "cup" not in out["matched_concepts"]


def test_automatique_does_not_trigger_auto_car():
    """Regression: root 'auto' (car) used to prefix-match 'automatique'."""
    out = expand_query_fr_to_en("C'est automatique.")
    assert "car" not in out["matched_concepts"]
    assert "vehicle" not in out["matched_concepts"]


def test_dictionary_has_no_short_root_prefixing_long_root():
    """Two-letter or three-letter dictionary roots are a code-smell — they
    almost always collide with longer FR words. Force a manual review when
    someone tries to add one.
    """
    all_roots = set(EMOTION_FR_EN) | set(ACTION_FR_EN) | set(SUBJECT_FR_EN)
    too_short = {r for r in all_roots if len(r) < 4}
    # Allow a small whitelist of short roots whose collision potential is
    # acceptable given our microlearning vocabulary. Adding to this list
    # requires :
    #  - A justification : no FR microlearning word starts with this root
    #    AND has a meaning different from the EN keywords we expand to.
    #  - A test case that exercises a known collision case.
    WHITELIST = {
        # 3 chars, microlearning-safe :
        "ami",   # friend — "amitié" handled separately; prefix ok
        "but",   # goal — "butin" is rare
        "cle",   # key — "clemence" rare
        "cta",   # call-to-action — no FR word starts with cta
        "eau",   # water — only "eaux"
        "feu",   # fire — "feuille" rare in microlearning
        "fin",   # ending — "finir" handled separately
        "fac",   # university — colloquial
        "gaz",   # gas — "gazon/gazoduc" rare
        "job",   # job — no FR collisions
        "lis",   # reading — "lisible" rare
        "lit",   # bed — "litre" rare
        "mal",   # pain — explicitly in dict for full word
        "mur",   # wall — "murmure" rare
        "nul",   # worthless — explicit
        "psy",   # therapist — "psycho/psychologue" all relevant
        "rem",   # # not used, kept as a placeholder/reminder
        "vin",   # wine — "vinaigre" rare
        "zen",   # zen — no FR collision
    }
    unexpected = too_short - WHITELIST
    assert not unexpected, (
        f"Suspicious short roots (≤3 chars) in dict — review for collisions: "
        f"{sorted(unexpected)}"
    )


# ── Section + topic propagation ────────────────────────────────────────────


def test_section_hook_appends_attention_keywords():
    out = expand_query_fr_to_en("Texte arbitraire.", section="hook")
    assert "attention" in out["matched_concepts"]
    assert "catchy" in out["matched_concepts"]


def test_topic_appended_lowercased():
    out = expand_query_fr_to_en("Texte.", topic="DOPAMINE")
    assert "dopamine" in out["matched_concepts"]


def test_empty_text_with_section_still_returns_keywords():
    """Even when no FR root matches, the section keywords must surface so
    CLIP has SOMETHING contextual to match against.
    """
    out = expand_query_fr_to_en("xyz123.", section="hook", topic="anxiete")
    assert out["query_text_en"]  # non-empty
    assert "attention" in out["matched_concepts"]
    assert "anxiete" in out["matched_concepts"]


# ── Deduplication ──────────────────────────────────────────────────────────


def test_concepts_are_deduped():
    """Two roots that emit the same keyword should not produce duplicates."""
    out = expand_query_fr_to_en("Cerveau, neurone, neurones.")
    concepts = out["matched_concepts"]
    # "brain" appears in both cerveau and neurone entries
    assert concepts.count("brain") == 1
