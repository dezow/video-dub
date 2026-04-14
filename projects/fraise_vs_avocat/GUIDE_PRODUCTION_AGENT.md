# Guide de Production — Les Fruits de l'Amour (S01)

**Version** : 1.0 — 14 avril 2026
**Audience** : Agent IA ou développeur junior, aucune connaissance préalable.
**Objectif** : Produire un épisode complet de la série, de l'écriture à l'assemblage.

---

## Table des matières

1. [Concept et positionnement](#1-concept)
2. [Les 6 personnages](#2-personnages)
3. [Bible d'écriture — Règles scénaristiques](#3-bible-décriture)
4. [Grammaire du double-sens fruitier](#4-grammaire-double-sens)
5. [Vocabulaire Gen Z 2026](#5-vocabulaire-gen-z)
6. [Arc narratif S01 complet](#6-arc-s01)
7. [Structure d'un épisode](#7-structure-épisode)
8. [Format du script JSON](#8-format-script)
9. [Pipeline technique — Vue d'ensemble](#9-pipeline)
10. [Étape 1 — Voix de référence (VoiceDesign)](#10-voix-ref)
11. [Étape 2 — TTS multi-personnages](#11-tts)
12. [Étape 3 — Images (Flux 2 Dev)](#12-images)
13. [Étape 4 — Vidéo LTX (lip-sync)](#13-ltx)
14. [Étape 5 — Assemblage](#14-assemblage)
15. [Étape 6 — Review (Viewer)](#15-review)
16. [Lineage et manifests](#16-lineage)
17. [Règles absolues](#17-règles)
18. [Paramètres ML](#18-params-ml)
19. [Annexe A — EP01 scène par scène (référence d'écriture)](#annexe-a)
20. [Annexe B — Running gags et continuité](#annexe-b)

---

## 1. Concept

**Titre** : Les Fruits de l'Amour
**Sous-titre S01** : La Villa des Fruits
**Format** : Téléréalité fictive 3D Pixar, vertical TikTok 9:16 (720×1280)
**Épisodes S01** : 8 épisodes, 6-25 scènes, 11-77 lignes de dialogue
**Dossier technique** : `projects/fraise_vs_avocat/`

**Pitch** : Cinq célibataires fruits débarquent dans une villa de luxe pour trouver l'amour. Un triangle amoureux Fraise-Avocat-Mangue, une manipulatrice cachée (Cerise), un narrateur sarcastique (Citron), et une présentatrice (Grenadine) qui sait que tout va partir en coulis.

**Ton** : Drama addictif type Marseillais/Temptation Island, mais en 3D Pixar avec des fruits anthropomorphes sexy. Le côté fruits permet des sous-entendus PG-13 beaucoup plus poussés qu'avec des humains. Le public ne réalise les double-sens qu'après — les personnages ne sont JAMAIS conscients du double-sens.

**Style visuel** :
- 3D Pixar-quality : subsurface scattering sur la peau des fruits, textures hyper-détaillées
- Éclairage : mood lighting rose/violet, plateau TV de luxe (canapés velours, marbre blanc, néon, champagne)
- Expressions : exagérées, cartoon, yeux énormes
- Résolution : 720×1280 (9:16 vertical TikTok)

---

## 2. Les 6 personnages

### Grenadine — La Présentatrice (28-30 ans)

**Rôle** : Présentatrice/narratrice. Présente dans EP01 à chaque accueil, lance les jeux, commente en aparté. Apparaît en intro/outro des autres épisodes.

**Apparence** : Grenade grenat profond, calice doré sur la tête en guise de couronne, yeux marron chaleureux avec eyeliner or. Corps élégant et tonique (pas de courbes exagérées — elle est la pro, pas une candidate). Robe rouge ajustée avec fente, petites créoles or, stilettos noirs, micro toujours en main droite.

**Voix** : Femme 28-30 ans, voix de présentatrice TV claire et confiante. Alterne entre professionnelle et familière. Chaleur avec une pointe de malice — elle adore le drama. Tutoie tout le monde, dit "mes bébés" au public. Autorité naturelle.

**Paramètres TTS** : seed=700, temperature=0.85, repetition_penalty=1.05, image_seed=560

**Exemples de dialogue** :
- "Bienvenue dans la Villa des Fruits. Cette saison, cinq célibataires fruités débarquent ici pour trouver l'amour. Ou en tout cas, c'est ce qu'ils disent."
- "Ça fait quatre heures qu'ils sont dans cette villa. QUATRE HEURES. Et c'est déjà jacuzzi nocturne à deux."
- "Le prochain épisode va faire couler beaucoup de jus. Restez branchés mes bébés."

---

### Fraise — La Drama Queen (23 ans)

**Rôle** : Protagoniste principale. Réactive, passionnée, vite blessée. Arc : victime → stratège → trompée → vengeresse → romantique.

**Apparence** : Fraise géante lisse, couronne de feuilles vertes, yeux verts cartoon énormes avec longs cils noirs. Corps humanoïde féminin, peau teintée rouge avec texture de graines, courbes voluptueuses, taille fine, hanches larges. Robe rose à paillettes, créoles or, stilettos roses, bracelet cheville or. Visage très expressif et dramatique.

**Voix** : Jeune femme sensuelle, confiante, dramatique. Voix chaude et soufflée avec un sous-ton séducteur, comme une star de téléréalité qui sait qu'elle est attirante. Français parisien clair, expressive et dramatique mais jamais stridente.

**Paramètres TTS** : seed=200, temperature=0.85, repetition_penalty=1.10, image_seed=555

**Catchphrases** :
- "Mon jus vaut de l'or"
- "Je suis pas ta confiture"
- "Ça va saigner du nectar"
- "Red flag ? Non, red FRUIT"

**Vocabulaire double-sens** : jus, nectar, croquer, presser, confiture, saigner, piquante, sucrée

---

### Avocat — Le Player (27 ans)

**Rôle** : Antagoniste romantique. Centre du triangle. Arc : playboy → obsédé par Mangue → exposé → vulnérable → sincère.

**Apparence** : Avocat lisse vert foncé, noyau marron visible comme marque sur le front, yeux marron confiants. Corps masculin humanoïde trapu, épaules larges, bras musclés, poitrine large. Blouson cuir noir clous or, chaîne or épaisse, lunettes aviateur sur la tête, dent or visible quand il sourit. Smirk charmeur permanent.

**Voix** : Homme fin 20aine, voix grave et lisse. Charmeur et manipulateur. Voix de joueur de téléréalité — calme sous pression, légèrement condescendant, sous-ton séducteur. Débit lent et délibéré. Sonne comme quelqu'un qui a répété ses excuses.

**Paramètres TTS** : seed=300, temperature=1.0, repetition_penalty=1.05, image_seed=556

**Catchphrases** :
- "Restez smooth, restez crémeux"
- "Mon guacamole attire toutes les tortillas"
- "C'est pas d'ma faute si j'suis onctueux"

**Vocabulaire double-sens** : noyau, crémeux, onctueux, guacamole, mûr, écraser, tartiner, lisse

---

### Mangue — La Bombe BBL (25 ans)

**Rôle** : Rivale de Fraise, catalyseur du conflit. Arc : séductrice → éliminée → refuse de partir → revient.

**Apparence** : Mangue gradient orange-rouge, yeux ambre sultry, ombre à paupières or. Corps humanoïde féminin, extrêmement voluptueux (hourglass, hanches larges, cuisses épaisses, taille fine). Robe bodycon or lamé ultra-courte, bracelets or aux deux poignets, chaîne de ventre or, plateformes or. Lèvres toujours entrouvertes.

**Voix** : Femme 25 ans, voix rauque et lente. Accent légèrement exotique comme si elle revenait de Dubaï. Chaque mot est un ronronnement, avec des pauses suggestives entre les phrases. Confiante, matérialiste. Parle d'elle à la 3ème personne.

**Paramètres TTS** : seed=400, temperature=0.90, repetition_penalty=1.08, image_seed=557

**Tic verbal** : Parle TOUJOURS d'elle à la 3ème personne ("Mangue fait ce qu'elle veut", "Mangue est arrivée")

**Catchphrases** :
- "Mangue prend ce que Mangue veut"
- "J'ai pas fait mon BBL pour rester en cuisine"
- "Mon nectar c'est du premium"

**Vocabulaire double-sens** : mûre, juteuse, pulpeuse, tropicale, nectar premium, chair tendre

---

### Citron — Le BFF Sarcastique / Narrateur (22 ans)

**Rôle** : Narrateur-commentateur, comic relief. Observe et commente le drama. Arc : spectateur → allié de Fraise → vérité-disant → narrateur de la finale.

**Apparence** : Citron jaune vif, 2 feuilles vertes sur la tête comme des antennes, yeux ronds noirs avec sourcil sceptique levé permanent, bouche sarcastique en smirk. Corps masculin humanoïde, mince mais tonique, légèrement plus petit. Hoodie vert néon oversize, sneakers blanches, un AirPod visible à l'oreille gauche, téléphone toujours en main. Posture avachie et détachée.

**Voix** : Jeune homme 22 ans, voix nasale rapide comme un YouTubeur/streameur réagissant en direct. Intonations constamment sarcastiques, rit à ses propres blagues. Dit "frère" et "wallah" naturellement. Énergie chaotique, loyal.

**Paramètres TTS** : seed=500, temperature=0.95, repetition_penalty=1.12, image_seed=558

**Tic verbal** : Références internet constantes, brise le 4ème mur, dit "frère" et "wallah"

**Catchphrases** :
- "Frère c'est un six seven"
- "Nasdas sur ta drama"
- "Attendez la fin"
- "La France à Macron elle est finie"

**Vocabulaire double-sens** : acide, presser, zeste, amer, piquant, jus de citron (= larmes)

**Note** : Citron porte 70% de l'argot Gen Z de toute la saison. C'est sa signature.

---

### Cerise — La Fausse Ingénue (21 ans)

**Rôle** : Manipulatrice cachée. Joue l'innocente pour mieux manipuler. Arc : innocente → manipulatrice → démasquée → villain assumée (tease S02).

**Apparence** : Paire de cerises sur une tige verte — SEULE la principale a un visage. La 2ème plus petite dort sur son épaule (running gag "jumelle"). Yeux ronds innocents noirs avec cils épais, bouche en bouton de rose surprise. Corps humanoïde féminin, petite mais curvy, proportions généreuses sur un petit gabarit, silhouette de poupée. Crop top blanc motif cerise, mini jupe rouge plissée, bottes blanches aux genoux, sac matelassé rouge.

**Voix** : Jeune femme 21 ans, voix haute et douce. Faussement innocente. Chuchote ses méchancetés, monte dans les aigus quand elle feint la surprise. Glousse nerveusement après ses coups bas.

**Paramètres TTS** : seed=600, temperature=0.80, repetition_penalty=1.15, image_seed=559

**Tic verbal** : "Oh mon dieu" toutes les 3 phrases, accuse sa "jumelle" de tout.

**Catchphrases** :
- "C'est pas moi c'est ma jumelle"
- "Mon noyau est intact"
- "Oh mon dieu j'ai rien fait"

**Vocabulaire double-sens** : cerise sur le gâteau, noyau intact, cueillir, croquer, rouge, queue de cerise, confite

---

## 3. Bible d'écriture — Règles scénaristiques

### Format et longueur

- **5-7 scènes** par épisode standard (EP02-08)
- **2-3 lignes maximum par scène** (sauf EP01 pilote qui est plus long)
- **80-160 caractères par ligne** de dialogue (= 5-10 secondes TTS)
- **11-14 lignes totales** par épisode standard
- **EP01 est le pilote** : 25 scènes, 77 lignes (exception unique)

### Structure obligatoire

```
COLD OPEN — Confessionnal (1 scène, 2 lignes)
  → Le personnage tease ce qui va se passer, crée le hook
SCENES D'ACTION — 4-5 scènes avec dialogue
  → Confrontation, jeu, révélation, flirt, trahison
CONFESSIONNAL DE FERMETURE — (1 scène, 2 lignes)
  → Cliffhanger, tease épisode suivant
```

### Confessionnal bookend

Chaque épisode COMMENCE et FINIT par un confessionnal. C'est la signature de la série.

**Rotation S01** :

| Personnage | Cold Open | Close |
|-----------|-----------|-------|
| Citron | EP01, EP03, EP06, EP08 | EP02, EP08 |
| Fraise | EP02, EP05 | EP03, EP04, EP07 |
| Mangue | EP04 | EP06, EP07 |
| Avocat | EP07 | EP05 |
| Cerise | — | EP01, EP04 |

**Règle** : Citron est le narrateur par défaut. Il ouvre et ferme la saison (EP01 open, EP08 open+close). Les épisodes émotionnels donnent le confessionnal à Fraise. Cerise ne fait JAMAIS le cold open (elle est l'élément caché).

### Dialogues — Règles d'or

1. **Chaque personnage a une voix distincte** — un lecteur doit pouvoir identifier qui parle sans lire le nom
2. **Mangue parle TOUJOURS en 3ème personne** — "Mangue fait", "Mangue est arrivée", jamais "je"
3. **Cerise dit "oh mon dieu" au minimum 1 fois par intervention**
4. **Citron dit "frère" au minimum 1 fois par intervention**
5. **Pas de MAJUSCULES pour l'emphase** — le TTS Qwen3 les lit lettre par lettre
6. **Les personnages ne sont JAMAIS conscients** du double-sens fruitier
7. **Jamais de répliques génériques** — chaque ligne doit être spécifique à la situation ET au personnage
8. **PG-13 suggestif, jamais explicite** — le fruit-pun rend le sous-entendu acceptable

### Montée dramatique

Chaque épisode suit un schéma d'escalade :

```
Calme relatif → Tension montante → BOMBE (moment choc) → Réaction → Cliffhanger
```

- EP01 : Cerise plante le doute ("sa main sous l'eau")
- EP02 : Fraise explose ("red fruit géant")
- EP03 : Découverte guacamole 2h du mat
- EP04 : Cerise embrasse Avocat
- EP05 : Secret du kiwi révélé
- EP06 : Mangue refuse de partir
- EP07 : Déclaration d'Avocat
- EP08 : Ananas arrive

---

## 4. Grammaire du double-sens fruitier

Le double-sens est l'ADN de la série. Les personnages utilisent ces termes de façon naturelle — c'est le public qui capte le sous-entendu.

### Dictionnaire fruitier

| Terme fruit | Sens littéral | Sous-entendu | Exemple |
|------------|---------------|-------------|---------|
| **Jus** | Jus de fruit | Larmes, sueur, émotion, secrets, scandale | "Ça va faire couler du jus" |
| **Presser** | Presser un fruit | Mettre la pression, séduire | "Un fruit qui sait la presser sans l'écraser" |
| **Croquer** | Croquer un fruit | Embrasser, séduire | "Elle a croqué l'avocat" |
| **Peler** | Peler un fruit | Déshabiller | "Il l'a pelée du regard" |
| **Noyau** | Noyau d'un fruit | Cœur, secret, virginité | "Mon noyau est intact" |
| **Guacamole** | Préparation avocat | Sous-entendu sexuel / rencontre nocturne | "Faire du guacamole à minuit" |
| **Nectar** | Liquide sucré | Fluides intimes, essence personnelle | "Mon nectar c'est du premium" |
| **Mûr(e)** | Fruit mûr | Prêt(e), disponible | "Un fruit vraiment mûr" |
| **Confiture** | Conserve sucrée | Se faire avoir / être naïf | "Pourquoi elle fait sa confiture ?" |
| **Tartiner** | Étaler sur du pain | Flirter, papillonner | "Il tartine partout" |
| **Crémeux** | Texture lisse | Manipulateur, doucereux | "Restez smooth, restez crémeux" |
| **Onctueux** | Texture veloutée | Charmeur excessif | "C'est pas ma faute si j'suis onctueux" |
| **Salade de fruits** | Mélange de fruits | Situation amoureuse chaotique | "Cette villa est une salade de fruits" |
| **Confit(e)** | Fruit confit | Faux, maquillé (trahison confite) | "Cette fille est confite de mensonges" |
| **Zeste** | Écorce de citron | Piquant, vérité acide | "Mon zeste de vérité" |
| **Acide** | Goût acide | Agressif, blessant (mais honnête) | "T'es acide mais t'es loyal" |
| **Chair** | Chair du fruit | Corps, intimité | "Sa chair tendre" |
| **Queue de cerise** | Tige de cerise | Petit détail, rien du tout | — |
| **BBL** | — | Brazilian Butt Lift (chirurgie) | "J'ai pas fait mon BBL pour rester en cuisine" |
| **Premium** | — | De qualité supérieure | "Mon nectar c'est du premium" |

### Règles d'utilisation

1. **Minimum 3-4 double-sens par épisode** — c'est la signature
2. **Distribuer sur plusieurs personnages** — pas tout chez un seul
3. **Naturel dans le contexte** — le personnage parle de FRUITS, le public entend autre chose
4. **Jamais expliqué** — ne JAMAIS faire un clin d'œil au public, le personnage est sincère
5. **Progressif** — les épisodes suivants peuvent utiliser les termes déjà établis sans les réintroduire

---

## 5. Vocabulaire Gen Z 2026

**Principe** : distribuer sans spam. Max 1-2 utilisations par expression dans TOUTE la saison.

### Distribution par personnage

**Citron porte 70%** :
- "frère" — dans chaque intervention (catchphrase)
- "wallah" — ponctuation d'emphase, 2-3 fois par épisode max
- "six seven" — notation sur 10 d'une situation (1-2 fois par saison)
- "insane" — réaction extrême
- "Nasdas" — expression de désolation/rejet (1 fois par saison)
- "La France à Macron elle est finie" — comparaison politique comique (1 fois)
- "Squeezie" — référence influenceur (1 fois)
- "no cap" — "sans mentir" (1-2 fois)
- "bro" — synonyme de "frère" en alternance

**Mangue** :
- "BBL" — référence chirurgie esthétique (2-3 fois max)
- "premium" — qualité supérieure (signature)
- "c'est giving" — "ça donne" (1 fois)
- "tropical queen" — auto-description

**Fraise** :
- "red flag" / "red fruit" — jeu de mots drapeau rouge (2-3 fois)
- "c'est dead" — c'est mort, c'est fini
- "ghosté" — ignoré sans explication
- "genre" — ponctuation narrative

**Avocat et Cerise** : vocabulaire plus classique, pas d'argot Gen Z prononcé.

**Grenadine** : professionnelle, pas d'argot. Dit "mes bébés" au public.

---

## 6. Arc narratif S01 complet

### Structure en 4 actes

**Acte 1 — Présentation et Tension (EP01-02)**
- Les 5 candidats arrivent, présentés par Grenadine
- Triangle Fraise-Avocat-Mangue s'installe immédiatement
- Cerise plante les premières graines de manipulation
- Citron s'installe comme narrateur sarcastique

**Acte 2 — Alliances et Trahison (EP03-04)**
- Alliance Fraise-Citron ("le pacte acide-sucré")
- Cerise double jeu : rapporte à Avocat les plans de Fraise
- Pool party : Cerise embrasse Avocat devant tout le monde
- Tension maximale entre Fraise et Mangue

**Acte 3 — Exposition et Jugement (EP05-06)**
- Citron montre à Fraise les preuves de la trahison de Cerise (screenshots)
- Confrontation : Fraise traite Cerise de "prune"
- Cerise révèle le secret du kiwi de Fraise (elle a embrassé un kiwi avant la villa)
- Tribunal des fruits : vote d'élimination, Mangue éliminée mais REFUSE de partir

**Acte 4 — Résolution (EP07-08)**
- Mangue revient en "invitée spéciale"
- Avocat craque et fait une déclaration sincère à Fraise
- Cerise est pleinement démasquée, promet vengeance en S02
- Cliffhanger : silhouette dorée d'un Ananas qui entre dans la villa

### Épisodes détaillés

| EP | Titre | Scènes | Lignes | Beat principal | Confessionnal |
|----|-------|--------|--------|----------------|---------------|
| 01 | Bienvenue dans la Villa | 25 | 77 | Arrivées, 1er dîner, jacuzzi, Cerise plante sa graine | Citron/Cerise |
| 02 | Le Jus de Vérité | 7 | 13 | Jeu bouteille, "jus premium", Fraise explose, emojis mûrs | Fraise/Citron |
| 03 | Alliance Acide | 6 | 11 | Pacte Fraise-Citron, Cerise balance, guacamole 2h du mat | Citron/Fraise |
| 04 | La Nuit des Noyaux | 7 | 12 | Pool party, BBL moonlight, Cerise croques Avocat | Mangue/Cerise |
| 05 | Trahison Confite | 7 | 13 | Screenshots, confrontation "prune", secret kiwi | Fraise/Avocat |
| 06 | Le Tribunal des Fruits | 7 | 12 | Réquisitoires, vote, Mangue refuse de partir | Citron/Mangue |
| 07 | Presser Jusqu'au Bout | 6 | 12 | Retour Mangue, aveu Avocat, déclaration | Avocat/Fraise+Mangue |
| 08 | La Finale du Nectar | 7 | 14 | Conditions de Fraise, Cerise unmasked, tease Ananas S02 | Citron/Citron |

---

## 7. Structure d'un épisode

### Épisode standard (EP02-08)

```
Scène 1 — COLD OPEN CONFESSIONNAL
  Speaker : selon rotation (voir tableau §3)
  Durée : 2 lignes, 10-20s
  Contenu : tease/résumé du drama à venir, ton conspiratif

Scène 2-5 — SCENES D'ACTION
  Speakers : 1-3 personnages par scène
  Durée : 2-3 lignes par scène, 10-30s chacune
  Contenu : confrontation, jeu, révélation, flirt, trahison
  Note : 1 seul speaker par segment LTX vidéo

Scène 6-7 — REACTIONS + CLOSE CONFESSIONNAL
  Speaker : confessionnal selon rotation
  Durée : 2 lignes, 10-20s
  Contenu : cliffhanger, tease épisode suivant
```

### EP01 — Le pilote (exception)

EP01 est structuré en arrivées successives avec Grenadine comme guide :
```
Grenadine intro → Accueil Fraise → Confessionnal Fraise → Accueil Mangue → 
Confessionnal Fraise (réaction) → Accueil Citron → Confessionnal Citron → 
Accueil Cerise → Confessionnal Cerise → Accueil Avocat → Confessionnaux multiples →
Dîner → Jacuzzi → Manipulation Cerise → Cliffhanger → Grenadine outro
```

---

## 8. Format du script JSON

### Structure

```json
{
  "episode": "s01e02",
  "title": "Le Jus de Vérité",
  "scenes": [
    {
      "scene_id": 1,
      "description": "COLD OPEN — Fraise au confessionnal, tease le jeu.",
      "image_prompt": "Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, [éclairage spécifique]. [Décor détaillé]. [Character card complet du speaker]. [Pose, expression, énergie].",
      "image_seed": 810,
      "ltx_prompt": "The [character] [action]. [His/Her] mouth opens and closes with visible lip movements synchronized with speech. [Expressions faciales]. [Éclairage]. Static camera, no movement, no zoom, no lateral motion.",
      "lines": [
        {
          "speaker": "fraise",
          "text": "On a joué au jus de vérité ce soir. Genre tu tournes la bouteille..."
        }
      ]
    }
  ]
}
```

### Champs par scène

| Champ | Type | Obligatoire | Description |
|-------|------|-------------|-------------|
| `scene_id` | int | Oui | Numéro séquentiel (1, 2, 3...) |
| `description` | string | Oui | Mise en scène (lieu, personnages, ambiance, action) |
| `image_prompt` | string | Oui | Prompt Flux 2 Dev complet (character card inclus, 720×1280) |
| `image_seed` | int | Oui | Seed pour reproductibilité |
| `ltx_prompt` | string | Oui | Prompt LTX pour l'animation lip-sync |
| `lines[]` | array | Oui | Lignes de dialogue |
| `lines[].speaker` | string | Oui | ID du speaker (minuscule : "fraise", "avocat", etc.) |
| `lines[].text` | string | Oui | Texte de dialogue (80-160 chars) |

### Règles pour image_prompt

1. **TOUJOURS** commencer par "Vertical 9:16 medium/tight close-up, 3D Pixar-quality render"
2. **TOUJOURS** inclure "hyper-detailed textures, subsurface scattering on fruit skin"
3. **TOUJOURS** inclure le character card COMPLET du speaker (copié depuis config.json)
4. **TOUJOURS** préciser la pose, l'expression, et l'énergie de la scène
5. **TOUJOURS** inclure le décor en arrière-plan (villa, confessionnal, terrasse, etc.)
6. **TOUJOURS** terminer par le type d'éclairage et l'énergie

### Règles pour ltx_prompt

1. **TOUJOURS** décrire le mouvement de bouche : "mouth opens and closes with visible lip movements synchronized with speech"
2. **TOUJOURS** finir par "Static camera, no movement, no zoom, no lateral motion"
3. **JAMAIS** de mouvement latéral (hallucinations en vertical)
4. **1 seul personnage** par prompt LTX (jamais deux ensemble, sauf EP08 scène 6)
5. La bouche doit être **proéminente** et visible dans le cadrage

---

## 9. Pipeline technique — Vue d'ensemble

```
Script JSON (scenes[].lines[])
  → Voice refs (Qwen3 VoiceDesign, 1 par personnage, LOCKED)
    → TTS par ligne (Qwen3 VoiceDesign, speaker-specific seeds)
      → Padding audio (0.5s start, 0.3s end pour LTX warmup)
        → Images Flux 2 Dev (1 par scène, 720×1280)
          → LTX Video (audio-conditioned, relay-frame entre lignes)
            → Assemblage (concat segments → MP4 final)
```

**Hardware** : RTX 3090 24 GB, Ubuntu 22.04, 64 GB RAM
**GPU exclusivité** : 1 seul job GPU à la fois. Kill ComfyUI avant TTS, et inversement.
**Tout sur le SSD** : `/media/adam/ssd1to/` — jamais /tmp, jamais /home

---

## 10. Étape 1 — Voix de référence

### Principe

Chaque personnage a UNE voix de référence WAV, générée par VoiceDesign à partir d'une instruction textuelle. Cette ref est **LOCKED** — elle ne sera JAMAIS régénérée.

**ATTENTION** : VoiceDesign n'est PAS reproductible entre sessions. Le même (seed + instruct) peut donner une voix différente la prochaine fois. Le fichier WAV est la SEULE source de vérité.

### Commande

```bash
# Kill ComfyUI d'abord
python -c "from shared.comfyui_client import stop_comfyui; stop_comfyui()"

# Générer une voix de test pour un personnage
.venv_qwen_tts/bin/python 04_tts/tts_qwen_raw.py \
  --text "Bonjour, bienvenue dans la villa des fruits." \
  --instruct "A sensual, confident French woman in her mid 20s..." \
  --language French \
  --temperature 0.85 \
  --repetition-penalty 1.10 \
  --seed 200 \
  --output projects/fraise_vs_avocat/segments/s01e01/voice_ref_fraise_test.wav
```

### Processus

1. Générer 3-5 variantes (seeds différents)
2. Écouter, choisir la meilleure
3. Renommer en `voice_ref_{speaker}.wav`
4. **LOCK** — ne plus jamais modifier ou regénérer
5. Utiliser comme référence de consistance pour le review

---

## 11. Étape 2 — TTS multi-personnages

### Commande principale

```bash
python scripts/generators/generate_project.py --project fraise_vs_avocat
```

Ou individuellement :

```bash
.venv_qwen_tts/bin/python 04_tts/tts_qwen_raw.py \
  --text "Bienvenue dans la Villa des Fruits." \
  --instruct "A sensual, confident French woman..." \
  --language French \
  --temperature 0.85 \
  --repetition-penalty 1.10 \
  --seed 200 \
  --output segments/s01e01/000_grenadine.wav
```

### Nommage des fichiers audio

```
{NNN}_{speaker}.wav           — Audio TTS brut
{NNN}_{speaker}_padded.wav    — Audio avec padding (0.5s start + 0.3s end)
```

Où `NNN` = index 0-based de la ligne dans le script (000, 001, 002...).

### Paramètres par personnage

| Personnage | Instruct | Seed | Temp | Rep.Pen |
|-----------|----------|------|------|---------|
| Grenadine | TV presenter, warm authority | 700 | 0.85 | 1.05 |
| Fraise | Sensual confident woman, dramatic | 200 | 0.85 | 1.10 |
| Avocat | Smooth deep male, charming | 300 | 1.00 | 1.05 |
| Mangue | Husky slow woman, Dubai accent | 400 | 0.90 | 1.08 |
| Citron | Nasal fast YouTuber, sarcastic | 500 | 0.95 | 1.12 |
| Cerise | High sweet innocent, whispers | 600 | 0.80 | 1.15 |

---

## 12. Étape 3 — Images (Flux 2 Dev)

### Une image par scène

Chaque scène a UN `image_prompt` dans le script. Ce prompt génère l'image de fond / le plan du speaker principal.

### Commande

```bash
# Lancer ComfyUI
bash launch_comfyui.sh

# Via generate_project.py (automatique)
python scripts/generators/generate_project.py --project fraise_vs_avocat
```

### Paramètres Flux 2 Dev

| Paramètre | Valeur |
|-----------|--------|
| Modèle | `flux2_dev_fp8mixed.safetensors` |
| Text encoder | `mistral_3_small_flux2_fp8.safetensors` |
| VAE | `flux2-vae.safetensors` |
| Steps | 28 |
| CFG | 3.5 |
| Seed | depuis `image_seed` du script |
| Resolution | 720×1280 (9:16 vertical) |
| Vitesse | ~25s/image |

### Nommage

```
scene_01.png, scene_02.png, ...   — 1 par scène
speaker_fraise.png, speaker_avocat.png, ...   — Portraits (générés 1 fois)
```

### Character card dans le prompt

Le `image_prompt` de chaque scène DOIT inclure le character card complet du speaker (copié de `config.json > speakers > {speaker} > image_prompt`). C'est ce qui assure la cohérence visuelle.

---

## 13. Étape 4 — Vidéo LTX (lip-sync)

### Principe

Chaque ligne de dialogue génère UN segment vidéo LTX. Le personnage est animé avec lip-sync audio-conditioned.

### Règles critiques

1. **1 personnage par segment** — JAMAIS deux bouches visibles en même temps
2. **Bouche proéminente** — le cadrage doit montrer la bouche clairement
3. **Static camera** — JAMAIS de mouvement latéral (hallucination en vertical 9:16)
4. **Relay-frame** — quand le même speaker continue, la dernière frame de la vidéo précédente devient l'image d'entrée de la suivante
5. **Speaker change = nouvelle image** — quand un nouveau personnage parle, charger son portrait/image de scène

### Prompt LTX fixe (suffix)

```
Character speaks directly to camera with animated facial expressions and mouth movement.
Expressive 3D animation. Pink and purple mood lighting shifting and pulsing gently on
the luxury reality TV set background. Soft studio lights flickering.
```

Ce suffix est défini dans `config.json > ltx_prompt`.

### Padding audio

```
pad_start = 0.5s   — silence au début (LTX warm-up)
pad_end   = 0.3s   — silence à la fin (transition)
```

Le padding est retiré après génération LTX ("depadding") pour un montage propre.

### Nommage

```
{NNN}_{speaker}_ltx_hd.mp4    — Vidéo LTX HD
{NNN}_lastframe.png            — Dernière frame (relay-frame)
```

---

## 14. Étape 5 — Assemblage

### Commande

```bash
# Via le script overnight
python scripts/batch/run_overnight_batch.py --project fraise_vs_avocat --episode s01e02

# Ou concat manuelle
ffmpeg -f concat -safe 0 -i filelist.txt -c copy output/s01e02_final.mp4
```

### Pipeline d'assemblage

1. Collecter tous les `{NNN}_{speaker}_ltx_hd.mp4` dans l'ordre
2. Depadder chaque segment (retirer le silence de warm-up)
3. Remplacer l'audio LTX par l'audio TTS propre (sans padding)
4. Concaténer les segments
5. Sauver dans `output/s01e{NN}_final.mp4`

---

## 15. Étape 6 — Review (Viewer)

### Lancer

```bash
source .venv/bin/activate
python storyboard_viewer.py --port 8765
# Ouvrir http://localhost:8765 → sélectionner fraise_vs_avocat
```

### Modes d'affichage (clic milieu pour cycler)

1. **Skeleton** — structure du script, dialogues, pas d'assets
2. **Preview Images** — images Flux avec verdicts (A/P/R)
3. **Preview Videos** — vidéos LTX avec lecture

### Verdicts

- **Approved** (A) — validé pour production
- **Passable** (P) — acceptable mais pas parfait, NON validé
- **Rejected** (R) — à regénérer

---

## 16. Lineage et manifests

### Fichiers de lineage

| Fichier | Contenu |
|---------|---------|
| `voice_manifest.json` | Modèle TTS, speakers, seeds, durées |
| `image_manifest.json` | Modèle image, seeds, résolution, prompts |
| `ltx_manifest.json` | Modèle vidéo, segments, relay-frames |
| `tracking.json` | Verdicts par ligne/variant |
| `output_manifest.json` | Vidéos finales avec dates |

### Règles

- **TOUJOURS** mettre à jour le manifest après génération
- **TOUJOURS** via les scripts du pipeline (jamais d'API directe)
- **GARDER** tous les intermédiaires (WAV, PNG lastframe, versions)
- Les manifests obsolètes vont dans `_archive/` (jamais supprimés)

---

## 17. Règles absolues

### INTERDICTIONS

1. **JAMAIS supprimer un asset** — versionner (v1, v2, v3...)
2. **JAMAIS écraser une voix de référence** — les WAV refs sont LOCKED
3. **JAMAIS mixer les venvs** — TTS dans `.venv_qwen_tts`, ComfyUI dans `.venv_comfyui`
4. **JAMAIS lancer TTS et ComfyUI en même temps** — conflit GPU
5. **JAMAIS 2 bouches visibles** dans un segment LTX
6. **JAMAIS de mouvement latéral** dans un prompt LTX
7. **JAMAIS de MAJUSCULES** pour l'emphase dans le texte
8. **JAMAIS écrire hors du SSD** — tout sur `/media/adam/ssd1to/`
9. **JAMAIS générer hors du pipeline** — toujours via les scripts batch

### OBLIGATIONS

1. **TOUJOURS** 1 personnage par segment LTX avec bouche visible
2. **TOUJOURS** character card complet dans les prompts image
3. **TOUJOURS** confessionnal bookend (open + close)
4. **TOUJOURS** min 3-4 double-sens par épisode
5. **TOUJOURS** vérifier les verdicts avant de regénérer
6. **TOUJOURS** relay-frame quand même speaker continue

---

## 18. Paramètres ML

| Stage | Modèle | Params clés | VRAM |
|-------|--------|-------------|------|
| TTS VoiceDesign | Qwen3-TTS-12Hz-1.7B-VoiceDesign | seed/temp/rep_pen par personnage | ~6 GB |
| Images | Flux 2 Dev fp8 | steps=28, cfg=3.5, 720×1280 | ~16 GB |
| Vidéo LTX | LTX-2.3 fp8 | audio-conditioned, 720×1280, 30fps | ~24 GB |
| Assemblage | FFmpeg | libx264, crf=18 | CPU |

---

## Annexe A — EP01 scène par scène (référence d'écriture)

EP01 est le **modèle de référence** pour comprendre le ton, le rythme, et la dynamique des personnages. 25 scènes, 77 lignes.

**Structure** : Grenadine accueille chaque candidat → confessionnal de réaction → dîner → jacuzzi → manipulation Cerise → cliffhanger.

**Moments clés** :
- Scène 4 : Mangue entre au ralenti, "Mangue est arrivée. Vous pouvez applaudir."
- Scène 5 : Fraise réagit — "Qui fait ça dans la vraie vie ? Personne parle de soi à la troisième personne sauf les psychopathes et les footballeurs."
- Scène 9 : Cerise révèle sa vraie nature — "Mignonne ça veut dire inoffensive. Et inoffensive ça veut dire que personne te surveille. Parfait."
- Scène 12 : Citron sur le trébuchement d'Avocat — "Ses yeux ils ont fait comme les machines à sous. JACKPOT."
- Scène 16 : Cerise observe tout — "Fraise avait les mâchoires tellement serrées que j'ai cru qu'elle allait briser son verre. Moi j'dis rien hein. Ma jumelle prend des notes."
- Scène 22 : Cerise manipule Fraise — "Sa main était vachement basse sous l'eau à un moment."
- Scène 24 : Cliffhanger — "Sa main. Sous l'eau. Avec la Mangue. Si c'est vrai, demain matin, j'le fume."

Le script complet d'EP01 est dans `script_s01e01.json`.

---

## Annexe B — Running gags et continuité

### 5 running gags à maintenir sur toute la saison

1. **La jumelle de Cerise** — Cerise accuse sa "jumelle" endormie sur son épaule de tout. Les autres détruisent l'excuse progressivement. EP05 : Citron révèle "ELLE N'A PAS DE JUMELLE". EP08 : Cerise promet le retour de la jumelle en S02.

2. **Le guacamole** — Euphémisme pour les rencontres nocturnes d'Avocat. "Faire du guacamole à minuit." Introduit EP03, revient EP05, EP07, EP08.

3. **Le nectar premium** — Mangue insiste sur la qualité supérieure de son jus. Sert à la fois de fierté et de provocation envers Fraise. Chaque apparition de Mangue inclut au moins une référence "premium".

4. **L'acide de Citron** — Ses vérités piquantes que personne ne veut entendre. Son acidité est présentée comme un défaut au début, puis comme une qualité (EP07 : "T'es acide mais t'es mon acide").

5. **Le noyau qui bat** — Avocat prétend avoir un cœur (un noyau qui bat). Comique parce qu'un noyau ne bat pas. EP07 : "Mon noyau bat que pour toi." EP08 : "Techniquement les noyaux ne battent pas. Mais tu vois l'idée."

### Continuité inter-épisodes

- Chaque épisode fait référence aux événements des épisodes précédents
- Les catchphrases se construisent et évoluent
- Le vocabulaire double-sens s'enrichit progressivement (nouveaux termes à chaque épisode)
- Cerise devient progressivement moins subtile (le masque glisse)
- Avocat devient progressivement plus vulnérable

### Tease S02

- **Ananas** : rappeur, lunettes Versace, couronne naturelle, baggy or
- **Cerise "version noire"** : retour sans masque d'innocence
- Annoncé en EP08 scène 7 par Citron

---

## Annexe C — Audit technique complet (14/04/2026)

### C.1 Inventaire complet des assets

#### Scripts (localisation canonique)

| Fichier | Taille | Format | Statut |
|---------|--------|--------|--------|
| `script_s01e01.json` (racine) | 19 KB | scenes[] (25 scènes, 77 lignes) | **CANONIQUE** (rewrite complet Grenadine) |
| `script_s01e02.json` (racine) | 12.5 KB | scenes[] (7 scènes, 13 lignes) | **CANONIQUE** |
| `script_s01e03.json` — `script_s01e08.json` | 10-12 KB | scenes[] (6-7 scènes, 11-14 lignes) | **CANONIQUE** |

#### Scripts legacy (dans `scripts/`, ne PAS utiliser)

| Fichier | Note |
|---------|------|
| `scripts/script_s01e01_v1_lines.json` | Format lines[] (12 lignes), obsolète |
| `scripts/script_s01e01_v2_scenes.json` | 7 scènes, ancien format |
| `scripts/script_s01e01_v3_confessionnal.json` | Intermédiaire confessionnal |
| `scripts/script_s01e01_v4_old_canonical.json` | Ancien canonique pre-rewrite |
| `scripts/script_s01e01_v5_pre_rewrite.json` | Dernier avant le rewrite Grenadine |
| `scripts/script_s01e02_v1_old_canonical.json` | Ancien EP02 (lignes format) |

**Attention** : `generate_project.py` lit `script["lines"]` (format flat). Les scripts canoniques actuels utilisent `scenes[].lines[]`. Il faut soit adapter le script, soit utiliser `normalize_script()`.

#### Segments produits

| Répertoire | MP4 | WAV | PNG | JSON | Taille | Statut |
|-----------|-----|-----|-----|------|--------|--------|
| `s00e01_presentation` | 6 | 14 | 8 | 2 | 13M | Complet, 3 options |
| `s00e01_optionB_seeds` | 6 | 12 | 12 | 0 | 13M | Variante seeds |
| `s00e01_optionC_poses` | 6 | 12 | 12 | 0 | 13M | Variante poses |
| `s00e01_*_hd` | 12+12 | 12+12 | 6+6 | 0 | 27+29M | HD des 3 options |
| `s01e01` | 20 | 33 | 7 | 4 | 103M | **EN COURS** (4 lignes à fixer) |
| `s01e01_optionB/C` | 0 | 0 | 10+10 | 0 | 13+12M | Images uniquement |
| `s01e02` | 33 | 39 | 41 | 2 | 86M | **PARTIEL** |
| **s01e03 — s01e08** | — | — | — | — | — | **PAS PRODUITS** |

#### Vidéos finales (output/)

| Fichier | Taille | Statut |
|---------|--------|--------|
| `s00e01_optionA_hd_fixed.mp4` | 7.9 MB | Prêt |
| `s00e01_optionB_hd_fixed.mp4` | 7.7 MB | Prêt |
| `s00e01_optionC_hd_fixed.mp4` | 8.7 MB | Prêt |
| `s01e01_confessionnal_hd.mp4` | 21 MB | Partiel (lignes 2,3,6,7,8 manquantes) |
| `s01e01_final.mp4` | 6.7 MB | Ancien format (low-res) |
| `s01e02_final.mp4` | 11.5 MB | Complet |

### C.2 État du tracking (verdicts)

**s01e01** — 3 verdicts sur ~77 lignes :
- Ligne 1 : **approved** (v5, note "hallucination la rose devient un humain")
- Ligne 9 : **passable** (v5, note "la scène dévie")
- Ligne 2 : **rejected** (3 variants A/B/C) — "bouche de l'avocat au premier plan"
- Ligne 3 : **rejected** (3 variants A/B/C) — "fraise au premier plan bouche évidente"
- Ligne 6 : **rejected** (vidéo) — "avocat devrait parler"
- Ligne 7 : **rejected** (vidéo)
- Ligne 8 : **rejected** (vidéo v5) — "mauvais personnage qui parle"

**s01e02** — 2 verdicts sur 13 lignes :
- Ligne 8 : **rejected** (image A)
- Ligne 9 : **rejected** (image A)

**s01e03-08** : aucun tracking (non produits)

### C.3 Audit du code — `generate_project.py`

**Forces** :
- Architecture propre : TTS → Image → LTX → Concat en séquence
- Support split-screen ET close-up via config
- Relay-frame correctement implémenté (L309-316)
- Lineage via `AssetRegistry` à chaque étape
- `--start-from` pour reprendre après crash
- `--skip-image` pour ne pas regénérer les images

**Problèmes critiques** :

1. **Format incompatible** (L141) : `lines = script["lines"]` — mais les scripts canoniques utilisent `scenes[].lines[]`. Le script crash sur EP01 rewrite. **Fix** : utiliser `normalize_script()` ou aplatir les scènes.

2. **Pas de padding audio** : le code envoie l'audio brut à LTX sans `pad_audio()`. Or `guidelines.py` définit `LTX_AUDIO_PAD_START_S = 0.5` et `LTX_AUDIO_PAD_END_S = 0.3`. Le batch overnight (`run_overnight_batch.py`) fait le padding, mais `generate_project.py` ne le fait pas. **Impact** : les premières frames de chaque segment LTX sont statiques (pas de warm-up).

3. **Pas de depadding** : quand le padding est absent en entrée, il n'y a pas de depadding en sortie. Mais si on ajoute le padding, il faut aussi depadder les vidéos avant concat. Le batch overnight gère ça, pas `generate_project.py`.

4. **Pas de version tracking** : les fichiers sont nommés `{NNN}_{speaker}.mp4` sans suffixe de version. Le batch overnight ajoute `_v5`, `_hd`, etc. Les deux systèmes de nommage coexistent sans coordination.

5. **Grenadine pas dans split_config** : le config.json définit `split_config.speaker_zones` pour fraise/avocat seulement. Grenadine, Mangue, Citron, Cerise ne sont pas dans les zones. En mode split, le script crash avec `ValueError: Speaker 'grenadine' missing from split_config.speaker_zones`.

6. **Pas de validation image_prompt** : `guidelines.validate_image_prompt()` existe mais n'est pas appelé dans `generate_project.py`. Les prompts sans "close-up" passent sans erreur.

### C.4 Audit du code — `run_overnight_batch.py`

**Forces** :
- Gestion ComfyUI lifecycle (stop/start entre phases TTS et LTX)
- Padding audio correctement appliqué (0.5s + 0.3s)
- Depadding vidéo après LTX
- Replacement audio propre (TTS sans padding remplace audio LTX)
- Logging avec fichier (`LOG_FILE`) + timestamps
- Support `--skip-tts`, `--skip-ltx`, `--skip-concat`

**Problèmes** :
- Duplique `stop_comfyui()` / `ensure_comfyui()` au lieu d'utiliser `shared/comfyui_client.py` (maintenant disponible)
- Hardcodé pour bebe_animaux + fraise_vs_avocat (L7-8) — pas générique
- Pas de retry sur échec LTX (si ComfyUI timeout, le segment est perdu)

### C.5 Audit — `shared/guidelines.py`

**Excellent module**. Guidelines enforced au runtime avec validators :
- `validate_segment()` : durée (2-15s), texte, nombre de personnages
- `validate_image_prompt()` : vérifie "close-up" ou "foreground" dans le prompt
- `warn_segment()` : version soft qui retourne des warnings
- Constantes centralisées : padding, lipsync suffix, max chars

**Problème** : `validate_image_prompt()` et `validate_segment()` ne sont appelés NI dans `generate_project.py` NI dans `run_overnight_batch.py`. Les validators existent mais ne sont pas intégrés dans le pipeline.

### C.6 Best practices pour les futures générations

#### Pattern à suivre

1. **Toujours utiliser `normalize_script()`** pour aplatir les scènes en shots :
```python
from shared.script_schema import normalize_script
shots = normalize_script(script)  # scenes[].lines[] → flat Shot list
```

2. **Toujours padder l'audio avant LTX** :
```python
from shared.ffmpeg_utils import pad_audio
from shared.guidelines import LTX_AUDIO_PAD_START_S, LTX_AUDIO_PAD_END_S
pad_audio(tts_path, padded_path, pad_start=LTX_AUDIO_PAD_START_S, pad_end=LTX_AUDIO_PAD_END_S)
```

3. **Toujours depadder la vidéo après LTX** :
```python
from shared.ffmpeg_utils import depad_video
depad_video(ltx_path, depadded_path, pad_start=LTX_AUDIO_PAD_START_S, pad_end=LTX_AUDIO_PAD_END_S)
```

4. **Toujours valider les segments** :
```python
from shared.guidelines import validate_segment, validate_image_prompt
validate_segment(duration_s, text, n_characters=1)
validate_image_prompt(image_prompt)
```

5. **Toujours versionner les outputs** : `{NNN}_{speaker}_ltx_v{N}.mp4` — jamais écraser un fichier existant.

6. **Toujours utiliser le character card complet** dans les prompts image. Le copier depuis `config.json > speakers > {id} > image_prompt`.

7. **Toujours extraire la lastframe** après chaque vidéo LTX pour le relay-frame suivant.

#### Anti-patterns à éviter

1. **NE PAS accéder à `script["lines"]` directement** — utiliser `normalize_script()`
2. **NE PAS envoyer l'audio brut à LTX** — toujours padder
3. **NE PAS oublier le depadding** — sinon les transitions ont 0.5s de silence
4. **NE PAS mettre 2+ bouches visibles** dans un segment LTX
5. **NE PAS dupliquer stop/ensure_comfyui** — utiliser `shared.comfyui_client`
6. **NE PAS ignorer les validators** de `guidelines.py`
7. **NE PAS hardcoder des paths de fichiers** — utiliser `AssetDiscovery`

#### Checklist production épisode

```
PRE-PRODUCTION
[ ] Script canonique en racine : script_s01e{NN}.json (format scenes[].lines[])
[ ] Tous les speakers référencés existent dans config.json
[ ] image_prompt inclut le character card complet pour chaque scène
[ ] ltx_prompt inclut "mouth opens and closes" et "Static camera, no lateral"
[ ] Texte : 80-160 chars par ligne, pas de MAJUSCULES
[ ] Min 3-4 double-sens fruitiers
[ ] Confessionnal bookend (open + close)

AUDIO
[ ] ComfyUI arrêté (VRAM libre)
[ ] TTS généré pour chaque ligne (6 voix distinctes)
[ ] Audio paddé (0.5s + 0.3s)
[ ] Manifests sauvés

IMAGES
[ ] ComfyUI lancé
[ ] 1 image Flux par scène (720×1280)
[ ] Character card dans chaque prompt
[ ] validate_image_prompt() passé

VIDÉO
[ ] 1 segment LTX par ligne
[ ] Relay-frame entre lignes de même speaker
[ ] Nouvelle image quand speaker change
[ ] Depadding après LTX
[ ] Lastframe extraite pour chaque segment

ASSEMBLAGE
[ ] Concat de tous les segments depaddés
[ ] Audio propre (TTS sans padding) remplace audio LTX
[ ] Vidéo finale dans output/
[ ] Output manifest mis à jour

REVIEW
[ ] Viewer lancé, épisode visible
[ ] Verdicts pour chaque ligne
[ ] Rejected → analyser → corriger prompt → regénérer
```

### C.7 Problèmes ouverts et dette technique

| # | Sévérité | Problème | Impact |
|---|----------|----------|--------|
| 1 | **CRITIQUE** | `generate_project.py` L141 lit `script["lines"]` mais scripts canoniques utilisent `scenes[].lines[]` | Crash sur EP01+ rewrite |
| 2 | **HAUTE** | Pas de padding audio dans `generate_project.py` | Lip-sync pauvre (pas de warm-up LTX) |
| 3 | **HAUTE** | Pas de depadding vidéo dans `generate_project.py` | 0.5s de silence entre chaque segment |
| 4 | **HAUTE** | Grenadine/Mangue/Citron/Cerise absents de `split_config` | Crash en mode split si ces persos parlent |
| 5 | **MOYENNE** | Validators `guidelines.py` non intégrés dans les scripts | Pas d'enforcement au runtime |
| 6 | **MOYENNE** | `run_overnight_batch.py` duplique stop/ensure_comfyui | Maintenance double |
| 7 | **BASSE** | Versioning incohérent (`_v5`, `_hd`, `_clean` vs rien) | Confusion sur la version courante |
| 8 | **BASSE** | 6 épisodes (EP03-08) pas encore produits | Backlog de production |

### C.8 Recommandations prioritaires

1. **Fix `generate_project.py`** : remplacer `script["lines"]` par `normalize_script(script)` pour supporter `scenes[].lines[]`
2. **Ajouter padding/depadding** dans `generate_project.py` (copier le pattern de `run_overnight_batch.py`)
3. **Intégrer les validators** `guidelines.validate_segment()` et `validate_image_prompt()` dans le pipeline
4. **Migrer `run_overnight_batch.py`** vers `shared.comfyui_client.stop_comfyui/ensure_comfyui`
5. **Étendre `split_config`** pour supporter les 6 personnages (ou abandonner split-screen au profit du close-up qui fonctionne)
