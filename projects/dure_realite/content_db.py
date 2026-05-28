"""Belles Années Jadis — Content database (LLM placeholder).

For each figure, this module stores:
  - The composite content (title, accent_words, items, name, bg image)
  - The YouTube metadata (title, description, hashtags, publication order)

Acts as the "LLM relay" for content creation. To swap with a real LLM later,
implement a function that takes (figure_id, DA_rules) → content dict
with the same schema.

Schema per figure:
  {
    "id": str,
    "publication_order": int,         # 1..N (top-10 publication queue)
    "bg": str,                        # PNG filename in _strategies/B_flux2/
    "title": list[str],               # 3 lines
    "title_accent_words": list[str],
    "items": list[(head, body)],      # 4 bullets
    "name": str,                      # full name with prenom for banner
    "youtube": {
        "title": str,                 # short YT title
        "description": str,           # multi-line description text
        "hashtags": list[str],        # without # prefix
        "category": str,
        "language": str,
    },
  }

DA reminder (Belles Années Jadis content rules):
- Passé fantasmé = central thread
- Tap-in conservateur (viewer feels VALIDATED, not attacked)
- NEVER "TU" accusatoire — point at OTHERS ("ceux qui...")
- Each bullet contrasts AVANT (anciens) / AUJOURD'HUI (perdu)
- Titles: short, generic, varied (not always "Avant...")
- Signature: "— Prenom Nom" with em-dash
"""
from __future__ import annotations


# ─────────────────────────────────────────────────────────────────────────────
# Top 10 publication queue (validated by user 2026-05-28)
# Order : De Gaulle → Jeanne d'Arc → Hugo → Camus → Marie Curie → Napoléon →
#         Zola → Pasteur → Clemenceau → Voltaire
# Reserve (not in queue) : Molière, Marc Aurèle, Freud
# ─────────────────────────────────────────────────────────────────────────────

