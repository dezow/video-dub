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


# French → English keyword maps. Manually curated for the microlearning
# domain (psy/neuro/productivity/wellness/habits). Match is by **token
# prefix** so "fatigu" covers "fatigué", "fatiguer", "fatigue", "fatigant"…
#
# Coverage audit done 2026-05-12 across all 7 microlearning scripts
# (v02-v08, 6 681 content tokens, 1 624 uniques). Every token with ≥3
# occurrences and a clear visual interpretation has an entry.

EMOTION_FR_EN = {
    # Negative-affect (anxiety / depression spectrum)
    "envie": "wanting motivation desire urge",
    "fatigu": "tired exhausted fatigue yawn",
    "epuis": "exhausted burnout drained",
    "stress": "stressed anxious worried sweating",
    "anxieu": "anxious worried fearful",
    "anxiete": "anxiety stress overwhelmed",
    "peur": "fear scared afraid frightened",
    "angoiss": "anxiety distressed worried",
    "panique": "panic frantic overwhelmed",
    "phobie": "phobia fear avoidance",
    "decourage": "discouraged disappointed sad",
    "deprime": "depressed sad gloomy hopeless",
    "tris": "sad unhappy gloomy crying",
    "doute": "doubt uncertain hesitating question-mark",
    "honte": "shame embarrassed guilty blushing",
    "culpab": "guilt shame regret",
    "colere": "angry furious frustrated red-face",
    "frust": "frustrated annoyed angry",
    "ennui": "bored disengaged yawn",
    "ennuy": "bored disengaged yawn",
    "demotiv": "demotivated discouraged tired",
    "imposteu": "impostor syndrome doubt insecure",
    # NOTE: "vide" omitted — would prefix-match "video" → spurious "empty void" tokens.
    "nul": "worthless inadequate failure",
    "mauvais": "bad negative wrong",
    "souffr": "suffering pain hurt",
    "mal": "pain hurt ache discomfort",
    # Positive-affect
    "happy": "happy joyful smiling",
    "heureu": "happy joyful smiling laughing",
    "joie": "joy happiness celebration",
    "content": "happy satisfied pleased",
    "fier": "proud confident achievement",
    "confian": "confident self-esteem strong",
    "satisf": "satisfied content fulfilled",
    # "aim" omitted — prefix-matches "aimer/aimait/aimable" but also produces wrong EN sense ("aim/target"). Use full "amour" instead.
    "amour": "love heart romance",
    "plaisir": "pleasure enjoyment reward smiling",
    "agreable": "pleasant pleasing comfortable",
    "fier": "proud confident achievement",
    "rire": "laughing smiling joyful",
    # Activation / arousal
    "motiv": "motivated determined energized",
    "energie": "energy energetic active spark",
    "energ": "energy energetic dynamic",
    "actif": "active dynamic moving",
    "active": "active dynamic moving energized",
    "puissant": "powerful strong energetic",
    "fort": "strong powerful muscular",
    # Calm / focus
    "calm": "calm peaceful relaxed",
    "detendu": "relaxed at-ease calm",
    "serein": "serene peaceful calm",
    "concentr": "focused concentration thinking",
    "focus": "focused attention concentration",
    "attentif": "attentive listening focused",
    "reflechi": "thinking pondering reflecting",
    "zen": "zen calm meditation peaceful",
    # Surprise / surprise-positive
    "surpr": "surprised shocked amazed",
    "etonn": "surprised amazed astonished",
    "choc": "shocked stunned surprised",
    "stupef": "amazed astonished shocked",
    "bizarre": "strange weird unusual",
    "etrange": "strange weird unusual",
    # Procrastination cluster
    "lent": "slow procrastination lazy",
    "procrastin": "procrastination delay avoidance hourglass",
    "paresseu": "lazy slow inactive",
    "paress": "lazy slow inactive",
    "lazy": "lazy slow inactive",
    "remett": "postponing delaying procrastination",
    # Misc states
    "presse": "rushed in-hurry busy",
    "occupe": "busy working stressed",
    "perdu": "lost confused disoriented",
    "confus": "confused unclear puzzled",
    "incomprehension": "confused puzzled question",
    "agace": "annoyed irritated frustrated",
    "irrite": "irritated annoyed frustrated",
    "nerveux": "nervous anxious tense",
    "tendu": "tense stressed strained",
    # Pain
    "douleur": "pain hurt ache",
    "mal-de-tete": "headache migraine",
}

