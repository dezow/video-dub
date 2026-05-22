# 📤 v03_anxiete — Pack publication

> **STRUCTURE** : chaque section est soit ⚙ COPY-PASTE (champ YouTube Studio), soit 📋 LISTE (choix à faire), soit 📝 NOTES INTERNES (ne PAS uploader). Pas de mélange.

---

## 📋 TITRES — 20 propositions (choisir 1)

Pattern : listicle + **identity flatter ultra-positif** ou **brutal-honesty reveal** + secret/stat caché. Tous postulent que le viewer est **déjà capable / lucide / résilient** — la vidéo apporte la méthode.

### Lot A — premier passage (mesuré, identity-flatter)

| # | Titre | Chars | Biais exploité |
|---|---|---|---|
| 1 | 5 signes que ton cerveau est plus malin que tu crois | 52 | listicle + identity flatter + reveal |
| 2 | T'as un mental d'acier (et tu le sais même pas) en 5 preuves | 60 | identity flatter + auto-test |
| 3 | Comment j'ai désactivé mes pensées qui tournent (5 techniques neuro) | 67 | transformation + autorité |
| 4 | 5 techniques validées par les neurosciences contre l'anxiété | 60 | listicle + autorité + payoff |
| 5 | Si tu fais ça à 3h du matin, t'es plus fort que 95% des gens | 60 | direct address + social proof |
| 6 | Tu penses pas trop. Ton cerveau t'envoie un signal (et voici lequel) | 65 | counter-intuitive + identity flatter |
| 7 | Comment éteindre les ruminations en 90 secondes (méthode Navy) | 60 | curiosité + autorité spécifique |
| 8 | 5 trucs pour stopper le mental qui tourne (testés par les neurosciences) | 70 | listicle + autorité |
| 9 | Le truc que tu fais déjà inconsciemment contre ton anxiété | 56 | reveal caché + identity flatter |
| 10 | Tu n'es pas anxieux — t'as juste un cerveau hypervigilant (5 hacks) | 65 | reframe + identity flatter + listicle |

### Lot B — second passage (plus viral, brutal, personnel, mécanisme neuro)

