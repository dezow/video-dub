"""Generate English keyword queries from a French shot text.

Uses a tiny rule-based prelim + can be enriched with an LLM later.
For MVP: extract emotion / action / subject tokens via keyword tables.
"""
from __future__ import annotations

import re
import unicodedata


def _strip_accents(text: str) -> str:
    """Strip combining accents: réveilles → reveilles."""
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


# French → English keyword maps. Sparse, manual, focused on microlearning
# vocabulary (psy/neuro/productivity).
EMOTION_FR_EN = {
    "envie": "wanting motivation desire",
    "fatigu": "tired exhausted fatigue",
    "epuis": "exhausted burnout drained",
    "stress": "stressed anxious worried",
    "anxieu": "anxious worried fearful",
    "anxiete": "anxiety stress overwhelmed",
    "peur": "fear scared afraid",
    "angoiss": "anxiety distressed worried",
    "decourage": "discouraged disappointed sad",
    "deprime": "depressed sad gloomy",
    "tris": "sad unhappy gloomy",
    "happy": "happy joyful smiling",
    "heureu": "happy joyful smiling",
    "joie": "joy happiness celebration",
    "content": "happy satisfied",
    "fier": "proud confident achievement",
    "confian": "confident self-esteem strong",
    "imposteu": "impostor syndrome doubt insecure",
    "doute": "doubt uncertain hesitating",
    "honte": "shame embarrassed guilty",
    "colere": "angry furious frustrated",
    "frust": "frustrated annoyed angry",
    "ennui": "bored bored disengaged",
    "surpr": "surprised shocked amazed",
    "etonn": "surprised amazed astonished",
    "calm": "calm peaceful relaxed",
    "detendu": "relaxed at-ease calm",
    "concentr": "focused concentration thinking",
    "reflechi": "thinking pondering reflecting",
    "motiv": "motivated determined energized",
    "demotiv": "demotivated discouraged tired",
    "energie": "energy energetic active",
    "lent": "slow procrastination lazy",
    "procrastin": "procrastination delay avoidance",
    "panique": "panic frantic overwhelmed",
}

ACTION_FR_EN = {
    "reveille": "waking-up morning bed",
    "endor": "sleeping bed rest",
    "dormir": "sleeping sleep bed night",
    "scroll": "scrolling phone social-media",
    "scroller": "scrolling phone social-media",
    "telephone": "phone smartphone mobile",
    "ecran": "screen device monitor",
    "regarde": "looking watching staring",
    "respir": "breathing meditation calm",
    "medit": "meditation mindfulness yoga",
    "court": "running active workout",
    "marche": "walking moving outside",
    "travail": "working office desk laptop",
    "etude": "studying student books",
    "lire": "reading book thinking",
    "ecri": "writing journal notebook",
    "parle": "talking speaking conversation",
    "ecoute": "listening hearing focus",
    "mange": "eating food meal",
    "boire": "drinking water cup coffee",
    "termine": "finishing completion done achievement",
    "commence": "starting beginning launch",
    "rate": "fail mistake error",
    "reuss": "success achievement victory",
    "echec": "failure mistake disappointment",
    "casser": "breaking habit pattern change",
    "casser-habitude": "breaking-habit change pattern",
    "construire": "building creating making",
    "apprend": "learning study brain growth",
    "memoir": "memory remembering brain",
    "oubli": "forgetting losing-memory",
    "decision": "decision choice path",
    "choix": "choice decision options",
}