ACTION_FR_EN = {
    # Sleep / wake cycle
    "reveille": "waking-up morning alarm-clock bed",
    "reveil": "waking-up morning alarm-clock",
    "leve": "getting-up morning rising",
    "lever": "getting-up rising morning",
    "endor": "falling-asleep bed pillow",
    "dormir": "sleeping sleep bed night moon",
    "dors": "sleeping sleep bed",
    "dort": "sleeping sleep bed",
    "veille": "awake waking-up alert",
    "couche": "going-to-bed bed pillow",
    # Phone / media consumption
    "scroll": "scrolling phone social-media doom-scrolling",
    "scroller": "scrolling phone social-media",
    "swipe": "swiping phone touchscreen",
    "tape": "typing phone tap",
    "regarde": "looking watching staring eyes",
    "regard": "looking watching gaze",
    "observe": "observing watching",
    "ecoute": "listening hearing focus earphones",
    "entend": "hearing listening sound",
    # Body / breath
    "respir": "breathing meditation calm lungs",
    "souffl": "breathing exhaling sigh",
    "medit": "meditation mindfulness yoga lotus",
    "court": "running active workout",
    "courir": "running runner workout",
    "marche": "walking moving outside foot",
    "marcher": "walking walker pedestrian",
    "bouge": "moving exercise active",
    "etire": "stretching yoga flexibility",
    "douche": "shower water bathroom",
    "froide": "cold ice freezing",
    "chaude": "hot warm steaming",
    "boire": "drinking water cup glass",
    "bois": "drinking water cup",
    "mange": "eating food meal plate",
    "mang": "eating food meal",
    "avale": "swallowing eating",
    # Cognitive / learning
    "lire": "reading book magnifying-glass",
    "lis": "reading book",
    "ecri": "writing journal notebook pen",
    "note": "taking-notes notebook writing",
    "noter": "taking-notes writing pen",
    "relire": "re-reading book studying",
    "relit": "re-reading reviewing book",
    "etudi": "studying student books library",
    "appren": "learning study brain growth book",
    "comprend": "understanding light-bulb idea",
    "compris": "understanding got-it",
    "expliqu": "explaining presentation pointing",
    "expli": "explaining showing pointing",
    "explain": "explaining presentation pointing",
    "montre": "showing presenting demonstrating",
    "montrer": "showing pointing presenting",
    "demontre": "demonstrating proving",
    "prouve": "proving evidence demonstration",
    "preuve": "evidence proof magnifying-glass",
    "teste": "testing experimenting trial",
    "tester": "testing trial experiment",
    "essaie": "trying attempt experimenting",
    "essaye": "trying attempt experimenting",
    "memor": "memorizing memory brain",
    "memoris": "memorizing brain recall",
    "retient": "retaining remembering brain",
    "retenir": "retaining memorizing remembering",
    "retiens": "retaining remembering",
    "rappel": "reminder bell notification",
    "souvien": "remembering memory brain",
    "souvenir": "remembering memory nostalgia",
    "oubli": "forgetting losing-memory",
    "pense": "thinking thought-bubble brain",
    "penser": "thinking pondering brain",
    "penses": "thinking pondering",
    # Decision / agency
    "decid": "deciding choice path-split decision",
    "decision": "decision choice path-split",
    "choix": "choice decision options branching",
    "choisi": "choosing selecting decision",
    "veux": "wanting desire goal target",
    "vouloir": "wanting desire goal",
    "demande": "asking question request",
    # Productivity / work
    "travail": "working office desk laptop",
    "bosse": "working busy office",
    "bosser": "working busy office",
    "tache": "task checklist todo",
    "taches": "tasks checklist todo-list",
    "todo": "task checklist todo",
    "projet": "project plan blueprint",
    "projets": "projects plans blueprints",
    "planifi": "planning calendar schedule",
    "organis": "organizing arranging structuring",
    "structure": "structure organized layout",
    "demarre": "starting launching beginning",
    "demarrer": "starting launching",
    "commence": "starting beginning launch",
    "commenc": "starting beginning",
    "termine": "finishing completion done achievement",
    "finir": "finishing completing done",
    "fini": "finished completed done",
    "complete": "completed done checkmark",
    "lance": "launching starting rocket",
    "lancer": "launching starting rocket",
    "produire": "producing creating making",
    "produit": "producing producing-bottle product",
    "creer": "creating making building",
    "cree": "creating making building",
    "construit": "building constructing",
    "construire": "building constructing tools",
    "rate": "fail mistake error",
    "rater": "failing missing",
    "reuss": "success achievement victory",
    "echec": "failure mistake disappointment",
    "abandon": "giving-up quitting white-flag",
    # Speech / social
    "parle": "talking speaking conversation",
    "parler": "talking speaking dialogue",
    "parles": "talking speaking",
    # "dis" omitted — prefix-matches "discu/distance/dispose". "dire" covers the speech sense.
    "dire": "saying telling speech",
    "raconte": "telling story narrating",
    "discu": "discussing conversation dialogue",
    "conversation": "conversation talking dialogue",
    "rencontre": "meeting handshake people",
    "rencontrer": "meeting handshake people",
    "presente": "presenting introducing standing",
    "presenter": "presenting introducing",
    "appel": "calling phone bell",
    "appeler": "calling phone",
    "ecout": "listening hearing",
    "signal": "signal arrow indication",
    # Habits / repetition
    "habit": "habit routine ritual cycle",
    "habitude": "habit routine ritual repeated-action",
    "routin": "routine habit ritual",
    "rituel": "ritual routine habit",
    "repete": "repeating cycling looping",
    "repeter": "repeating cycle",
    # "rep" omitted — prefix-matches "repete/repas/reprend/reposer". Use "repete" or "repeter".
    "casser": "breaking changing pattern",
    "changer": "changing transforming swap",
    "change": "changing transforming arrow",
    "transforme": "transforming changing metamorphosis",
    "remplace": "replacing swapping",
    "renforce": "reinforcing strengthening lifting",
    # Sensory / observation
    "scan": "scanning analyzing magnifying-glass",
    "scanne": "scanning analyzing magnifying-glass",
    "analyse": "analyzing inspecting magnifying-glass",
    # "voit" omitted — would prefix-match "voiture" (car) → wrong concept.
    "voir": "seeing looking eye",
    "verifie": "verifying checking checkmark",
    "verif": "verifying checking",
    # Hacking productivity
    "hack": "hack trick lifehack",
    "hacker": "hacking trick lifehack",
    "astuce": "trick tip lifehack lightbulb",
    "trucs-et-astuces": "tricks tips lifehacks",
}