FIGURES = {
    "de_gaulle_ch1": {
        "publication_order": 1,
        "bg": "bg_v84_de_gaulle_ch1v2.png",
        "title": ["CE QUE NOS", "GRANDS-PARENTS", "SAVAIENT DÉJÀ"],
        "title_accent_words": ["SAVAIENT"],
        "items": [
            ("LA PAROLE DONNÉE VALAIT UN CONTRAT.",
             "De Gaulle a tenu la sienne face à l'occupant. Nos aïeux aussi, sans papier signé."),
            ("ON SERVAIT AVANT DE SE SERVIR.",
             "Nos anciens ne cherchaient pas la gloire. Ils faisaient leur devoir, point."),
            ("LA FRANCE PASSAIT AVANT TOUT.",
             "Nos grands-parents savaient pour quoi se battre. Cette clarté a disparu."),
            ("ON JUGEAIT AUX ACTES, PAS AUX MOTS.",
             "Pas au CV. Pas aux promesses. À ce qu'on faisait quand personne ne regardait."),
        ],
        "name": "Charles de Gaulle",
        "youtube": {
            "title": "Ce que nos grands-parents savaient déjà — De Gaulle",
            "description": (
                "Une époque où la parole d'un homme valait un contrat signé.\n\n"
                "🟥 La parole donnée valait un contrat\n"
                "🟥 On servait avant de se servir\n"
                "🟥 La France passait avant tout\n"
                "🟥 On jugeait aux actes, pas aux mots\n\n"
                "— Charles de Gaulle"
            ),
            "hashtags": ["shorts", "histoire", "degaulle", "france", "honneur",
                         "patriotisme", "valeurs", "anciens"],
            "category": "Education",
            "language": "fr",
        },
    },
    "jeanne_darc": {
        "publication_order": 2,
        "bg": "bg_v89_jeanne_darc_ch1.png",
        "title": ["NOS ANCÊTRES", "AVAIENT DU", "COURAGE"],
        "title_accent_words": ["COURAGE"],
        "items": [
            ("ON SE BATTAIT POUR SES CONVICTIONS.",
             "Jeanne avait 17 ans face à une armée. Nos ancêtres n'attendaient pas la permission."),
            ("LA FOI DÉPLAÇAIT DES ARMÉES.",
             "Croire en quelque chose n'était pas une faiblesse. C'était ce qui faisait tenir debout."),
            ("L'HONNEUR PASSAIT AVANT LE CONFORT.",
             "Jeanne a choisi le bûcher plutôt que de se renier. Nos aïeux comprenaient ça."),
            ("LE COURAGE N'AVAIT PAS D'ÂGE.",
             "À 17 ans, elle a libéré Orléans. Nos anciens n'avaient pas d'excuses."),
        ],
        "name": "Jeanne d'Arc",
        "youtube": {
            "title": "Nos ancêtres avaient du courage — Jeanne d'Arc à 17 ans",
            "description": (
                "17 ans. Une foi. Une armée.\n\n"
                "🟥 On se battait pour ses convictions\n"
                "🟥 La foi déplaçait des armées\n"
                "🟥 L'honneur passait avant le confort\n"
                "🟥 Le courage n'avait pas d'âge\n\n"
                "— Jeanne d'Arc"
            ),
            "hashtags": ["shorts", "histoire", "jeannedarc", "france",
                         "courage", "foi", "héros", "patrimoine"],
            "category": "Education",
            "language": "fr",
        },
    },
    "hugo_ch1": {
        "publication_order": 3,
        "bg": "bg_v86_hugo_ch1v2.png",
        "title": ["NOS AÎNÉS", "SAVAIENT", "ENCORE LIRE"],
        "title_accent_words": ["ENCORE"],
        "items": [
            ("ON LISAIT CHAQUE SOIR, EN FAMILLE.",
             "Hugo écrivait pour le peuple. Nos grands-parents le lisaient. Aujourd'hui, on scroll."),
            ("LES MOTS AVAIENT DU POIDS.",
             "Un discours pouvait changer un pays. Aujourd'hui, on publie d'abord, on réfléchit après."),
            ("L'ÉDUCATION FORGEAIT L'ÂME.",
             "Hugo s'est battu pour l'école gratuite. Nos anciens savaient que savoir, c'est résister."),
            ("LA CULTURE PROTÉGEAIT LE PEUPLE.",
             "Elle vaccinait contre la manipulation. On a baissé la garde."),
        ],
        "name": "Victor Hugo",
        "youtube": {
            "title": "Nos aînés savaient encore lire — Victor Hugo",
            "description": (
                "Avant on lisait en famille. Aujourd'hui on scroll.\n\n"
                "🟥 On lisait chaque soir, en famille\n"
                "🟥 Les mots avaient du poids\n"
                "🟥 L'éducation forgeait l'âme\n"
                "🟥 La culture protégeait le peuple\n\n"
                "— Victor Hugo"
            ),
            "hashtags": ["shorts", "histoire", "victorhugo", "littérature",
                         "culture", "lecture", "france", "patrimoine"],
            "category": "Education",
            "language": "fr",
        },
    },
    "camus_ch1": {
        "publication_order": 4,
        "bg": "bg_v93_camus_ch1.png",
        "title": ["NOS ANCIENS", "RÉSISTAIENT", "EN SILENCE"],
        "title_accent_words": ["SILENCE"],
        "items": [
            ("ON AGISSAIT SANS ATTENDRE DE MÉDAILLE.",
             "Camus n'a pas crié sa résistance. Il l'a faite. Nos anciens aussi."),
            ("L'HONNEUR NE SE NÉGOCIAIT PAS.",
             "On refusait de se taire face à l'injustice. Sans calcul de carrière."),
            ("LA RÉVOLTE ÉTAIT LUCIDE.",
             "Pas un cri, pas un caprice. Une décision tranquille de ne pas céder."),
            ("VIVRE, C'ÉTAIT RÉSISTER.",
             "Chaque geste comptait. Nos aïeux savaient que la dignité se construit jour par jour."),
        ],
        "name": "Albert Camus",
        "youtube": {
            "title": "Nos anciens résistaient en silence — Albert Camus",
            "description": (
                "Pas pour la médaille. Pour le devoir.\n\n"
                "🟥 On agissait sans attendre de médaille\n"
                "🟥 L'honneur ne se négociait pas\n"
                "🟥 La révolte était lucide\n"
                "🟥 Vivre, c'était résister\n\n"
                "— Albert Camus"
            ),
            "hashtags": ["shorts", "histoire", "camus", "littérature",
                         "résistance", "philosophie", "france", "valeurs"],
            "category": "Education",
            "language": "fr",
        },
    },
    "marie_curie_ch1": {
        "publication_order": 5,
        "bg": "bg_v90_marie_curie_ch1v2.png",
        "title": ["NOS ANCIENS", "NE LÂCHAIENT", "JAMAIS"],
        "title_accent_words": ["LÂCHAIENT"],
        "items": [
            ("LE SAVOIR SE GAGNAIT À LA SUEUR.",
             "Marie Curie a travaillé dans un hangar glacé pendant 4 ans. Sans se plaindre."),
            ("ON NE DEMANDAIT PAS DE TRAITEMENT SPÉCIAL.",
             "Elle a été refusée partout parce qu'elle était femme. Elle a juste continué."),
            ("LES OBSTACLES FORGEAIENT LES GRANDS.",
             "Deux Prix Nobel. Zéro raccourci. Nos anciens connaissaient cette recette."),
            ("LA PASSION VALAIT PLUS QUE L'ARGENT.",
             "Curie a refusé de breveter le radium. Nos aïeux travaillaient pour un sens."),
        ],
        "name": "Marie Curie",
        "youtube": {
            "title": "Nos anciens ne lâchaient jamais — Marie Curie",
            "description": (
                "4 ans dans un hangar glacé. Deux prix Nobel.\n\n"
                "🟥 Le savoir se gagnait à la sueur\n"
                "🟥 On ne demandait pas de traitement spécial\n"
                "🟥 Les obstacles forgeaient les grands\n"
                "🟥 La passion valait plus que l'argent\n\n"
                "— Marie Curie"
            ),
            "hashtags": ["shorts", "histoire", "mariecurie", "science",
                         "persévérance", "femme", "france", "anciens"],
            "category": "Education",
            "language": "fr",
        },
    },
    "napoleon_ch1": {
        "publication_order": 6,
        "bg": "bg_v85_napoleon_ch1v2.png",
        "title": ["AUTREFOIS, LES", "HOMMES AGISSAIENT", "SANS PARLER"],
        "title_accent_words": ["AGISSAIENT"],
        "items": [
            ("LE GÉNIE, C'ÉTAIT L'EFFORT ET LA DISCIPLINE.",
             "Napoléon dormait 4 heures et conquérait l'Europe. Nos anciens ne comptaient pas leurs heures."),
            ("ON NE NÉGOCIAIT PAS SES PRINCIPES.",
             "Les anciens avaient une ligne. Ils s'y tenaient, quoi qu'il en coûte."),
            ("LE MÉRITE SE PROUVAIT SUR LE TERRAIN.",
             "Napoléon promouvait au talent, pas au rang. Le résultat avant le pedigree."),
            ("L'ORDRE ET LA DISCIPLINE FAISAIENT TOUT.",
             "Nos aïeux savaient que sans structure, il n'y a que le chaos."),
        ],
        "name": "Napoléon Bonaparte",
        "youtube": {
            "title": "Autrefois les hommes agissaient sans parler — Napoléon",
            "description": (
                "4 heures de sommeil. Conquérir l'Europe.\n\n"
                "🟥 Le génie, c'était l'effort et la discipline\n"
                "🟥 On ne négociait pas ses principes\n"
                "🟥 Le mérite se prouvait sur le terrain\n"
                "🟥 L'ordre et la discipline faisaient tout\n\n"
                "— Napoléon Bonaparte"
            ),
            "hashtags": ["shorts", "histoire", "napoleon", "france",
                         "discipline", "empire", "travail", "valeurs"],
            "category": "Education",
            "language": "fr",
        },
    },
    "zola_ch1": {
        "publication_order": 7,
        "bg": "bg_v94_zola_ch1.png",
        "title": ["NOS AÏEUX", "DISAIENT", "LA VÉRITÉ"],
        "title_accent_words": ["VÉRITÉ"],
        "items": [
            ("ON NE SE TAISAIT PAS FACE À L'INJUSTICE.",
             "Zola a écrit J'accuse en sachant qu'il y laisserait sa carrière. Nos aïeux pareil."),
            ("LA VÉRITÉ VALAIT PLUS QUE LA TRANQUILLITÉ.",
             "On préférait l'exil au mensonge. Aujourd'hui on préfère le confort."),
            ("LE COURAGE, C'ÉTAIT DIRE NON.",
             "Zola a dit non à toute la France officielle. Nos anciens savaient résister seuls."),
            ("LES FAITS PASSAIENT AVANT LES OPINIONS.",
             "On démontrait. On ne pétitionnait pas. La preuve avant l'émotion."),
        ],
        "name": "Émile Zola",
        "youtube": {
            "title": "Nos aïeux disaient la vérité — Émile Zola",
            "description": (
                "J'accuse. Une lettre. Toute une vie.\n\n"
                "🟥 On ne se taisait pas face à l'injustice\n"
                "🟥 La vérité valait plus que la tranquillité\n"
                "🟥 Le courage, c'était dire non\n"
                "🟥 Les faits passaient avant les opinions\n\n"
                "— Émile Zola"
            ),
            "hashtags": ["shorts", "histoire", "zola", "littérature",
                         "vérité", "courage", "jaccuse", "france"],
            "category": "Education",
            "language": "fr",
        },
    },
    "pasteur_ch1": {
        "publication_order": 8,
        "bg": "bg_v87_pasteur_ch1v2.png",
        "title": ["NOS ANCIENS", "SE PRÉPARAIENT", "SANS ESPÉRER"],
        "title_accent_words": ["PRÉPARAIENT"],
        "items": [
            ("ON NE COMPTAIT PAS SUR LA CHANCE.",
             "Pasteur a échoué des milliers de fois avant de trouver le vaccin. Nos anciens savaient attendre."),
            ("LES FAITS COMPTAIENT PLUS QUE LES AVIS.",
             "Pasteur faisait taire les sceptiques par la preuve. Pas par le débat."),
            ("LA PATIENCE ÉTAIT UNE VERTU.",
             "Nos grands-parents ne cherchaient pas le résultat immédiat. Ils construisaient."),
            ("L'IMPOSSIBLE N'EXISTAIT PAS.",
             "On disait la rage incurable. Pasteur l'a guérie. Les anciens y croyaient."),
        ],
        "name": "Louis Pasteur",
        "youtube": {
            "title": "Nos anciens se préparaient sans espérer — Louis Pasteur",
            "description": (
                "Des milliers d'échecs. Un vaccin contre la rage.\n\n"
                "🟥 On ne comptait pas sur la chance\n"
                "🟥 Les faits comptaient plus que les avis\n"
                "🟥 La patience était une vertu\n"
                "🟥 L'impossible n'existait pas\n\n"
                "— Louis Pasteur"
            ),
            "hashtags": ["shorts", "histoire", "pasteur", "science",
                         "patience", "travail", "france", "vaccin"],
            "category": "Education",
            "language": "fr",
        },
    },
    "clemenceau": {
        "publication_order": 9,
        "bg": "bg_v91_clemenceau_ch1.png",
        "title": ["NOS AÏEUX", "NE RECULAIENT", "JAMAIS"],
        "title_accent_words": ["RECULAIENT"],
        "items": [
            ("ON TENAIT BON QUAND TOUT SEMBLAIT PERDU.",
             "Clemenceau a pris les rênes quand la France s'effondrait. Nos anciens ne lâchaient rien."),
            ("LA VOLONTÉ COMPENSAIT TOUT LE RESTE.",
             "Le Tigre n'avait qu'une arme : sa détermination. Nos aïeux aussi."),
            ("ON NE FAISAIT PAS DE BEAUX DISCOURS.",
             "Clemenceau allait au front, dans les tranchées. Le terrain, pas le bureau."),
            ("LE SACRIFICE AVAIT UN SENS.",
             "Nos grands-parents savaient pourquoi ils se battaient. Cette clarté a disparu."),
        ],
        "name": "Georges Clemenceau",
        "youtube": {
            "title": "Nos aïeux ne reculaient jamais — Clemenceau",
            "description": (
                "Le Tigre. Dans les tranchées avec ses hommes.\n\n"
                "🟥 On tenait bon quand tout semblait perdu\n"
                "🟥 La volonté compensait tout le reste\n"
                "🟥 On ne faisait pas de beaux discours\n"
                "🟥 Le sacrifice avait un sens\n\n"
                "— Georges Clemenceau"
            ),
            "hashtags": ["shorts", "histoire", "clemenceau", "france", "ww1",
                         "résistance", "valeurs", "anciens"],
            "category": "Education",
            "language": "fr",
        },
    },
    "voltaire_ch1": {
        "publication_order": 10,
        "bg": "bg_v92_voltaire_ch1.png",
        "title": ["ON PENSAIT", "AVANT DE", "PARLER"],
        "title_accent_words": ["PENSAIT"],
        "items": [
            ("NOS ANCIENS PESAIENT CHAQUE MOT.",
             "Voltaire écrivait des heures avant de parler une minute. Nos aïeux étaient lents à juger."),
            ("LE DOUTE ÉTAIT LE DÉBUT DE LA SAGESSE.",
             "On remettait en question, sans crier. Nos grands-parents savaient attendre les faits."),
            ("ON SE BATTAIT POUR SES IDÉES.",
             "Voltaire a passé sa vie en exil. Nos anciens préféraient l'inconfort au reniement."),
            ("LA TOLÉRANCE ÉTAIT UNE FORCE.",
             "Pas une faiblesse molle. Une décision tranquille de respecter sans renoncer."),
        ],
        "name": "Voltaire",
        "youtube": {
            "title": "On pensait avant de parler — Voltaire",
            "description": (
                "Le doute. La pensée. La parole. Dans cet ordre.\n\n"
                "🟥 Nos anciens pesaient chaque mot\n"
                "🟥 Le doute était le début de la sagesse\n"
                "🟥 On se battait pour ses idées\n"
                "🟥 La tolérance était une force\n\n"
                "— Voltaire"
            ),
            "hashtags": ["shorts", "histoire", "voltaire", "philosophie",
                         "lumières", "pensée", "france", "sagesse"],
            "category": "Education",
            "language": "fr",
        },
    },
}