| # | Titre | Chars | Biais exploité |
|---|---|---|---|
| 11 | J'avais 47 ruminations par jour. 5 techniques ont tout changé en 14 jours. | 75 | story + nombre choc + transformation rapide |
| 12 | Le secret que les psys testent en cachette contre l'anxiété (et ça marche) | 76 | curiosité ultra + autorité cachée |
| 13 | T'es pas anxieux. T'es HYPER-AWARE (et c'est ton plus grand atout) | 65 | reframe identity flatter ultra |
| 14 | Comment Stanford a stoppé mes ruminations en 90 secondes (méthode brutale) | 75 | autorité + transformation rapide + brutalité |
| 15 | Pourquoi 70% des gens paniquent à 3h du matin (et la solution validée) | 71 | social proof + curiosité + payoff |
| 16 | Si tu ressens ça à 23h, ton cerveau est en hyper-alerte (5 fix immédiats) | 75 | direct address + reveal + listicle |
| 17 | La méthode Navy SEALs contre l'overthinking (testée 14 jours, résultat brutal) | 80 | autorité forte + transformation + brutalité |
| 18 | 5 mots à te dire quand ton mental s'emballe (les psys les cachent) | 67 | listicle + secret + autorité retournée |
| 19 | T'as pas l'anxiété. L'anxiété t'a. Voici comment inverser le rapport. | 70 | reframe brutal + reveal + transformation |
| 20 | Pourquoi ton amygdale te ment chaque nuit (et 5 techniques pour la calmer) | 76 | curiosité + mécanisme neuro + listicle |

---

## 📋 THUMBNAILS — 10 candidats (5 POS + 5 NEG) — choisir 1

Tous générés via `scripts/generators/_thumbs_v03_10variants.py`. Dossier : `output/v03_anxiete/thumbnails_v3final/`.

**Image droite (canon DA)** : tous utilisent `v02_dopamine/shot_90_flux_F.png` (stick figure smiling + finger pointing — "I know" confident identity flatter). Copié dans `segments/v03_anxiete/_thumb_right_v02_shot90.png` pour réutilisation propre.

**5 positifs** — accent `#FF6A00` canon DA, identity flatter + reframe :

| # | Suffix fichier | Texte | Biais |
|---|---|---|---|
| A | `a_pos_idflatter` | Tu penses trop / **C'EST PAS TOI** / ton cerveau te piège | counter-intuitive identity |
| B | `b_pos_curiosity` | 3h du matin / **T'ARRÊTES PAS** / voilà pourquoi | curiosity gap |
| C | `c_pos_authority` | 5 techniques neuro / **VALIDÉES STANFORD** / pour stopper l'overthinking | autorité + listicle |
| D | `d_pos_transformation` | 90 secondes / **MENTAL CALME** / méthode Navy SEALs | transformation rapide |
| E | `e_pos_identity` | T'es pas anxieux / **T'ES HYPERVIGILANT** / (c'est un don) | identity flatter ultra |

**5 négatifs** — accent `#FF6A00` canon DA (différenciation pos/neg dans le texte uniquement) :

| # | Suffix fichier | Texte | Biais |
|---|---|---|---|
| F | `f_neg_brutal` | 5 signes brutaux / **QUE TU PANIQUES** / (et tu l'ignores) | brutal-honesty listicle |
| G | `g_neg_loss` | Tu perds 3h / **DE SOMMEIL/NUIT** / à cause de ça | loss aversion + stat |
| H | `h_neg_threat` | Ton amygdale / **40% PLUS RÉACTIVE** / (et tu le sens) | neuro-threat stat |
| I | `i_neg_warning` | Ce que tu fais / **AGGRAVE TON ANXIÉTÉ** / (et tu le savais pas) | reveal + warning |
| J | `j_neg_binary` | Y'a 2 cerveaux / **LE TIEN FAIT QUOI ?** / (test brutal) | identité binaire + brutal |

**À choisir avant publication**. Puis updater `output_manifest.json` → `episodes.v03_anxiete.thumbnail_winner = "<suffix>"`. Fichier final = `thumbnails_v3final/v03_anxiete_<suffix>.png`.

---

## ⚙ DESCRIPTION YOUTUBE — copy-paste tel quel

```
Il est 3 heures du matin. Tu fixes le plafond. Ton mental joue le même
film en boucle — la dispute de tantôt, le mail que t'as pas envoyé, la
conneriequ'as dite à 15 ans. Tu sais que tu dois dormir. Tu sais que
ça sert à rien. Mais ça tourne, ça tourne.

C'est PAS de la faiblesse.

C'est ton cerveau hypervigilant — un système d'alarme qui s'allume
plus vite et plus fort que la moyenne. Bonne nouvelle : ça veut dire
que t'as un cortex préfrontal qui bosse à plein régime. Mauvaise
nouvelle : sans les bons outils, il te bouffe.

Dans cette vidéo, 5 techniques validées par les neurosciences pour
calmer le mental qui tourne — sans méditation 1h le matin, sans appli
payante. Juste de la chimie cérébrale qu'on apprivoise.

⏱ Chapitres
00:00  Tu penses trop ? Voilà ce qui se passe vraiment
00:28  Pourquoi ton cerveau s'emballe la nuit
01:37  Technique 1 — L'ancrage sensoriel (5-4-3-2-1)
02:23  Technique 2 — Le brain dump
03:06  Technique 3 — La dissociation cognitive
03:51  Technique 4 — Le paradoxe de l'acceptation
04:32  Technique 5 — La respiration physiologique
05:12  Récap des 5 outils
05:46  À toi de jouer

🔬 Sources
- Andrew Huberman — Huberman Lab Podcast (Stanford), "Physiological sigh"
- Steven Hayes — Acceptance and Commitment Therapy (ACT)
- Daniel Goleman — "Focus: The Hidden Driver of Excellence"
- Études cliniques sur cognitive defusion (Hayes et al., 2006)

📩 Dis-moi en commentaire : c'est quoi TON heure d'overthinking préférée ?
(3h du matin pour beaucoup — vérifie le sondage en story.)

👉 Abonne-toi pour comprendre ce que ton cerveau fait dans ton dos.
Nouvelle vidéo tous les mardis.

#anxiete #overthinking #ruminations #neurosciences #cerveau #sommeil #petitmalin
```

---

## ⚙ TAGS — copy-paste tel quel

```
anxiete, overthinking, ruminations, mental qui tourne, pensees qui tournent, cerveau anxieux, andrew huberman, respiration physiologique, brain dump, ancrage sensoriel, 54321 technique, dissociation cognitive, acceptance commitment therapy, ACT, sommeil, insomnie, 3h du matin, hypervigilance, cortex prefrontal, amygdale, neurosciences, comprendre son cerveau, hack mental, calmer mental, stop anxiete, anti anxiete, anxiete generalisee, attaque panique, technique respiration, cohérence cardiaque, francais, vulgarisation scientifique, petit malin, microlearning, comprendre cerveau
```

---

## ⚙ SETTINGS YOUTUBE STUDIO — table de valeurs

| Champ | Valeur |
|---|---|
| Visibilité | Programmé : **mardi 19h00 FR** |
| Audience | Cette vidéo n'est PAS destinée aux enfants |
| Catégorie | Personnes et blogs |
| Langue | Français |
| Sous-titres | À générer auto puis corriger (script disponible dans `scripts/script_v03_anxiete.json`) |
| Lieu | France |
| Licence | Standard YouTube |
| Autoriser intégration | ✓ |
| Notifier abonnés | ✓ |
| Cartes / écran de fin | Ajouter écran de fin pointant v01_attention + v02_dopamine |

---

## 📝 NOTES INTERNES (NE PAS UPLOADER)

- **Voix sélectionnée** : `youtube500` (output_manifest.selected_voice). Durée finale 361.36s ≈ **6:01**.
- **Lineage** :
  - Script : `scripts/script_v03_anxiete.json` (146 shots, hook 11 / explication 28 / tech 1-5 × ~18 / recap 12 / cta 5)
  - Final MP4 : `output/v03_anxiete_youtube500.mp4` (27 MB)
  - Klein channel F : 146 PNGs (`_channel_F_manifest.json` validé)
  - Voice manifest : `voice_manifest_youtube500.json`
- **Word-images custom** : 12 shots ont un word-image override (R_PARER, 5_TECHNIQUES, 40, 5_4_3_2_1, STRESS, 58, ACCEPTE, ELLE_PART, 30s, R_CAP, ANTI_ANXI_T, TU_PEUX_L_CHER).
- **Highlights manquants** (low impact) : shot 9 ("Ton cerveau fait exactement ce pour quoi il est programmé") et shot 107 ("ACCEPTE") n'ont pas de markdown `**word**` — rendu sans accent orange. À fixer au prochain pass scenes/word-image si on régen.
- **Audits non lancés** : pas de `image_verdict.json` / `voice_audit.json` / `quality_gate.json` côté disque. Review humaine déjà effectuée par toi.
- **Chaînage** : à la fin de la description, pointer vers la prochaine vidéo (v04 ou autre selon planning).