SUBJECT_FR_EN = {
    # Brain & neurons
    "cerveau": "brain neurons thinking",
    "cortex": "brain neurons neocortex",
    "cortical": "brain cortex",
    "neurone": "neurons brain cells synapse",
    "synapse": "synapse neurons connection",
    "prefrontal": "prefrontal-cortex brain executive",
    "limbique": "limbic-system brain emotion",
    "amygdale": "amygdala fear brain alarm",
    "hippocamp": "hippocampus brain memory",
    "circuit": "neural-circuit brain wiring",
    "cable": "wiring cable connection brain",
    "connexion": "connection neural-link brain",
    "mecanisme": "mechanism gears cogs",
    "systeme": "system gears machinery",
    "biais": "bias cognitive-bias scale",
    "recepteur": "receptor brain cell",
    "recepteurs": "receptors brain cells",
    # Neurochemistry
    "dopamine": "reward brain happiness pleasure",
    "cortisol": "cortisol stress hormone anxiety",
    "adrenalin": "adrenaline fight-or-flight",
    "serotonin": "serotonin mood happiness",
    "melatonin": "melatonin sleep hormone moon",
    "adenosine": "adenosine sleep-pressure brain",
    "ocytocin": "oxytocin love bonding",
    "endorphin": "endorphin runners-high happiness",
    "hormone": "hormone biology cell",
    "neurochim": "neurochemistry brain",
    # Sleep architecture
    "sommeil": "sleep bed moon stars",
    "sieste": "nap bed pillow midday",
    "reve": "dream cloud thought",
    "cauchemar": "nightmare scared bed",
    "cycle": "cycle loop circular-arrow",
    "cycles": "cycles loops circular-arrows",
    # "rem" omitted — prefix-matches "remett/remplace/remarque/remede". Use full "rem-sleep" instead if needed.
    "profond": "deep-sleep moon underground",
    "leger": "light-sleep moon dim",
    # Time
    "temps": "time clock hourglass",
    "minute": "time clock minutes",
    "seconde": "time clock seconds",
    "heure": "time hours clock",
    "horloge": "clock time",
    "chronom": "stopwatch timer",
    "matin": "morning sunrise wake-up",
    "soir": "evening sunset",
    "nuit": "night sleep dark moon",
    "midi": "noon sun zenith",
    "journee": "day daily schedule sun",
    "semaine": "week calendar planning",
    "annee": "year calendar planning",
    "mois": "month calendar",
    "moment": "moment instant time",
    # People & places
    "ami": "friend friendship social handshake",
    "amis": "friends friendship social group",
    "famille": "family parents kids",
    "personne": "person human individual",
    "homme": "man male person",
    "femme": "woman female person",
    "enfant": "child kid young",
    "bebe": "baby infant child",
    "adulte": "adult grown-up",
    "etudiant": "student backpack books",
    "etudiants": "students backpacks classroom",
    "chercheur": "researcher scientist microscope",
    "chercheurs": "researchers scientists laboratory",
    "professeur": "teacher professor classroom",
    "prof": "teacher professor classroom",
    "patron": "boss manager office",
    "collegue": "colleague coworker office",
    "lit": "bed sleeping rest pillow",
    "lits": "beds bedroom",
    "chambre": "bedroom bed room",
    "bureau": "office desk workspace",
    "maison": "home house living",
    "ecole": "school classroom student",
    "universite": "university campus students",
    "fac": "university campus students",
    "salle": "room hall classroom",
    "palais": "palace memory-palace mansion",
    # Body
    "corps": "body human anatomy",
    "tete": "head face brain",
    "main": "hand palm",
    "mains": "hands palms",
    "yeux": "eyes vision",
    "oeil": "eye iris vision",
    "bouche": "mouth lips speech",
    "oreille": "ear hearing",
    "coeur": "heart cardiac love",
    "poumon": "lungs breath",
    "muscle": "muscle strong arm",
    "muscles": "muscles strong arms",
    # Media & screens
    "livre": "book reading library",
    "livres": "books reading library",
    "page": "page book paper",
    "pages": "pages book paper",
    "carte": "card flashcard learning",
    "cartes": "cards flashcards spaced-repetition",
    "flashcard": "flashcard learning memory-card",
    "phone": "phone smartphone mobile",
    "telephone": "phone smartphone mobile",
    "smartphone": "phone smartphone mobile",
    "ecran": "screen device monitor display",
    "ecrans": "screens devices monitors",
    "ordinateur": "computer laptop screen",
    "laptop": "laptop computer screen",
    "tablet": "tablet ipad screen",
    "tele": "television tv screen",
    "video": "video-game television monitor",
    "videos": "videos television screen",
    # "jeu" omitted — prefix-matches "jeudi/jeune/jeuner". "jeux" (plural form) covers usage.
    "jeux": "video-games game-controller gamepad joystick console",
    "console": "gaming-console controller gamepad joystick",
    "manette": "game-controller gamepad joystick",
    "gaming": "gaming video-game controller",
    "musique": "music headphones audio note",
    "podcast": "podcast microphone audio",
    "micro": "microphone audio podcast",
    "voix": "voice speaking sound-wave",
    "audio": "audio sound-wave speaker",
    "casque": "headphones audio music",
    "social": "social media network people",
    "tiktok": "social-media phone short-video",
    "netflix": "streaming tv video",
    "youtube": "youtube video play-button",
    "abonn": "subscribe bell notification",
    "commentaire": "comment chat-bubble speech",
    "like": "like heart thumbs-up",
    # "post" omitted — prefix-matches "posture/postal/post-it". CLIP gets FR word directly.
    # Food / drinks
    "cafe": "coffee cup morning",
    # "the" omitted — would prefix-match "therapie" / "theme" → spurious tea concepts.
    "vin": "wine glass relaxation",
    "alcool": "alcohol bottle glass",
    "biere": "beer mug glass",
    "nourrit": "food meal plate",
    "repas": "meal plate dining",
    "soupe": "soup bowl spoon",
    "fruit": "fruit apple healthy",
    "fruits": "fruits apple banana",
    "legume": "vegetable carrot healthy",
    "sucre": "sugar candy donut",
    "sale": "salty chips snack",
    "snack": "snack chips bag",
    "cafein": "caffeine coffee energy",
    # Money / work concepts
    "argent": "money cash finance",
    "salaire": "salary money paycheck",
    "boulot": "job work office",
    "job": "job work office",
    "carriere": "career ladder steps",
    "objectif": "goal target achievement bullseye",
    "but": "goal target achievement bullseye",
    "vise": "aiming target archery",
    "succes": "success achievement victory trophy",
    "victoire": "victory trophy winner",
    "victoires": "victories trophies winning",
    "trophe": "trophy award winner",
    "podium": "podium winner first-place",
    "recompense": "reward gift box",
    "gain": "gain reward bonus",
    "perte": "loss negative downward-arrow",
    "perd": "losing loss decrease",
    "echec": "failure mistake disappointment",
    # Productivity techniques (named)
    "zeigarnik": "unfinished-task open-loop checklist",
    "pomodoro": "tomato-timer pomodoro-technique",
    "chunking": "chunks blocks grouping",
    "chunk": "chunk block group",
    "blocs": "blocks chunks group",
    "bloc": "block chunk group",
    "doubling": "doubling progress-bar growth",
    "recall": "active-recall memory test",
    "ancrage": "anchor anchoring foundation",
    "filtre": "filter funnel sieve",
    "boucle": "loop cycle circular-arrow",
    "cascade": "cascade waterfall flow",
    "inertie": "inertia stuck stationary",
    "mode": "mode toggle switch",
    "automatique": "automatic gear cogs",
    # Charisma / social impact
    "charism": "charisma presence aura",
    "presence": "presence aura spotlight",
    "attention": "attention focus eyes",
    "regard": "gaze eyes looking",
    "sourire": "smile friendly",
    "geste": "gesture hand-wave",
    "posture": "posture standing-tall confidence",
    "leader": "leader leadership ahead",
    "influenc": "influence persuasion megaphone",
    # Threats / risks / control
    "danger": "danger warning alert",
    "menace": "threat danger warning",
    "piege": "trap snare warning",
    "pieg": "trap snare warning",
    "alerte": "alert warning bell",
    "controle": "control steering remote",
    "controler": "controlling steering",
    "pression": "pressure squeezing tight",
    "presse": "pressure pressing weight",
    "contrainte": "constraint chains restriction",
    # Connection / network
    "reseau": "network nodes connections",
    "lien": "link chain connection",
    "liens": "links chains connections",
    "rapport": "relationship link",
    "relation": "relationship connection link",
    # Light / energy / metaphors
    "feu": "fire flame burning",
    "eau": "water drink hydration",
    "soleil": "sun bright daytime",
    "lune": "moon night sleep",
    "etoile": "star sparkle achievement",
    "etoiles": "stars sparkle achievement",
    "lumiere": "light bulb idea",
    "ampoule": "lightbulb idea bright",
    "idee": "idea lightbulb thinking",
    "ombre": "shadow silhouette dark",
    "miroir": "mirror reflection self-image",
    "porte": "door entrance opening",
    "fenetre": "window opening view",
    "cle": "key unlock solution",
    "verrou": "lock padlock secure",
    "serrure": "lock keyhole security",
    "chaine": "chain links bond",
    "fleche": "arrow direction pointer",
    "fleches": "arrows directions pointers",
    # Information / data
    "info": "information document",
    "infos": "information notes documents",
    "note": "note paper writing",
    "notes": "notes papers writing",
    "papier": "paper document writing",
    "document": "document paper file",
    "donnee": "data chart graph",
    "donnees": "data charts graphs",
    "graphique": "graph chart bar",
    "chiffre": "number digits",
    "chiffres": "numbers digits",
    "math": "math numbers equation",
    "calcul": "calculation math abacus",
    "compt": "counting calculator",
    "stat": "statistics chart graph",
    # Health / wellness states
    "sante": "health heart wellness",
    "maladie": "sickness illness pill",
    "medicament": "medicine pill tablet",
    "pilule": "pill medicine",
    "drogue": "drug pill substance",
    "vaccin": "vaccine syringe injection",
    "therapie": "therapy couch speaking",
    "psy": "therapist psychology couch",
    # Catchall events / phenomena
    "effet": "effect impact ripple",
    "resultat": "result outcome arrow",
    "consequence": "consequence cause-effect",
    "preuve": "evidence proof magnifying-glass",
    "phenomen": "phenomenon event burst",
    "exemple": "example pointing demo",
    "regle": "rule book law",
    "regles": "rules book law",
    # "loi" omitted — prefix-matches "loin/loisir". Use full "regle" or "loi-naturelle".
    "principe": "principle foundation pillar",
    "methode": "method recipe steps",
    "technique": "technique method steps",
    "outil": "tool wrench",
    "outils": "tools wrench hammer",
    "logiciel": "software app screen",
    "application": "application app phone",
    # "app" omitted — prefix-matches "appeler/apprendre/appliquer". Use "appli" or "application".
    "appli": "app phone application",
    # Numbers when standalone (visual marker)
    "zero": "zero number-zero null",
    "premier": "first number-one ranking",
    "premiere": "first number-one ranking",
    # Misc microlearning-specific
    "imposteur": "impostor doubt mask",
    "ennemi": "enemy opponent",
    "guerre": "war battle conflict",
    "combat": "fight boxing struggle",
    "lutte": "struggle fight effort",
    "obstacle": "obstacle barrier hurdle",
    "barriere": "barrier fence obstacle",
    "frontiere": "border frontier line",
    "ligne": "line boundary",
    "mur": "wall obstacle barrier",
    "porte-de-sortie": "exit-door way-out",
    "sortie": "exit way-out door",
    "entree": "entrance way-in door",
    "chemin": "path road journey",
    "route": "road journey path",
    "voyage": "journey trip road",
    "etape": "step ladder progress",
    "etapes": "steps ladder progress",
    "marche-pied": "step-stool ladder",
    "escalier": "stairs steps ladder",
    "echelle": "ladder steps progress",
    "niveau": "level rank gauge",
    # Sport / movement
    "sport": "sport workout running",
    "exercice": "exercise workout pushup",
    "muscul": "muscle workout dumbbell",
    "yoga": "yoga lotus meditation",
    "boxing": "boxing gloves fight",
    "natation": "swimming pool stroke",
    "velo": "bike bicycle wheel",
    "course": "running runner",
    "danse": "dance dancing music",
    # Speech-act notations
    "recap": "recap summary list notes",
    "summary": "summary list notes",
    "intro": "intro start beginning",
    "hook": "hook bait fishing-rod attention",
    "cta": "call-to-action megaphone bell",
    "bonus": "bonus gift extra plus",
    # Misc
    "huile": "oil bottle lubricant",
    "essence": "essence fuel gas",
    "gaz": "gas pump tank",
    "voiture": "car vehicle automobile",
    # "auto" omitted — prefix-matches "automatique/automne". CLIP gets FR word directly.
    "moto": "motorbike motorcycle",
    "train": "train rails locomotive",
    "avion": "plane airplane flight",
    "bateau": "boat ship sea",
    "monde": "world globe planet",
    "globe": "globe planet earth",
    "terre": "earth planet ground",
    "planete": "planet earth space",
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


# --- Negation handling (2026-05-12) -----------------------------------------
# FR negation markers. When a negation appears WITHIN 3 tokens BEFORE a
# concept-bearing word, that concept is *flagged negative* and contributes
# at REDUCED weight (or as an anti-keyword for the inverted concept).
#
# Why: shot 103 v02 "T'es pas paresseux" used to generate `lazy slow inactive`
# — identical to "T'es paresseux". This was wrong: the SPEAKER is asserting
# the person is NOT lazy, so we want images conveying motivation/recovery,
# not laziness. Now we down-weight the negated concept (factor 0.0 = drop).
_NEGATION_TOKENS = {"pas", "ne", "non", "jamais", "aucun", "aucune", "sans", "nul", "nulle", "rien", "plus"}
# "plus" is tricky : "plus envie" = no more desire (negation), "plus de" = more of.
# Heuristic: "plus" + immediately-following concept = negation in FR.
_NEGATION_WINDOW = 3  # tokens before concept


def _is_negated(tokens: list[str], concept_idx: int) -> bool:
    """Return True if any negation token is within the N preceding tokens."""
    start = max(0, concept_idx - _NEGATION_WINDOW)
    return any(t in _NEGATION_TOKENS for t in tokens[start:concept_idx])


def expand_query_fr_to_en(text: str, section: str = "", topic: str = "") -> dict:
    """Naive FR→EN keyword expansion.

    Matches FR root as a **token prefix** (avoids "ami" matching "dop**ami**ne").
    Accents are stripped: "réveilles" → "reveilles" → matches root "reveille".

    Since 2026-05-12 :
    • **Negation handling** : a concept preceded by "pas/non/jamais/aucun/sans"
      within 3 tokens is DROPPED from the query (was: silently added, leading
      to anti-semantic matches like "lazy" for "pas paresseux").
    • **Section keywords weighted lower** : section tokens (recap → "summary
      list conclusion") are emitted ONCE at the END after shot-derived
      concepts, so they break ties only and don't dominate keyword scoring.
      Topic similarly de-emphasized.

    Returns {
      "query_text_en": "...",
      "matched_concepts": ["sleep", "tired", ...],
      "negated_concepts": ["lazy"],  # dropped from final query but reported
    }
    """
    no_accent = _strip_accents(text.lower())
    norm = _NON_LATIN_RE.sub(" ", no_accent)
    tokens = norm.split()

    concepts: list[str] = []
    negated: list[str] = []
    for table in (EMOTION_FR_EN, ACTION_FR_EN, SUBJECT_FR_EN):
        for fr_root, en_kw in table.items():
            # Find which token matched (for negation lookup)
            for idx, tok in enumerate(tokens):
                if tok.startswith(fr_root):
                    if _is_negated(tokens, idx):
                        negated.extend(en_kw.split())
                    else:
                        concepts.extend(en_kw.split())
                    break  # one match per root suffices

    # Section keywords appended AT THE END (de-emphasized) — they help when
    # the shot has no concept matches but should not dominate. The downstream
    # keyword scorer counts unique-token overlap, so position doesn't change
    # weighting directly, but section tokens are filtered by `_STOPWORDS` in
    # search.py (e.g. "summary", "list" survive, "technique" is dropped).
    section_kws: list[str] = []
    if section in SECTION_KEYWORDS:
        section_kws = SECTION_KEYWORDS[section].split()

    if topic:
        # Topic = episode slug (dopamine, anxiete, etc.). Append last.
        section_kws.append(topic.lower())

    # Dedupe preserving order: shot concepts first, then section/topic
    seen, dedup = set(), []
    for c in concepts + section_kws:
        # Don't add a section keyword if it conflicts with a negated concept
        if c in negated:
            continue
        if c not in seen:
            seen.add(c)
            dedup.append(c)

    # Dedupe negated list too
    neg_seen, neg_dedup = set(), []
    for n in negated:
        if n not in neg_seen:
            neg_seen.add(n)
            neg_dedup.append(n)

    return {
        "query_text_en": " ".join(dedup),
        "matched_concepts": dedup,
        "negated_concepts": neg_dedup,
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
