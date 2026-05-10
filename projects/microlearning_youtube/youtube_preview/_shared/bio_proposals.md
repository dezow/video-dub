# Propositions identité chaîne — 3 angles différents

Pour les champs `tagline`, `description_short`, `description_full` du
`channel.json`. Trois angles éditoriaux distincts à départager.

---

## Angle A — Pédagogue malin (recommandé)

**Positioning** : "Le pote qui vulgarise les neurosciences"
**Ton** : Direct, tutoiement, complice. Mix entre prof et grand frère.
**Référence** : Mélange SMM (laconique) + KnowSense (chaleureux).

### Champs
- **tagline** :
  > Comprendre ton cerveau en 5 minutes.

- **description_short** (≤ 125 chars, première ligne visible avant "…plus") :
  > Comprendre comment fonctionne ton cerveau, en 5 minutes par épisode. Sans bullshit, juste les neurosciences. (115 chars)

- **description_full** :
  > 🧠 Salut ! Ici Petit Malin — ta dose de neurosciences appliquées, en 5 minutes par épisode.
  >
  > Ici, on décortique ce que ton cerveau fait dans ton dos : pourquoi tu procrastines, pourquoi tu rumines, pourquoi tu n'as plus envie de rien. Et surtout : ce que la science dit qu'on peut faire pour reprendre la main.
  >
  > Aucun bullshit. Aucune méditation à 6h du matin. Juste des techniques qui ont été testées, mesurées, publiées dans des journaux scientifiques. Tu repars avec des trucs concrets que tu peux appliquer aujourd'hui.
  >
  > 📅 Nouvelle vidéo tous les mardis.
  >
  > #neurosciences #psychologie #cerveau #productivite #motivation

### Pourquoi c'est l'angle gagnant
- Promesse claire (cerveau en 5 min) + différenciateur ("sans bullshit")
- Tutoiement = parasocial fort
- Mention de la science = authority bias activé sans en abuser
- Calendrier de pub = signal de régularité (= confiance algo)

---

## Angle B — Provocateur scientifique

**Positioning** : "Ce que ton cerveau ne veut pas que tu saches"
**Ton** : Mystère, révélation, légèrement défiant. Plus proche de KnowSense.

### Champs
- **tagline** :
  > Ce que ton cerveau te cache, démasqué par la science.

- **description_short** :
  > Tout ce que ton cerveau te cache — et ce que les neurosciences viennent de prouver. Tu vas voir. (109 chars)

- **description_full** :
  > Tu crois être maître de tes décisions ? Faux. Ton cerveau prend 95 % des décisions à ta place — et il te ment souvent.
  >
  > Petit Malin, c'est la chaîne qui te montre ce que les neurosciences ont découvert sur ton fonctionnement intérieur : pourquoi tu sabotes ce que tu veux vraiment, pourquoi tu te trouves nul alors que tu ne l'es pas, pourquoi tu dors mal même quand tu fais "tout bien".
  >
  > Chaque vidéo : un mécanisme expliqué + une technique concrète, validée par des chercheurs. Pas de la sagesse de comptoir : du science-based.
  >
  > 🔔 Active la cloche, tu ne le regretteras pas.
  >
  > #neurosciences #psychologie #brainhack #motivation #procrastination #cerveau

### Pourquoi tester cet angle
- Niveau viralité **plus haut** que A (curiosity gap + counter-intuitive plus appuyés)
- Risque : peut être perçu comme clickbait sur la durée
- Recommandé si tu vises **CTR maximum** dès le lancement (même au prix d'un peu de credibility)

---

## Angle C — Coach quotidien posé

**Positioning** : "Ton rendez-vous santé mentale du quotidien"
**Ton** : Bienveillant, calme, pédagogue posé. Plus proche d'un PsyMinute.

### Champs
- **tagline** :
  > Mieux comprendre ton cerveau, un épisode à la fois.

- **description_short** :
  > Mieux comprendre comment fonctionne ton cerveau, pour mieux vivre au quotidien. Science-based. (104 chars)

- **description_full** :
  > Bienvenue sur Petit Malin.
  >
  > Cette chaîne s'adresse à toutes les personnes qui veulent mieux comprendre leur cerveau pour mieux vivre au quotidien. Stress, sommeil, motivation, mémoire, anxiété : on aborde des sujets concrets, basés sur les neurosciences récentes, expliqués simplement.
  >
  > L'objectif n'est pas de te transformer en machine de productivité, mais de t'aider à mieux te comprendre — pour faire des choix plus alignés avec qui tu es.
  >
  > Une vidéo par semaine, format court (≈ 5 min).
  >
  > #neurosciences #santementale #psychologie #bienetre

### Pourquoi tester cet angle
- Plus **adulte / posé** : audience 30+ ans, mode "soft skill personal growth"
- Convient si tu veux te démarquer de la concurrence anglophone aggressive (SMM/KS)
- **CTR plus bas** mais audience plus fidèle long-terme
- Cousin du Projet 2 (PsyMinute-style) que tu as évoqué — peut-être à réserver pour ce projet 2

---

## Champs additionnels suggérés (communs aux 3 angles)

- **business_email** : `contact@petitmalin.fr` (format pro standard) — à remplacer par ton vrai email
- **country** : `France`
- **joined_at_displayed** : `Chaîne créée le 10 mai 2026`
- **topics** : `["psychologie", "neurosciences", "développement personnel", "productivité"]`
- **links** :
  ```json
  [
    {"label": "Instagram", "url": "https://instagram.com/petitmalin"},
    {"label": "TikTok",    "url": "https://tiktok.com/@petitmalin"},
    {"label": "Newsletter","url": "https://petitmalin.substack.com"}
  ]
  ```

---

## Recap — quel angle ?

| | Ton | CTR attendu | Audience cible | Risque |
|---|---|---|---|---|
| **A** Pédagogue malin | Direct, complice | ~6-8% | 18-35 ans, étudiants/jeunes actifs | Faible |
| **B** Provocateur | Choc, révélation | ~7-10% | 18-30 ans, gens curieux | Burn-out créatif si 100% des titres comme ça |
| **C** Coach posé | Calme, bienveillant | ~3-5% | 30+ ans, intéressés santé mentale | Trop sage = invisible algo YouTube |

**Mon recommandé : A** (équilibre viralité / dignité, scale-friendly).

→ J'applique A au `channel.json` par défaut. Si tu valides B ou C, je swap en 30 secondes.
