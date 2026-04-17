"""Regression test: text_splitter must never end a segment with ':'.

The Mounir Finary post (with its list of features) is the canonical failing case.
Before the fix, segments.json ended segment 1 with "...communauté Finary:" and
started segment 2 with "Ajout de la vue...", breaking the narrative.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.text_splitter import (
    split_text_for_cut,
    _split_rule_based,
    _fix_colon_endings,
)

MOUNIR_TEXT = (
    "Ma priorité ce trimestre : fiabiliser le suivi de patrimoine sur Finary. "
    "Pour cela nous allons construire un système agnostique permettant de créer "
    "des transactions manuelles même lorsque la synchronisation est capricieuse. "
    "C'est notre priorité immédiate. Il permettra notamment de sortir des "
    "fonctionnalités très attendues par la communauté Finary: Ajout de la vue "
    "par classe d'actifs et par enveloppe. Historique de patrimoine qui "
    "retracera l'ensemble de vos investissements. Différentiation l'apport et "
    "la performance et calcul des performances réalisées. Affichage des intérêt "
    "versés au bon endroit. Ajout d'indicateurs comme le TRI ou le CAGR. "
    "C'est également la fondation nécessaire pour ajouter la gestion de la "
    "fiscalité, et l'accompagnement par un agent IA."
)


def _assert_no_colon_ending(segments, label):
    for i, seg in enumerate(segments):
        text = seg["text"] if isinstance(seg, dict) else seg
        assert not text.rstrip().endswith(":"), (
            f"[{label}] segment {i} ends with ':' — {text!r}"
        )


def test_rule_based_no_colon_ending():
    raw = _split_rule_based(MOUNIR_TEXT, 90, 300)
    _assert_no_colon_ending(raw, "rule_based")


def test_fix_colon_endings_merges():
    bad = [
        "Une intro qui se termine par un deux-points:",
        "Premier item. Deuxième item.",
    ]
    fixed = _fix_colon_endings(bad, 300)
    assert len(fixed) == 1
    assert fixed[0].startswith("Une intro")
    assert fixed[0].rstrip().endswith(".")


def test_full_pipeline_fallback_only():
    segments = split_text_for_cut(
        MOUNIR_TEXT, min_seconds=6, max_seconds=20,
        model="nonexistent-model-to-force-fallback",
        host="http://localhost:1",
    )
    _assert_no_colon_ending(segments, "full_pipeline_fallback")
    assert all("text" in s and "est_duration" in s for s in segments)


if __name__ == "__main__":
    test_rule_based_no_colon_ending()
    print("OK — rule_based produces no colon-ending")
    test_fix_colon_endings_merges()
    print("OK — _fix_colon_endings merges correctly")
    test_full_pipeline_fallback_only()
    print("OK — full pipeline (with fallback) produces no colon-ending")
    print("\nAll text_splitter regression tests passed.")
