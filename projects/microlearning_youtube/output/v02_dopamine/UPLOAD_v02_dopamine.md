# 📤 Pack publication YouTube — v02_dopamine

Tout ce qu'il faut pour upload, copier-coller direct dans YouTube Studio.

---

## 🎬 Décisions à prendre AVANT l'upload

| Choix | Recommandation | Pourquoi |
|---|---|---|
| **Thumbnail** | option **A pos** ou **B pos** (positif) | cf. §"Take éditorial" |
| **Titre** | option 1 (positif) | match thumb + brand-safe + retention |
| **Heure de pub** | mardi 18h-20h FR | top créneau SMM/KS |
| **Visibilité** | Programmé + Premiere (optionnel) | génère le buzz d'attente |

---

## ⚡ Take éditorial — démarrer POSITIF ou NÉGATIF ?

**Recommandation forte : démarre POSITIF pour les 5-10 premières vidéos.**

### Pourquoi (contre-intuitif vs. ce que les "experts CTR" disent)

Le clickbait négatif fonctionne sur des chaînes ÉTABLIES (> 10k subs) parce que :
- L'audience te connaît déjà → ils cliquent par curiosité même si le titre est outrageous
- Le retention est porté par la confiance pré-existante
- L'algorithme YouTube voit la chaîne comme "creator confirmé" et tolère les pics CTR

Sur une chaîne neuve, négatif = **piège retention**. YouTube tracking :
1. CTR élevé (35-50%) → algo pushe la vidéo
2. Retention médiocre (40-50%) car le titre over-promise outrage
3. Algo dépriorise → vidéo plateau à 5-10k vues
4. Subs gagnés sont "alarmist content seekers" → low LTV, faible engagement future

Le **counter-intuitive identity-flatter** ("T'es pas paresseux") fait :
1. CTR moins élevé (8-15%) mais **retention 65-75%**
2. Subs gagnés = "I trust this channel" → high LTV
3. Algo voit "creator builds audience" → poussée long-tail
4. Tu peux **TOUJOURS** pivoter négatif sur v4-v5 quand t'as 1-2k subs

### Verdict
- v02 : **positive A "T'es pas paresseux"** (image shot 21)
- v03 : positive variante
- v04-v05 : 1 négative pour tester (saved les v4_aggressive d_neg/e_neg/f-j_neg pour ça)
- Garde les 10 variantes shot 90 en archive — tu les ressortiras

---

## 🖼 Thumbnails — 10 propositions

Toutes sous `youtube_preview/variants/v4_aggressive/assets/thumbnails/` · couleur DA `#FF6A00`.

### POSITIFS (3) — démarrage recommandé

| # | Image | Hook | Angle |
|---|---|---|---|
| **A** ⭐ | shot 21 | "T'es pas / **PARESSEUX** / (c'est ta dopamine)" | counter-intuitive identity-flatter — **mon vote** |
| B | shot 73 | "4 techniques / **POUR RELANCER** / ta motivation" | specificity + payoff |
| C | shot 21 (bis) | "Pourquoi t'as / **PLUS ENVIE** / de rien faire" | revelation + curiosity gap |

### NÉGATIFS (7) — sur shot 90, à garder pour plus tard

| # | Hook | Notes |
|---|---|---|
| D | "5 habitudes / **QUI TE DÉTRUISENT** / (sans le savoir)" | original, "détruisent" trop long |
| E | "Si tu fais ça / **T'ES FOUTU** / neuroscience confirmée" | shot 106, brutal |
| F | "5 pièges / **À DOPAMINE** / que tu fais" | **clean, listicle, 4 chars middle** |
| G | "Ton cerveau / **EN PANNE** / 5 raisons" | matches episode thesis |
| H | "5 erreurs / **QUI TE FLINGUENT** / (la motivation)" | modern slang, sharp |
| I | "Si tu fais ça / **GAME OVER** / (motivation)" | cliffhanger gaming |
| J | "5 habitudes / **DOPAMINE K.O.** / tu les fais tous" | visceral, iconic K.O. |

**Si tu pivotes négatif plus tard** : F ou G sont les plus brand-safe. H et J sont plus aggressifs (Dr-Berg-flavored).

Browse les 10 : `http://localhost:8765/thumbnails/compare?project=microlearning_youtube` (colonne `v4_aggressive`).

---

## ▶ Titres (max 100 chars — viser 60-70 idéal)

10 propositions, ordonnées par CTR estimé. Toutes alignées sur thumb positive A.

### 🟢 Positifs (à utiliser pour le débit chaîne)