SUBJECT_FR_EN = {
    "cerveau": "brain neurons thinking",
    "cortex": "brain neurons neocortex",
    "neurone": "neurons brain cells synapse",
    "dopamine": "reward brain happiness pleasure",
    "cortisol": "stress hormone anxiety",
    "amygdale": "fear brain alarm",
    "habitude": "habit routine ritual",
    "rituel": "ritual routine habit",
    "objectif": "goal target achievement",
    "succes": "success achievement victory",
    "echec": "failure mistake disappointment",
    "temps": "time clock hourglass",
    "minute": "time clock minutes",
    "seconde": "time clock seconds",
    "heure": "time hours clock",
    "matin": "morning sunrise wake-up",
    "soir": "evening sunset night",
    "nuit": "night sleep dark",
    "journee": "day daily schedule",
    "semaine": "week calendar planning",
    "annee": "year calendar planning",
    "ami": "friend friendship social",
    "famille": "family parents kids",
    "personne": "person human individual",
    "gens": "people group social",
    "homme": "man male person",
    "femme": "woman female person",
    "enfant": "child kid young",
    "bebe": "baby infant child",
    "lit": "bed sleeping rest",
    "bureau": "office desk workspace",
    "maison": "home house living",
    "ecole": "school classroom student",
    "livre": "book reading library",
    "phone": "phone smartphone mobile",
    "smartphone": "phone smartphone mobile",
    "ordinateur": "computer laptop screen",
    "argent": "money cash finance",
    "musique": "music headphones audio",
    "cafe": "coffee cup morning",
    "the": "tea cup drink",
    "vin": "wine glass relaxation",
    "feu": "fire flame burning",
    "eau": "water drink hydration",
    "soleil": "sun bright daytime",
    "lune": "moon night sleep",
    "etoile": "star sparkle achievement",
    "lumiere": "light bulb idea",
    "idee": "idea lightbulb thinking",
    "imposteur": "impostor doubt mask",
    "miroir": "mirror reflection self-image",
}

# Section → bias keywords
SECTION_KEYWORDS = {
    "hook": "attention catchy first-impression",
    "explication": "explanation diagram concept",
    "technique_1": "technique step solution",
    "technique_2": "technique step solution",
    "technique_3": "technique step solution",
    "technique_4": "technique step solution",
    "technique_5": "technique step solution",
    "recap": "summary recap conclusion list",
    "cta": "action call call-to-action share subscribe",
}


_NON_LATIN_RE = re.compile(r"[^a-z\s]+")


def expand_query_fr_to_en(text: str, section: str = "", topic: str = "") -> dict:
    """Naive FR→EN keyword expansion.

    Matches FR root as a **token prefix** (avoids "ami" matching "dop**ami**ne").
    Accents are stripped: "réveilles" → "reveilles" → matches root "reveille".

    Returns {
      "query_text_en": "...",
      "matched_concepts": ["sleep", "tired", ...]
    }
    """
    no_accent = _strip_accents(text.lower())
    norm = _NON_LATIN_RE.sub(" ", no_accent)
    tokens = norm.split()
    concepts: list[str] = []
    for table in (EMOTION_FR_EN, ACTION_FR_EN, SUBJECT_FR_EN):
        for fr_root, en_kw in table.items():
            # Match if any token STARTS with the root (e.g. "fatigu" matches "fatigué", "fatiguer", "fatigue")
            if any(tok.startswith(fr_root) for tok in tokens):
                concepts.extend(en_kw.split())

    if section in SECTION_KEYWORDS:
        concepts.extend(SECTION_KEYWORDS[section].split())

    if topic:
        concepts.append(topic.lower())

    # Dedupe preserving order
    seen, dedup = set(), []
    for c in concepts:
        if c not in seen:
            seen.add(c)
            dedup.append(c)

    return {
        "query_text_en": " ".join(dedup),
        "matched_concepts": dedup,
    }


if __name__ == "__main__":
    samples = [
        ("Tu te réveilles. T'as plus envie de te lever.", "hook"),
        ("Ton cerveau produit de la dopamine chaque fois que tu termines quelque chose.", "explication"),
        ("Tu scrolles ton téléphone pendant deux heures.", "hook"),
        ("La technique du 5-4-3-2-1 pour calmer l'anxiété.", "technique_1"),
        ("Tu te sens comme un imposteur dans tes propres réussites.", "explication"),
    ]
    for text, sec in samples:
        out = expand_query_fr_to_en(text, section=sec)
        print(f"\nFR : {text}")
        print(f"   section={sec}")
        print(f"   EN : {out['query_text_en']}")