# Reserve figures (not in publication queue) — kept for reference/swap
RESERVE = ["moliere", "marc_aurele", "freud_ch1"]


# ─────────────────────────────────────────────────────────────────────────────
# Channel-level metadata
# ─────────────────────────────────────────────────────────────────────────────

CHANNEL = {
    "name": "Belles Années Jadis",
    "handle": "@BellesAnnéesJadis",
    "tagline": "Les vérités qu'on n'ose plus te dire.",
    "language": "fr",
    "category": "Education",
    "description": (
        "Les vérités qu'on n'ose plus te dire.\n\n"
        "Une figure historique. Quatre vérités du passé. Huit secondes pour "
        "s'en souvenir.\n\n"
        "On t'apprend pas à penser. On te rappelle ce que nos anciens "
        "savaient déjà — et qu'on a oublié.\n\n"
        "🇫🇷 Nouvelles publications chaque jour.\n"
        "🔔 Active la cloche, ça va remuer."
    ),
    "channel_keywords": [
        "histoire", "philosophie", "France", "citations", "sagesse",
        "valeurs traditionnelles", "nostalgie", "motivation", "vérité",
        "anciens", "grands hommes", "figures historiques", "patrimoine",
        "culture française", "classique",
    ],
    "publication_calendar": {
        "cadence": "1/jour",
        "time": "19:00",
        "timezone": "Europe/Paris",
        "platforms": ["YouTube Shorts", "TikTok (J+1)", "Facebook Reels (J+2)"],
    },
}


def figures_in_order() -> list[tuple[str, dict]]:
    """Return figures sorted by publication_order."""
    return sorted(FIGURES.items(), key=lambda kv: kv[1]["publication_order"])