| # | Titre | Chars | Force |
|---|---|---|---|
| **1** ⭐ | T'es pas paresseux : 4 techniques pour relancer ta dopamine (neuroscience) | 75 | identity-flatter + payoff + autorité |
| 2 | Pourquoi t'as plus envie de rien (et comment relancer ta dopamine) | 65 | curiosity gap + payoff |
| 3 | T'es pas paresseux. T'es en panne de dopamine. (4 hacks neurosciences) | 71 | identité + thesis + autorité |
| 4 | La vraie raison pour laquelle t'as plus envie de rien | 53 | "vraie raison" = clickbait classique |
| 5 | Comment Andrew Huberman relance sa dopamine en 14 jours | 56 | authority figure + payoff temporel |

### 🟠 Négatifs (pour pivoter à v4+)

| # | Titre | Chars | Force |
|---|---|---|---|
| 6 | 5 habitudes qui détruisent ta dopamine (et tu les fais tous les jours) | 70 | listicle + brutal + relatable |
| 7 | Ton cerveau est en panne de dopamine — 5 raisons cachées | 56 | thesis + curiosity |
| 8 | Si tu fais ça tous les jours, ta motivation est morte (neuroscience) | 67 | conditional threat + autorité |
| 9 | Pourquoi t'es à plat (et c'est pas ce que tu crois) | 50 | empathic + reveal |
| 10 | Game Over : 5 pièges qui flinguent ta dopamine | 47 | gaming culture + brutal |

**Évite** : tout-majuscule (YT pénalise), emojis dans le titre (sauf 1 max), >70 chars (mobile-truncated).

---

## 📝 Description (5000 chars max — on en utilise ~1700)

```
Tu te réveilles. T'as pas envie de te lever. Pas envie de bosser. Même
les trucs que t'adorais avant — les jeux, la musique, le sport — ça
te fait plus rien.

C'est pas de la paresse.
C'est ton cerveau qui est en panne de carburant. Et ce carburant,
c'est la dopamine.

Dans cette vidéo, on décortique pourquoi ton système de motivation
est à l'arrêt — et 4 techniques validées par les neurosciences pour
le relancer. Pas de méditation à 6h du matin. Pas de "discipline"
magique. Juste de la chimie cérébrale qui se corrige.

⏱ Au programme :
00:00  Pourquoi t'as plus envie de rien
00:27  La vraie fonction de la dopamine (et pourquoi tout le monde se trompe)
01:15  Technique 1 — Le jeûne dopaminergique réaliste
01:51  Technique 2 — Les micro-victoires
02:27  Technique 3 — Le dopamine stacking
03:10  Technique 4 — L'alternance effort-récompense
03:38  Le mindset qui change tout
03:53  Récap des 4 outils
04:20  À toi de jouer

🔬 Sources :
- Andrew Huberman — Huberman Lab Podcast (Stanford), épisode "Controlling
  Your Dopamine For Motivation, Focus & Satisfaction"
- Anna Lembke — "Dopamine Nation: Finding Balance in the Age of
  Indulgence" (Stanford, 2021)
- Schultz, W. — "Multiple dopamine functions at different time courses"
  (Annual Review of Neuroscience)
- Wise, R. — "Dopamine, learning and motivation" (Nature Reviews
  Neuroscience)

📩 Tu veux qu'on traite quel sujet ensuite ? Dis-moi en commentaire le
piège mental qui te bouffe le plus en ce moment.

👉 Abonne-toi pour comprendre ce que ton cerveau fait dans ton dos.
Nouvelle vidéo tous les mardis.

—

🧠 Petit Malin — comprendre ton cerveau en 5 minutes, sans bullshit.
Neurosciences appliquées. Études citées. Techniques testables.

#dopamine #motivation #neurosciences #cerveau #productivite #psychologie
#scrollingaddiction #petitmalin
```

---

## 🏷 Tags (500 chars max — on en utilise ~480)

```
dopamine, motivation, neurosciences, cerveau, comment se motiver, plus envie de rien, panne de motivation, scrolling addiction, désintoxication digitale, jeûne dopaminergique, andrew huberman, anna lembke, micro-victoires, dopamine stacking, effort récompense, productivité, psychologie, science motivation, comportement, addiction écran, motivation cerveau, neurochimie, focus, attention, vulgarisation scientifique, petit malin, microlearning, 5 minutes neuro, comprendre son cerveau, hack cerveau, francais
```

---

## ⚙ Settings YouTube Studio à régler à l'upload

