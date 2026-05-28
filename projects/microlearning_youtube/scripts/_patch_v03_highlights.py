"""Patch text_display highlights for v03_anxiete — selective impactful **orange**.

Philosophy : NOT everywhere. Only where there's a real punch — emotional anchor,
counter-intuitive reframe, neuro term, prescriptive verb, killer reveal,
numeral that matters. Connector/filler shots stay plain.
"""
import json, shutil
from pathlib import Path
from datetime import datetime

SCRIPT = Path("/media/adam/ssd1to/ClaudeCode_video-dub/projects/microlearning_youtube/scripts/script_v03_anxiete.json")
ts = datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy2(SCRIPT, SCRIPT.with_suffix(f".json.bak_{ts}_pre_highlights"))

# (shot_id, text_display) — selective : ~70 highlights on 146 shots = ~48 % impact rate
HIGHLIGHTS = {
    # ── HOOK ──────────────────────────────────────────────
    9:  "**T'es pas fou**. Ton cerveau fait exactement ce pour quoi il est programmé.",
    # ── EXPLICATION — neuro reveals + reframes ────────────
    17: "Ceux qui ne réagissaient pas assez vite, **ils mourraient**.",
    20: "Un mail de ton boss. Une remarque de ta pote. Une **deadline** dans 3 semaines.",
    21: "Ton cerveau ne fait pas la différence entre **un lion** et **un email**.",
    26: "Et il croit qu'il **résout un problème**.",
    31: "Et plus ton amygdale s'active, **plus tu rumines**.",
    37: "Et la **bonne nouvelle**, c'est que le câblage, ça se change.",
    # ── TECHNIQUE 1 — 5-4-3-2-1 ───────────────────────────
    40: "Technique numéro **un** : l'**ancrage sensoriel**.",
    41: "Le **5-4-3-2-1**.",
    44: "L'astuce, c'est de le **ramener ici**.",
    45: "Tu nommes **5 choses** que tu vois.",
    46: "**4 choses** que tu touches.",
    47: "**3 sons** que tu entends.",
    48: "**2 odeurs**.",
    49: "**1 goût**.",
    52: "Parce que ton cerveau **ne peut pas** ruminer et observer en même temps.",
    54: "Quand tu forces l'observation sensorielle, la **rumination s'éteint**.",
    57: "**Pas en semaines**. **En minutes**.",
    # ── TECHNIQUE 2 — brain dump ──────────────────────────
    59: "Technique numéro **deux** : le **brain dump**.",
    61: "Et tu écris **tout** ce qui te passe par la tête.",
    62: "Sans **filtre**. Sans **structure**. Sans **réfléchir**.",
    66: "Tu te sens **plus léger**.",
    70: "Comme des **onglets ouverts** dans un navigateur.",
    71: "Quand tu les poses sur **papier**, ton cerveau les considère comme **traitées**.",
    72: "Il **ferme l'onglet**.",
    74: "Les psychologues appellent ça l'**externalisation cognitive**.",
    76: "**Fais-le ce soir** avant de dormir.",
    # ── TECHNIQUE 3 — cognitive defusion ──────────────────
    77: "Technique numéro **trois** : la **dissociation cognitive**.",
    79: "Au lieu de **lutter** contre tes pensées, tu les **observes**.",
    80: "Comme des **nuages** qui passent dans le ciel.",
    84: "Tiens, je suis en train **de penser que** je vais rater.",
    85: "**Pas** : je vais rater.",
    87: "Dans le premier cas, **tu es la pensée**.",
    88: "Dans le deuxième, **tu es celui qui observe** la pensée.",
    89: "Et quand tu observes, **tu ne souffres plus**.",
    90: "C'est la base de la thérapie **A.C.T**.",
    94: "Le secret : tu ne contrôles **pas tes pensées**.",
    95: "Tu contrôles **ta relation** avec tes pensées.",
    96: "Et ça change **absolument tout**.",
    # ── TECHNIQUE 4 — acceptance paradox ──────────────────
    97: "Technique numéro **quatre** : le **paradoxe de l'acceptation**.",
    98: "Essaie de **ne pas penser** à un éléphant rose.",
    99: "**Tu viens d'y penser.**",
    100: "C'est l'**effet rebond**.",
    101: "Plus tu essaies de **bloquer** une pensée, **plus elle revient fort**.",
    105: "C'est un **bug de design**.",
    106: "Donc la solution, c'est **contre-intuitif**.",
    107: "Au lieu de combattre la pensée, **tu l'acceptes**.",
    111: "Tu la laisses exister **sans lui donner du pouvoir**.",
    113: "Comme un invité à qui **tu n'offres pas de café**.",
    # ── TECHNIQUE 5 — physiological sigh ──────────────────
    115: "Et technique numéro **cinq** : la **respiration physiologique**.",
    116: "C'est la technique **la plus rapide**.",
    118: "Le protocole : une **double inspiration** par le nez, puis une **longue expiration** par la bouche.",
    119: "**Inspire**. **Inspire encore**. **Expire lentement**.",
    123: "Et ton cerveau reçoit le signal : **on est en sécurité**.",
    124: "C'est la **seule** technique qui agit sur le **système nerveux autonome**.",
    126: "Mais tu peux la contrôler **par le corps**.",
    128: "**Teste-la maintenant**. Pendant que tu regardes cette vidéo.",
    # ── RECAP ────────────────────────────────────────────
    130: "**On récap.**",
    131: "**Cinq armes** contre l'anxiété et la rumination.",
    132: "**Un** : l'**ancrage 5-4-3-2-1** pour ramener ton cerveau au présent.",
    133: "**Deux** : le **brain dump** pour vider le cache de ta tête.",
    134: "**Trois** : la **dissociation cognitive** pour observer au lieu de subir.",
    135: "**Quatre** : le **paradoxe de l'acceptation** pour désarmer les pensées.",
    136: "**Cinq** : la **respiration physiologique** pour calmer le système nerveux.",
    139: "Mais elles changent **la chimie** de ton cerveau.",
    140: "Et chaque fois que tu les pratiques, **le circuit se renforce**.",
    141: "Ton cerveau apprend à **se calmer tout seul**.",
    # ── CTA ──────────────────────────────────────────────
    142: "Ton cerveau n'est **pas ton ennemi**.",
    144: "Mais parfois, il a besoin que tu lui dises : **c'est bon, on est en sécurité, tu peux lâcher**.",
    145: "Dis-moi en commentaire **quelle technique tu vas tester ce soir**.",
}

s = json.loads(SCRIPT.read_text())
applied = 0
mismatches = []
for sh in s["shots"]:
    sid = sh["id"]
    if sid in HIGHLIGHTS:
        new_td = HIGHLIGHTS[sid]
        # Sanity : text_display modulo ** must equal text exactly
        plain = new_td.replace("**", "")
        if plain != sh.get("text", ""):
            mismatches.append((sid, plain, sh.get("text", "")))
            continue
        sh["text_display"] = new_td
        applied += 1

if mismatches:
    print("⚠ MISMATCHES (skipped, text_display ≠ text) :")
    for sid, plain, orig in mismatches:
        print(f"  shot {sid}")
        print(f"    plain: {plain!r}")
        print(f"    orig : {orig!r}")
    print()

SCRIPT.write_text(json.dumps(s, indent=2, ensure_ascii=False))
print(f"✓ applied {applied} text_display patches")

ratio = sum(1 for sh in s["shots"] if "**" in (sh.get("text_display") or "")) / len(s["shots"])
print(f"✓ orange coverage: {ratio*100:.0f}%")