| Champ | Valeur | Notes |
|---|---|---|
| Visibilité | Programmé : **mardi 19h00 FR** | top créneau audience FR |
| Audience | Pas spécifiquement pour enfants | OBLIGATOIRE depuis 2020 (COPPA) |
| Restriction d'âge | Aucune | content éducationnel |
| Catégorie | **Éducation** | (pas "Howto & Style") |
| Langue | Français | détectée auto mais à confirmer |
| Sous-titres | Auto-générés YouTube | review post-upload, corriger erreurs Whisper |
| Playlist | "**Petit Malin — Saison 1**" | à créer si pas existante |
| Card mid-roll (à 50-60%) | Lien vers playlist Saison 1 | à `~2:15` (techniques) |
| End screen (15 dernières sec) | 1× Suggestion vidéo + 1× Abonnement | template "Card last 15s" |
| Commentaires | Activés + tri par "Top" | engagement boost |
| Évaluations | Visibles publiquement | likes affichés |
| Licensing | Standard YouTube | (pas Creative Commons) |
| Allow embedding | ✅ | distrib externe |
| Notify subscribers | ✅ | premier vrai test du push |
| Categorie monétisation | Standard (si éligible) | nouvel canal probablement pas encore |
| Restrictions géographiques | Aucune | global |
| #shorts | NON (4:31 vs 60s limit) | — |
| Premiere mode | Optionnel | génère hype 15 min avant si activé |

---

## 📅 Stratégie publication + premier jour

### J-1 (lundi soir)
- Upload en **Programmé** (visible mardi 19h00 FR)
- Préparer le 1er commentaire à pin (cf. ci-dessous)
- Post Community tab à l'upload : *"Mardi 19h. Si t'as plus envie de rien en ce moment, cette vidéo est pour toi. 🧠"*

### J0 (jour de pub) — checklist
- [ ] Vérifier que la pub passe à 19h00 pile
- [ ] **Pin un commentaire d'engagement** dans les 5 premières minutes :
  > 💬 Question vraie : c'est quoi VOTRE plus gros piège à dopamine en ce moment ? Je lis tous les commentaires des 24 premières heures, on en fera un récap dans la prochaine vidéo.
- [ ] Répondre aux **10 premiers commentaires** dans l'heure (signal d'engagement fort à l'algo)
- [ ] Partager le lien sur 2-3 réseaux (Discord perso, Twitter, Reddit r/getmotivated si possible)
- [ ] Surveiller le retention curve dans YT Studio (cible : >50% à 30s, >40% à 1min)

### J+1 à J+7
- [ ] Vérifier les sous-titres auto (corriger les fautes Whisper visibles)
- [ ] Si la vidéo plateau < 1k vues à J+3 : changer le titre (essayer option 2 ou 4)
- [ ] Si CTR > 8% mais retention < 35% : c'est un problème de contenu, pas de titre

### Métriques cibles (1ère vidéo neuve)
- CTR : >5% (8% si la thumb est top)
- Retention moyenne : >45%
- Watch time absolu : >2:00 / 4:31 (44%)
- Vues J7 : >500
- Subs gained : >25 par 1k vues

---

## 📊 Métadonnées techniques

- **Durée totale** : 4:34 (274.0 s, incluant la queue "ça va tout changer")
- **Résolution** : 1920×1080 @ 30fps
- **Audio** : voice clone Qwen3 youtube500, AAC 192kbps stereo
- **Output** : `projects/microlearning_youtube/output/v02_dopamine/final_2026-05-12_v2.mp4`
- **Voice ref** : `ref_youtube500_14s.wav`
- **Scenes** : 109 (105 classic + 4 list-cards + 1 word-image "10 POMPES")
- **Highlights orange** : 65/105 classic shots (62%) — règle rythme alternance
- **Lineage TTS** : chunks 4 + 5 regen 2026-05-12 (fix "1 minute" → "une minute", "plus" → "+")

---

## 🧪 A/B test plan (post-pub)

YouTube Studio permet de tester 3 thumbnails. Ordre suggéré pour v02 :
1. **A** (positif identity-flatter) — baseline
2. **F** (négatif "5 pièges à dopamine") — pour tester polarité
3. **B** (positif specificity payoff) — alternative positive

Laisser tourner 7 jours, garder le winner. Pas d'A/B sur le titre simultanément — change UNE variable à la fois.

---

## 🔗 Liens utiles

- Storyboard viewer : http://localhost:8765/storyboard?project=microlearning_youtube&script=v02_dopamine
- Thumbnails compare : http://localhost:8765/thumbnails/compare?project=microlearning_youtube
- Final MP4 (à uploader) : `projects/microlearning_youtube/output/v02_dopamine/final_2026-05-12_v2.mp4`
