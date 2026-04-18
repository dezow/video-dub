# GUIDE DE PRODUCTION — ZIZI FRUITS MEGA FRUITS

> **Version** : C (definitive)
> **Derniere mise a jour** : 15/04/2026
> **Statut** : ACTIF — Refonte mise en scene S01
> **Ce document est la SEULE SOURCE DE VERITE pour ce projet.**

---

## TABLE DES MATIERES

1. [Project Overview](#part-1--project-overview)
2. [Les 8 Personnages](#part-2--les-8-personnages)
3. [Regles d'Ecriture](#part-3--regles-decriture)
4. [Regles de Prompts Image](#part-4--regles-de-prompts-image)
5. [Regles LTX Video](#part-5--regles-ltx-video)
6. [Pipeline Technique](#part-6--pipeline-technique)
7. [Lineage et Assets](#part-7--lineage--assets)
8. [Guide des Episodes S01](#part-8--guide-des-episodes-s01)
9. [Erreurs Courantes](#part-9--erreurs-courantes)

---

## PART 1 — PROJECT OVERVIEW

### Titre

**Zizi Fruits Mega Fruits**
(TTS-friendly : "Zizi fruits Mega fruits")

### Pitch

Tele-realite dramatique et sexy entre 8 fruits anthropomorphes 3D style Pixar. Huit candidats debarquent dans une villa de luxe pour une semaine de drague, trahisons, alliances et confrontations. Chaque fruit a un corps ENTIEREMENT compose de sa matiere fruitiere — pas de peau humaine. L'humour repose sur du drama brut de tele-realite (insultes, provocations, attaques directes) assaisonne de double-sens fruitiers salaces. Le public cible ne regarde pas pour les jeux de mots — il regarde pour le chaos.

### Format

| Parametre | Valeur |
|-----------|--------|
| Duree par episode | 60-120 secondes |
| Nombre de shots | 25-40 par episode |
| Duree par shot | 1.5-5 secondes |
| Format | Vertical 9:16 (TikTok/Reels/Shorts) |
| Resolution image | 720x1280 |
| Resolution video | 720x1280 |
| Style visuel | 3D Pixar-quality, subsurface scattering |
| Eclairage | Mood lighting rose/violet/or, plateau TV luxe |
| Ton | PG-13 suggestif pousse au maximum, JAMAIS explicite |
| Saison 1 | 8 episodes, "La Villa des Fruits" |

### Public cible

Zoomers 12-25 ans, consommateurs de TikTok, Reels, Shorts. Familiers avec :
- La tele-realite francaise (Les Marseillais, La Villa des Coeurs Brises)
- Le slang internet 2025-2026 (Nasdas, six seven, brainrot, Ohio, etc.)
- Le contenu suggestif/provocant (Tentafruits, meowmeowaiart)
- Les fruits anthropomorphes sexy comme format viral

### Inspirations

| Source | Ce qu'on prend |
|--------|---------------|
| **Tentafruits** | Fruits anthropomorphes suggestifs, double-sens, ton PG-13+ |
| **Les Marseillais / La Villa** | Drama brut, insultes directes, gossip cru, confrontations face camera |
| **@meowmeowaiart** | Style visuel 3D Pixar pour personnages non-humains |
| **@philipfinch808** | Format TikTok court, hook viral en 5 secondes |

### Historique des versions

| Version | Periode | Personnages | Statut | Raison du changement |
|---------|---------|-------------|--------|---------------------|
| **A** | Mars 2026 | 5 (Fraise, Avocat, Mangue, Citron, Cerise) | ARCHIVE | Dialogues trop lisses, pas assez de drama brut |
| **B** | Avril 2026 | 5 (memes) | ARCHIVE | Amelioration du ton mais cast trop reduit |
| **C** | Avril 2026 | 8 (+ Ananas, Grenadine, Banane, Melon) | ACTIF | Cast elargi, Avocat remplace par Ananas comme player principal, ton reality TV brut, sexy sans limite |

**Changements majeurs A vers C :**
- Avocat retire du cast actif (remplace par Ananas comme love interest principal)
- Grenadine ajoutee comme presentatrice (anciennement narrateur off)
- Banane ajoute comme fuckboy comic relief
- Melon ajoute comme intello sarcastique (inspire Etoiles streamer)
- "guacamole" remplace par "smoothie tropical" / "smoothie clandestin"
- Titre change de "Les Fruits de l'Amour" a "Zizi Fruits Mega Fruits"
- Sexy passe de "1 shot par episode" a "minimum 40% des shots"
- Dialogues passes de "jeux de mots fruitiers" a "drama brut de tele-realite"

---

## PART 2 — LES 8 PERSONNAGES

### 2.1 FRAISE — La Drama Queen

| Parametre | Valeur |
|-----------|--------|
| Age | 23 ans |
| Role | Protagoniste, drama queen, coeur du triangle amoureux |
| Seed image | 555 |
| Backend TTS | qwen3 |
| Seed voix | 200 |
| Temperature | 0.85 |
| Repetition penalty | 1.10 |

**Character card (COPIER VERBATIM dans chaque prompt) :**
```
An anthropomorphic strawberry with a smooth red strawberry-shaped head, small green leaf crown on top, large expressive green cartoon eyes with long black eyelashes. Humanoid female body made entirely of smooth red strawberry-colored skin matching her fruit head, with visible seed texture covering her entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Generous voluptuous curves, tiny waist, wide hips. Sparkly pink mini dress, gold hoop earrings, pink stiletto heels, gold anklet bracelet. Her face is very expressive and dramatic with a small cute nose.
```

**Clause fruit body :** "red strawberry material with visible seed dimples"

**Instruct voix :** A sensual, confident French woman in her mid 20s. Warm breathy voice with a seductive undertone, like a reality TV star who knows she is attractive. Clear Parisian French, expressive and dramatic but never shrill. Smooth vocal delivery with occasional playful inflections.

**Vocabulaire qu'elle utilise :**
- red flag / red fruit, c'est dead, ghoste, le seum, en goumin, mon pain, c'est ouf, partir en coulis, dinguerie
- Catchphrases : "Mon jus vaut de l'or", "Je suis pas ta confiture", "Red flag ? Non, red FRUIT"
- Double-sens : jus, nectar, croquer, presser, confiture, saigner, piquante, sucree

**Vocabulaire qu'elle n'utilise JAMAIS :**
- Slang internet lourd (Nasdas, six seven, brainrot, Ohio, NPC) — c'est le territoire de Citron
- 3eme personne — c'est le tic de Mangue
- References culturelles random — c'est Melon
- "ma forme parle d'elle-meme" — c'est Banane

---

### 2.2 ANANAS — Le Rappeur / Bad Boy

| Parametre | Valeur |
|-----------|--------|
| Age | 27 ans |
| Role | Love interest principal, player charmeur, centre du triangle |
| Seed image | 570 |
| Backend TTS | qwen3 |
| Seed voix | 300 |
| Temperature | 1.0 |
| Repetition penalty | 1.05 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, a natural spiky green leaf crown on top like a mohawk. Large confident dark brown eyes, strong jaw, charming asymmetric smirk with a gold grill on lower teeth. Humanoid male body made entirely of smooth golden-brown pineapple-colored skin matching his fruit head, with the same diamond cross-hatch texture visible on his entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Tall and muscular, broad shoulders, defined chest visible through an open black silk shirt. Thick gold Cuban link chain, Versace-style gold sunglasses pushed up into the leaf crown, black designer joggers, gold high-top sneakers. Gold rings on both hands. Swagger posture, chin slightly raised.
```

**Clause fruit body :** "golden-brown pineapple material with diamond cross-hatch pattern"

**Instruct voix :** A smooth, deep French male voice, late 20s. Rapper swagger mixed with charm. Reality TV player voice — calm under pressure, slightly arrogant, with a seductive undertone. Slow, deliberate pacing with occasional fast-flow moments. Sounds like a French trap artist doing a confessional.

**Vocabulaire qu'il utilise :**
- wallah, c'est sah, sigma grindset (1x ironique), rizz, gyatt (1x), sheesh, W, ca passe creme
- Remplace "guacamole" (vocabulaire d'Avocat) par "smoothie tropical" ou "cocktail de minuit"
- Double-sens : noyau (du coeur), mur, ecrase, tartiner, smoothie

**Vocabulaire qu'il n'utilise JAMAIS :**
- Nasdas, six seven, NPC, brainrot — c'est Citron
- 3eme personne — c'est Mangue
- "en fait" / "techniquement" — c'est Melon
- "oh mon dieu" — c'est Cerise
- "ma forme parle d'elle-meme" — c'est Banane

---

### 2.3 MANGUE — La Bombe BBL

| Parametre | Valeur |
|-----------|--------|
| Age | 25 ans |
| Role | Rivale de Fraise, bombe fatale, materialiste assumee |
| Seed image | 557 |
| Backend TTS | qwen3 |
| Seed voix | 400 |
| Temperature | 0.90 |
| Repetition penalty | 1.08 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic mango with a smooth gradient orange-to-red mango-shaped head, golden highlights on the cheeks, large sultry amber eyes with thick black lashes and gold eyeshadow. Humanoid female body made entirely of smooth golden-orange mango-colored skin matching her fruit head. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Extremely generous hourglass figure, voluptuous curves, wide hips, tiny waist, thick thighs. Tight gold lamé bodycon dress that barely reaches mid-thigh, chunky gold bracelets on both wrists, gold belly chain visible at the waist, platform gold heels. Lips always slightly parted in a pouty expression.
```

**Clause fruit body :** "golden-orange mango material"

**Instruct voix :** A husky, slow French woman's voice, mid 20s. Slightly exotic accent as if she just returned from Dubai. Every word is a purr, with suggestive pauses between sentences. Confident, materialistic, speaks about herself in the third person. Sensual and commanding.

**TIC CRITIQUE : Parle EXCLUSIVEMENT a la 3eme personne.** "Mangue fait ce qu'elle veut." "Mangue s'en bat les couilles." Jamais "je" sauf en moment de faiblesse extreme (qui n'arrive jamais en S01).

**Vocabulaire qu'elle utilise :**
- BBL, BBL walk, BBL energy, c'est giving, slay, main character energy, pain brioche (sur elle-meme), thirst trap, tropical queen
- Catchphrases : "Mangue prend ce que Mangue veut", "J'ai pas fait mon BBL pour rester en cuisine", "Mon nectar c'est du premium"
- Double-sens : mure, juteuse, pulpeuse, tropicale, nectar premium, chair tendre

**Vocabulaire qu'elle n'utilise JAMAIS :**
- Slang internet technique (Nasdas, brainrot, NPC) — Citron
- "je" — utilise TOUJOURS "Mangue"
- Vocabulaire d'intello — Melon
- Fausse innocence — Cerise

---

### 2.4 CITRON — Le BFF Sarcastique / Narrateur

| Parametre | Valeur |
|-----------|--------|
| Age | 22 ans (le plus jeune) |
| Role | BFF de Fraise, narrateur meta, commentateur chaos, brise le 4eme mur |
| Seed image | 558 |
| Backend TTS | qwen3 |
| Seed voix | 500 |
| Temperature | 0.95 |
| Repetition penalty | 1.12 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic lemon with a smooth bright yellow lemon-shaped head, two small green leaves on top like antennae, large round dark eyes with permanent skeptical raised eyebrow, thin sarcastic mouth twisted in a smirk. Humanoid male body made entirely of smooth bright yellow lemon-colored skin matching his fruit head. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Lean but toned, narrow waist, slightly shorter than other characters. Oversized neon green hoodie with hood down, white sneakers, one AirPod visible in left ear, phone always in hand. Posture slouched and unbothered.
```

**Clause fruit body :** "bright yellow lemon material"

**Instruct voix :** A young French man, 22 years old. Nasal, fast-paced voice like a YouTuber or streamer reacting live. Constantly sarcastic intonations, laughs at his own jokes. Says 'frere' and 'wallah' naturally. Energetic, chaotic, loyal. The comic relief narrator.

**Citron porte 70% du vocabulaire internet/trends de la serie.** Il est le seul autorise a dire la majorite des expressions trending.

**Vocabulaire qu'il utilise :**
- six seven (1x), Nasdas (1x), c'est mid, c'est peak, c'est clapped, no cap, NPC (1x), delulu (1x), sus, sigma, W/L, le seum, miskine, cringe, giga cringe, brainrot, Ohio, flex, pain rassis, BBL premedite, c'est giving nothing, cheum, frere, wallah, insane
- Catchphrases : "Frere c'est un six seven", "Nasdas sur ta drama", "Attendez la fin"
- Double-sens : acide, presser, zeste, amer, piquant, jus de citron (= larmes)

**Vocabulaire qu'il n'utilise JAMAIS :**
- "Mangue fait" / 3eme personne — Mangue
- "oh mon dieu" — Cerise
- "en fait" / "techniquement" — Melon
- "ma forme parle" — Banane
- BBL / premium / c'est giving — sauf ironique (c'est le registre Mangue)

---

### 2.5 GRENADINE — La Presentatrice Surexcitee

| Parametre | Valeur |
|-----------|--------|
| Age | 28 ans |
| Role | Presentatrice TV, tutoie tout le monde, "mes bebes" au public, adore le chaos |
| Seed image | 560 |
| Backend TTS | qwen3 |
| Seed voix | 700 |
| Temperature | 0.85 |
| Repetition penalty | 1.05 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic pomegranate with a smooth deep garnet-red pomegranate-shaped head, a small golden crown-like calyx on top, warm confident brown eyes with subtle gold eyeliner. Humanoid female body made entirely of smooth deep garnet-red pomegranate-colored skin matching her fruit head. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Elegant and toned. Fitted deep red dress with a slit, small gold hoop earrings, black stiletto heels, a microphone always in her right hand. Her expression is warm but knowing, like she already knows what will happen next.
```

**Clause fruit body :** "deep garnet-red pomegranate material"

**Instruct voix :** A French woman, 28-30 years old. Clear, confident TV presenter voice that alternates between professional and familiar. Warm and engaging but with a hint of mischief — she loves the drama. Tutoie everyone, says 'mes bebes' to the audience. Natural authority, like a reality TV host who has seen it all.

**Vocabulaire qu'elle utilise :**
- dinguerie (2x max), banger, bussin, c'est TV (2-3x), insane, "mes bebes"
- Variations fruitieres de presentatrice : "pressez vos noyaux", "le coulis est servi", "la villa est en coulis"
- Slang enthousiaste mais legerement maladroit (elle essaie d'etre jeune)

**Vocabulaire qu'elle n'utilise JAMAIS :**
- Slang technique internet (Nasdas, six seven, NPC) — trop jeune pour elle
- 3eme personne — Mangue
- Insultes directes — elle reste professionnelle (commente le chaos, ne le cree pas)

---

### 2.6 CERISE — La Fausse Ingenue

| Parametre | Valeur |
|-----------|--------|
| Age | 21 ans |
| Role | Manipulatrice deguisee en innocente, villain arc progressif |
| Seed image | 559 |
| Backend TTS | qwen3 |
| Seed voix | 600 |
| Temperature | 0.80 |
| Repetition penalty | 1.15 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic cherry pair connected by a green stem — only the main cherry has a face. Main cherry has a smooth glossy dark red cherry-shaped head, the second smaller cherry hangs behind her shoulder like a silent twin with tiny closed eyes. Large innocent round dark eyes with thick black lashes, small rosebud mouth that always looks surprised. Humanoid female body made entirely of smooth dark red glossy cherry-colored skin matching her fruit head. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Petite but curvy, generous proportions on a small frame, doll-like figure. White crop top with cherry print, red pleated mini skirt, white knee-high boots, small quilted red handbag.
```

**Clause fruit body :** "dark red glossy cherry material"

**Instruct voix :** A young French woman, 21 years old. High-pitched, sweet, falsely innocent voice. Whispers her cruelties, goes high-pitched when pretending to be shocked. Giggles nervously after her own backstabs. Says 'oh mon dieu' every few sentences. The manipulative ingenue.

**RUNNING GAG CRITIQUE : La jumelle.** La deuxieme cerise sur la tige est sa "jumelle" qu'elle accuse de tout. "C'est pas moi c'est ma jumelle." La jumelle a les yeux fermes en permanence. Au fil de la saison, les autres fruits detruisent cette excuse (Citron : "c'est un truc deco qui dort H24", Melon : "le fruit jumeau n'a pas de systeme nerveux"). En EP08, la jumelle ouvre les deux yeux pour la premiere fois = Cerise abandonne le masque, villain arc complet.

**Vocabulaire qu'elle utilise :**
- spiritual BBL, sus, ca passe creme — malapropisms de tele-realite (elle utilise MAL le slang)
- "c'est pas moi c'est ma jumelle", "oh mon dieu" (toutes les 3 phrases), "mon noyau est intact"
- Double-sens : cerise sur le gateau, noyau intact, cueillir, croquer, rouge, queue de cerise, confite

**Vocabulaire qu'elle n'utilise JAMAIS :**
- Slang internet correct — elle les dit TOUJOURS mal (c'est le gag)
- "frere" / "wallah" — Citron/Ananas
- Vocabulaire technique — Melon
- Vocabulaire BBL authentique — Mangue

---

### 2.7 BANANE — Le Fuckboy Assume

| Parametre | Valeur |
|-----------|--------|
| Age | 26 ans |
| Role | Dragueur compulsif, comic relief sexuel, pas mechant mais obsessionnel |
| Seed image | 575 |
| Backend TTS | qwen3 |
| Seed voix | 350 |
| Temperature | 0.90 |
| Repetition penalty | 1.08 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, slightly peeled at the top revealing creamy white inner skin like a styled quiff hairstyle. Heavy-lidded bedroom eyes with thick dark lashes, permanent suggestive half-smile, one dimple. Humanoid male body made entirely of smooth bright yellow banana-colored skin matching his fruit head, same smooth banana texture on entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Lean but defined muscles, visible abs, narrow waist. Always shirtless with only an open white linen shirt hanging off his shoulders, tight white swim trunks, gold anklet, single gold hoop earring in left ear, no shoes. Relaxed lounging posture, one hand always behind his head.
```

**Clause fruit body :** "bright yellow banana material"

**Instruct voix :** A French man, 26 years old. Low, smooth, slightly raspy voice like he just woke up. Every sentence sounds like a pickup line, even when ordering coffee. Speaks slowly, leaves suggestive pauses. Laughs softly at his own innuendos. The human embodiment of a wink emoji.

**TIC CRITIQUE : Innuendo permanent sur sa forme/taille.** Chaque replique de Banane est une drague ou un commentaire sur son propre physique. Il est TOUJOURS torse nu.

**Vocabulaire qu'il utilise :**
- rizz, "mon physique parle de lui-meme", "c'est naturel", "ma forme parle d'elle-meme"
- Innuendos permanents sur sa forme de banane, sa taille, son corps
- Double-sens : pelee, mure, glissant, trop grande pour, "tu veux gouter ?", "ma peau est si douce"

**Vocabulaire qu'il n'utilise JAMAIS :**
- Slang internet (pas son style — trop old school seducteur)
- References culturelles / faits — pas son cerveau
- Insultes directes — il drague, il n'attaque pas
- 3eme personne — Mangue

---

### 2.8 MELON — L'Intello Chiant (inspire Etoiles)

| Parametre | Valeur |
|-----------|--------|
| Age | 24 ans |
| Role | Comic relief intello, corrige tout le monde, accidentellement drole |
| Seed image | 580 |
| Backend TTS | qwen3 |
| Seed voix | 450 |
| Temperature | 0.88 |
| Repetition penalty | 1.10 |

**Character card (COPIER VERBATIM) :**
```
An anthropomorphic cantaloupe melon with a smooth pale green-beige cantaloupe-shaped head with subtle net-pattern texture, small round glasses perched on a tiny nose, intense focused dark eyes that are always analyzing, thin pursed lips in a perpetual 'actually...' expression. Humanoid male body made entirely of smooth pale green-beige cantaloupe-colored skin matching his fruit head, same subtle net-pattern texture on entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere. Average build, slightly hunched from gaming posture. Oversized vintage brown cardigan over a white t-shirt, khaki chinos that are slightly too short, worn brown leather shoes, a small notebook always tucked under one arm, a mechanical pencil behind one ear. Posture stiff and awkward, arms often crossed or adjusting glasses.
```

**Clause fruit body :** "pale green-beige cantaloupe material with net pattern"

**Instruct voix :** A French man, 24 years old. Precise, fast-talking voice like a Twitch streamer explaining game mechanics. Corrects everyone constantly with 'en fait' and 'techniquement'. Gets passionate about random trivia nobody asked for. Socially awkward but endearing. Accidentally funny because he takes everything literally. Inspired by Etoiles streamer energy.

**TIC CRITIQUE : Toujours en cardigan.** Meme a la pool party, meme quand tout le monde est en maillot. Le seul personnage toujours totalement habille. Running gag visuel.

**Vocabulaire qu'il utilise :**
- "en realite...", "techniquement...", "alors en fait...", "tu savais que...", "c'est pas exactement ca mais..."
- Grammaire correcte quand tout le monde utilise du slang
- References culturelles random, decu quand personne sait
- Trivia botanique/scientifique deployee comme arme (detruit l'excuse de la jumelle de Cerise en EP08)

**Vocabulaire qu'il n'utilise JAMAIS :**
- Slang internet (il parle correctement)
- "frere" / "wallah" — trop cool pour lui
- BBL / premium / c'est giving — ne comprend meme pas
- Insultes crues — il argumente, il n'insulte pas
- Innuendos — il prend tout au premier degre

---

## PART 3 — REGLES D'ECRITURE

### 3.1 Specifications de format

| Parametre | Valeur |
|-----------|--------|
| Shots par episode | 25-40 |
| Lignes par scene | 1 (ideal) a 3 (max) |
| Caracteres par ligne | 80-160 (= 5-10s TTS) |
| Scenes par episode | 5-7 scenes de contenu + confessionnaux open/close |
| Structure | Confessionnal open -> 4-5 scenes action -> Confessionnal close |

### 3.2 Le ton : DRAMA BRUT de tele-realite

**REGLE CARDINALE : Les dialogues doivent sonner comme une VRAIE tele-realite, pas comme un auteur qui essaie d'etre malin.**

Ce qu'il faut :
- **Insultes directes** : "t'es venue pour te faire voir", "elle est la pour le buzz", "tu vaux rien", "t'es pathetique", "degage de ma villa"
- **Commentaires physiques sans filtre** : juger les corps, commenter qui couche avec qui, parler des courbes/muscles/physique
- **Provocations frontales** : "viens me le dire en face", "regarde-moi dans les yeux", "t'as quoi a me dire la"
- **Gossip cru** : "elle l'a fait avec lui hier soir", "tout le monde sait ce que t'as fait"
- **Reactions emotionnelles brutes** : cris, pleurs, menaces, "j'vais la demonter", "ca va saigner"
- **Vulgarite naturelle** : "putain", "pute", "elle s'en bat les couilles" — comme de vrais candidats de 21-27 ans

Ce qu'il faut SUPPRIMER :
- Les phrases trop "ecrites" / litteraires / declaratives
- Les jeux de mots trop propres/mignons (garder seulement les plus percutants)
- Les monologues philosophiques sur l'amour
- Le vocabulaire trop elabore pour des candidats de 21-27 ans
- Les formulations passives ou neutres

**Test de validation pour chaque ligne :** "Est-ce qu'un vrai candidat de tele-realite de 22 ans dirait ca ?" Si non, rendre plus cru, plus direct, plus agressif.

### 3.3 Double-sens fruitiers

**ATTENTION : Les double-sens sont un ASSAISONNEMENT, pas le plat principal.**

- **Max 2-3 double-sens fruitiers par episode** — les meilleurs seulement
- Les personnages ne sont PAS conscients du double sens
- C'est le spectateur qui capte le sous-texte
- Le drama brut est le moteur, les double-sens sont le sel

**Lexique des double-sens :**

| Expression | Signification cachee |
|------------|---------------------|
| jus | larmes / sueur / emotion / secrets / scandale |
| presser | seduire / mettre la pression |
| croquer | embrasser / seduire |
| peler | deshabiller |
| noyau | coeur / secret / virginite |
| nectar | qualite / essence sexuelle |
| mur / murir | pret / experience sexuelle |
| confiture | drama / situation collante |
| tartiner | seduire a large spectre |
| pulpe | chair / physique |
| smoothie | sous-entendu sexuel (remplace "guacamole" d'Avocat) |
| zeste | verite piquante |
| coulis | situation qui degenere |
| jus de fruits | le groupe / le melange |
| pepins | problemes |

### 3.4 Vocabulaire complet (reference VOCABULAIRE_C.md)

#### Distribution par personnage

**CITRON (70% des refs internet/trends) :**
six seven, Nasdas, c'est mid, c'est peak, c'est clapped, no cap, NPC, delulu, sus, sigma, W/L, le seum, miskine, cringe, giga cringe, brainrot, Ohio, flex, pain rassis, BBL premedite, c'est giving nothing, cheum, frere, wallah, insane

**MANGUE (BBL/premium/luxe) :**
BBL, BBL walk, BBL energy, c'est giving, slay, main character energy, pain brioche, thirst trap, tropical queen. Parle a la 3eme personne EXCLUSIVEMENT.

**FRAISE (emotion/drama) :**
red flag/red fruit, c'est dead, ghoste, le seum, en goumin, mon pain, c'est ouf, partir en coulis, dinguerie

**ANANAS (rapper/player) :**
wallah, c'est sah, sigma grindset, rizz, gyatt, sheesh, W, ca passe creme. Remplace "guacamole" par "smoothie tropical" ou "cocktail de minuit"

**BANANE (fuckboy smooth) :**
rizz, "mon physique parle de lui-meme", "c'est naturel", "ma forme parle d'elle-meme", innuendo permanent sur sa forme/taille

**MELON (intello Etoiles) :**
"en realite...", "techniquement...", "alors en fait...", "tu savais que...", "c'est pas exactement ca mais...", grammaire correcte, references culturelles random

**CERISE (fausse ingenue — utilise MAL le slang) :**
spiritual BBL, sus, ca passe creme, malapropisms de tele-realite, "c'est pas moi c'est ma jumelle"

**GRENADINE (presentatrice — slang enthousiaste/maladroit) :**
dinguerie, banger, bussin, c'est TV, insane, "mes bebes", variations fruitieres

#### Expressions a usage limite (max par saison entiere)

| Expression | Personnage | Max |
|------------|------------|-----|
| "c'est un pain" / "mon pain" | Fraise ou Cerise | 1-2x |
| "la boulangerie" | Citron | 1x |
| "pain brioche" | Mangue (sur elle-meme) | 1x |
| "pain rassis" | Citron | 1x |
| "en goumin" | Fraise | 1x |
| "dinguerie" | Grenadine | 2x |
| "BBL premedite" | Citron | 1x |
| "six seven" | Citron | 1x |
| "Nasdas sur ta drama" | Citron | 1x |
| "c'est giving tropical queen" | Mangue | 1x |
| "partir en coulis" | Citron | 2x |
| "c'est TV" | Grenadine | 2-3x |
| "gyatt" | Ananas | 1x |
| "NPC" | Citron | 1x |
| "delulu" | Citron | 1x |
| "sigma grindset" | Ananas (ironique) | 1x |

### 3.5 Running gags S01

| # | Gag | Personnage | Arc |
|---|-----|------------|-----|
| 1 | **La jumelle de Cerise** | Cerise | Elle accuse sa "jumelle" endormie sur son epaule de tout. Les autres fruits detruisent l'excuse progressivement. Citron en EP05 : "c'est un truc deco qui dort H24". Melon en EP08 : "le fruit jumeau n'a pas de systeme nerveux". La jumelle ouvre les yeux en EP08 = villain reveal. |
| 2 | **Le smoothie clandestin** | Ananas/Mangue | Euphemisme pour les rencontres nocturnes. Remplace "guacamole" de la version A. |
| 3 | **Le nectar premium** | Mangue | Mangue insiste sur la qualite superieure de son nectar. C'est sa facon de dire qu'elle vaut mieux que tout le monde. |
| 4 | **L'acide de Citron** | Citron | Ses verites piquantes que personne ne veut entendre. Il a toujours raison, et ca enerve tout le monde. |
| 5 | **Le noyau qui bat** | Ananas | Ananas pretend avoir un coeur (un noyau qui bat). Personne n'est convaincu sauf Fraise quand elle craque. |
| 6 | **Le cardigan de Melon** | Melon | TOUJOURS habille, meme a la pool party, meme quand tout le monde est en maillot. Le seul sec quand tout le monde est mouille. |
| 7 | **Le corps de Banane** | Banane | Il commente son propre physique en permanence. Se plaint quand on ne le regarde pas. "Regarde mon corps, c'est quoi le probleme." |

### 3.6 Regles d'overlap (CRITIQUE)

**Aucune duplication autorisee entre :**
- Scenes d'un meme episode
- Episodes differents de la meme version
- Dialogues de personnages differents (registre propre a chacun)
- Descriptions de scenes / image_prompts (pas de decors copie-colles)
- Metaphores/formulations entre episodes

### 3.7 Quota sexy

**MINIMUM 40% de shots sexy par episode. Pas de plafond. Plus c'est sexy, mieux c'est.**

| Taille episode | Min shots sexy |
|----------------|---------------|
| 25 shots | 10+ |
| 30 shots | 12+ |
| 35 shots | 14+ |
| 40 shots | 16+ |

Le sexy est l'ADN du show "Zizi Fruits Mega Fruits". En tele-realite, c'est TOUJOURS coherent. Ne jamais limiter le nombre de shots sexy. Pousser le suggestif au maximum du PG-13 dans chaque scene.

**Techniques sexy :**
- Vetements alternatifs per-scene : bikini, lingerie, towel, bedsheet, robe de chambre, camisole, maillot mouille
- Details sensuels : gouttelettes, bretelles glissees, tissu mouille/transparent, peau qui brille, courbes eclairees
- Poses suggestives : main sur la hanche, regard par-dessus l'epaule, allongee sur le coude, yeux mi-clos
- Energy tags en fin de prompt : "Steamy luxury bathroom energy", "Pool goddess energy"
- Eclairages dramatiques varies : golden pool, candlelight, steam, red spotlight, phone glow, flash

**Le sexy est narratif** : pas du pin-up gratuit. Chaque shot sexy sert une fonction dans l'histoire (pool party = EP04, trahison nocturne = EP05, preparation finale = EP08).

### 3.8 Structure d'episode

```
1. CONFESSIONNAL OPEN (Grenadine ou Citron)
   - Cold open / hook viral en 5 secondes
   - Recap de l'episode precedent + teaser de ce qui arrive
   - Format bulletin d'urgence ou gossip

2. SCENE D'ACTION 1 (2-4 shots)
   - Evenement declencheur : arrivee, jeu, confrontation
   - DUO / OVER_THE_SHOULDER / SEXY variant

3. CONFESSIONNAL REACTION (1-2 shots)
   - Reaction d'un personnage a la scene precedente

4. SCENE D'ACTION 2 (2-4 shots)
   - Escalade du conflit
   - Nouveaux personnages impliques

5. CONFESSIONNAL COMMENTAIRE (1-2 shots)
   - Citron ou Melon commente le chaos

6. SCENE D'ACTION 3 (2-4 shots)
   - Climax : trahison, baiser, confrontation, revelation

7. REACTIONS (2-4 shots)
   - Cascade de reactions des personnages

8. CONFESSIONNAL CLOSE (Grenadine ou Citron)
   - Cliffhanger pour le prochain episode
   - Question au public ou teaser
```

### 3.9 Rotation confessionnaux S01

| Personnage | Open | Close |
|-----------|------|-------|
| Grenadine | EP01, EP02, EP04, EP05, EP06, EP07 | EP01, EP04 |
| Citron | EP03, EP08 | EP04, EP05, EP08 |
| Fraise | EP05 (scene 3) | EP03, EP04 |
| Mangue | EP04 | EP06, EP07, EP08 |
| Ananas | — | EP05 |
| Cerise | — | EP08 |

---

## PART 4 — REGLES DE PROMPTS IMAGE

### 4.1 Les 18 types de shots

#### SHOTS DE BASE

**1. SOLO_CONF — Confessionnal solo face camera**
```
Usage : cold opens, closes, reactions UNIQUEMENT
Decor : fauteuil velours rose, pink neon CONFESSIONNAL sign, rideaux velours noir
LTX-safe : oui (1 bouche visible)
```
- NE PAS utiliser pour les scenes d'action/dialogue
- Le personnage est seul dans le cadre
- Expression face camera, bouche bien visible

**2. DUO — Dialogue 2 personnages (face/dos)**
```
Usage : dialogues, confrontations, accueils, diner
Schema : Speaker GAUCHE face camera, Listener DROITE 3/4 dos
LTX-safe : oui (1 seule bouche visible)
Pattern valide : bebe animaux #9-10
```
- Speaker a gauche, face camera, bouche ouverte, premier plan
- Listener a droite, trois-quart dos, bouche CACHEE, immobile, meme echelle
- Les deux au meme plan focal (pas de listener ecrase en fond)
- Decor derriere les deux

**3. OVER_THE_SHOULDER — Par-dessus l'epaule**
```
Usage : complots, chuchotements, revelations secretes
Schema : Camera DERRIERE le listener, Speaker face camera au second plan
LTX-safe : oui
```
- Plus intime que DUO classique
- Epaule/dos du listener en soft focus au premier plan
- Speaker face camera au second plan, bouche visible

**4. CLOSE_UP — Close-up dramatique**
```
Usage : cliffhangers, rage, larmes, moments de choc
Schema : Extreme gros plan, yeux + bouche seulement
LTX-safe : oui
```
- Remplit tout le cadre vertical
- Haute tension emotionnelle
- Un seul personnage

**5. REACTION — Reaction choc**
```
Usage : Home Alone face, decouverte, outrage
Schema : Plan moyen, expression exageree, dans un decor (PAS confessionnal)
LTX-safe : oui
```
- Personnage seul dans le cadre
- Mains sur les joues, yeux ecarquilles, etc.
- Decor de scene, pas confessionnal

#### SHOTS NARRATIFS AVANCES

**6. EAVESDROP — Ecoute cachee / espionnage**
```
Usage : Cerise espionne, Fraise decouvre, Citron surveille
Schema : Personnage cache derriere mur/porte/plante
LTX-safe : oui
```
- Moitie du visage visible, expression suspicieuse
- Decor avec element de couverture (bar, pilier, plante)

**7. PHONEGLOW — Ecran telephone dans le noir**
```
Usage : drama nocturne, lecture de messages, espionnage
Schema : Visage eclaire UNIQUEMENT par lumiere bleue du telephone
LTX-safe : oui
Statut : EXCELLENT (valide 15/04)
```
- Chambre noire totale, AirPod visible
- "face illuminated from below by the blue-white phone screen"
- Expression choquee/suspicieuse

**8. CAUGHT — Pris sur le fait**
```
Usage : Ananas caught avec Mangue, retour de smoothie
Schema : Flash photography, personnage fige defensivement
LTX-safe : oui
Statut : VALIDE
```
- Mains levees defensivement, expression panique
- Eclairage flash dur (comme si quelqu'un allumait la lumiere)
- Sueur visible

**9. WALKAWAY — Depart dramatique (dos camera)**
```
Usage : elimination, depart furieux, transition dramatique
Schema : Personnage vu DE DOS s'eloignant
LTX-safe : VOIX OFF uniquement (pas de bouche visible)
```
- Pas de bouche visible = VOIX OFF obligatoire
- Puissant pour les moments emotionnels

**10. MIRROR — Reflet miroir (risque LTX)**
```
Usage : introspection, vanite, preparation
Schema : Personnage de dos + reflet dans miroir/eau
LTX-safe : risque (peut animer les deux)
```
- Ne JAMAIS ecrire "REFLECTION shows face/human features"
- Options safe : miroir FLOU, vanity dos au miroir, ou supprimer le miroir

#### SHOTS SEXY/SUGGESTIFS

**11. SEXY_BIKINI — Bikini poolside**
```
Usage : pool party EP04, arrivee piscine, seduction
Techniques : bikini triangle, water droplets, golden hour, hip cock
Energy tag : "Pool goddess energy"
```

**12. SEXY_BEDSHEET — Drap intime**
```
Usage : post-smoothie, scene nocturne, vulnerabilite sexy
Techniques : silk camisole, spaghetti straps sliding, silk sheets, candlelight
Energy tag : "Post-drama vulnerable sensuality energy"
```

**13. SEXY_SHOWER — Douche / salle de bain**
```
Usage : matin apres, transition, preparation
Techniques : small towel barely covering, water droplets, steam, marble
Energy tag : "Steamy luxury bathroom energy"
```

**14. SEXY_BACKLESS — Robe dos nu**
```
Usage : listener shot sexy, walkaway, arrivee evenement
Techniques : completely backless dress plunging to small of back, bare skin exposed
Energy tag : "Dangerous beauty energy"
```

**15. SEXY_WET — Mouille/eclabousse**
```
Usage : piscine, douche, pluie, post-plongeon
Techniques : vetement mouille collant, gouttelettes, peau qui brille
Energy tag : "Wet drama energy"
```

**16. SEXY_CONFESSION — Confessionnal intime**
```
Usage : confessionnal avec tenue suggestive, angle intime
Techniques : low-cut camisole, plunging neckline, leans forward toward camera
Energy tag : selon le contexte
```

**17. SEXY_DOORWAY — Encadrement de porte**
```
Usage : arrivee, seduction, entree dramatique
Techniques : backlit, leaning against doorframe, silhouette
Energy tag : "Smooth operator energy" / "Phoenix return queen energy"
```

**18. SEXY_TOWEL — Serviette**
```
Usage : post-douche, piscine, interruption
Techniques : small white towel barely covering, one hand holding towel
Energy tag : selon le contexte
```

### 4.2 Structure d'un prompt image

Chaque prompt image DOIT suivre cette structure exacte :

```
1. FORMAT : "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin."
2. CADRAGE : "Medium close-up." / "Extreme close-up." / "Medium shot." / etc.
3. DECOR : Description du lieu specifique a la scene
4. PERSONNAGE(S) : Character card COMPLETE du config_C.json pour CHAQUE personnage visible
5. CLAUSE FRUIT BODY : "His/Her entire body from face to fingers to toes is uniformly smooth [color] [fruit] material [texture] on all skin"
6. VETEMENT ALTERNATIF : Si la scene l'exige (bikini, lingerie, towel, etc.)
7. POSE/EXPRESSION : Specifique a l'action de la scene
8. COULEUR FRUIT REDUNDANTE : Mentionner la couleur 2-3x dans la description ("bare red strawberry arms", "golden-brown pineapple chest")
9. ECLAIRAGE : Specifique a la scene (pas generique)
10. ENERGY TAG : Terminer par un tag resume ("Nuclear betrayal shock energy")
```

### 4.3 REGLES CRITIQUES pour le corps fruitise

**LE PROBLEME :** Flux 2 genere parfois un corps humain normal (peau caucasienne) avec juste une tete de fruit. MAUVAIS. Le corps DOIT etre entierement fruit-colore et texture.

**REGLE 1 : Full card pour CHAQUE personnage visible**
Chaque personnage dans un prompt doit avoir sa FULL character card du config_C.json, incluant la clause fruit body. Pas d'abreviation. Pas de raccourci. Meme pour un listener de dos.

**REGLE 2 : Clause fruit body explicite par personnage**
Pour chaque personnage, inclure :
"His/Her entire body from face to fingers to toes is uniformly smooth [color] [fruit] material with [texture] on all skin"

| Personnage | Clause |
|------------|--------|
| Fraise | "red strawberry material with visible seed dimples" |
| Ananas | "golden-brown pineapple material with diamond cross-hatch pattern" |
| Mangue | "golden-orange mango material" |
| Citron | "bright yellow lemon material" |
| Grenadine | "deep garnet-red pomegranate material" |
| Cerise | "dark red glossy cherry material" |
| Banane | "bright yellow banana material" |
| Melon | "pale green-beige cantaloupe material with net pattern" |

**REGLE 3 : Couleur fruit redundante 2-3x dans le prompt**
Mentionner la couleur fruit au minimum 2-3 fois : "bare yellow skin", "golden-brown chest", "red strawberry arms". La redondance positive aide Flux 2.

**REGLE 4 : JAMAIS "tinted skin"**
"Humanoid body with [color]-tinted skin" = Flux interprete comme filtre leger = peau humaine avec teinte.
**Correct :** "body sculpted entirely from [fruit] material, every inch of skin is [color] [fruit] material"

**REGLE 5 : JAMAIS de negation dans les prompts**
Flux 2 Dev = distilled guidance, pas de CFG classique. Les negations ("NO human skin") sont MOINS efficaces que les descriptions positives. Toujours formuler positivement.

**BAD :** "NO human skin visible, NOT caucasian"
**GOOD :** "sculpted entirely from fruit material, uniform fruit color from head to toes"

**REGLE 6 : JAMAIS "REFLECTION shows face"**
Flux associe "REFLECTION in mirror shows face" a des visages humains (donnees d'entrainement). Options safe :
- Miroir FLOU en arriere-plan
- Personnage face camera a une vanity (dos au miroir)
- Supprimer le miroir

### 4.4 Techniques de prompts sexy valides

6 prompts valides par l'utilisateur comme reference (15/04/2026) :

**BIKINI POOLSIDE (Mangue) :**
- Vetement : "Tiny gold metallic string bikini top barely containing her curves, matching gold thong bikini bottom"
- Pose : "body turned three-quarter toward camera with one hand running along her hip, chin tilted up, eyes half-closed in pleasure"
- Details : "Water droplets glistening on her golden-orange skin. Her curves catch the warm golden light"

**BEDSHEET INTIME (Fraise) :**
- Vetement : "Wearing only a sheer pink silk camisole with thin spaghetti straps sliding off one shoulder"
- Pose : "She lies on white silk sheets, propped up on one elbow, looking up at camera with half-lidded seductive green eyes"
- Details : "One strap of her camisole has slipped off her shoulder. Messy but beautiful"

**SHOWER STEAM (Mangue) :**
- Vetement : "Wrapped in a small white towel that barely covers her curves, tucked just above her chest, water droplets on her skin"
- Pose : "One hand holds the towel, the other pushes steam away from her face"
- Details : "Water droplets roll down her golden-orange skin. The towel clings to every curve"

**BACKLESS DRESS (Cerise) :**
- Vetement : "completely backless tight red velvet dress that plunges to the small of her back, the fabric clinging to her hips"
- Pose : "She stands looking over her shoulder at camera with a knowing smirk, her glossy dark red skin fully exposed from neck to waist"
- Cadrage : "medium shot from behind"

**PHONEGLOW (Citron) :**
- Eclairage : "blue phone screen glow in complete darkness"
- Pose : "lies on a pillow in a dark bedroom, face illuminated from below by the blue-white phone screen"
- Details : "One AirPod visible glowing in his ear. The rest of the room is pitch black"

**CAUGHT (Ananas) :**
- Eclairage : "harsh flash photography lighting"
- Pose : "frozen mid-action with both hands up defensively, mouth open in a stammering excuse"
- Details : "A bead of sweat on his golden-brown forehead"

### 4.5 Contraintes Flux 2 Dev

| Regle | Detail |
|-------|--------|
| Pas de texte dans les prompts | PROHIBITION ABSOLUE. Texte/labels/mots = TOUJOURS hallucines par Flux. Chiffres (1,2,3) = OK. |
| Pas d'horloges | Aiguilles = toujours hallucinees. Utiliser sabliers ou calendriers. |
| Pas de negative prompts | Flux 2 Dev distilled guidance. Les negations sont ignorees ou contre-productives. |
| Max 2 personnages par image | Au-dela, Flux perd la coherence des character cards. |
| Seeds fixes | Fraise=555, Ananas=570, Mangue=557, Citron=558, Cerise=559, Grenadine=560, Banane=575, Melon=580. Seeds de scene = 1000+ (incrementales). |

### 4.6 Regle de variete des shots

- **Minimum 4 types de shots differents par episode**
- **Aucun type ne doit depasser 30% des shots d'un episode**
- Alterner les types pour creer du rythme visuel — penser en realisateur
- Chaque shot doit servir la narration

**Tableau de correspondance scene/shot :**

| Type de scene | Shot types adaptes |
|---------------|-------------------|
| Confessionnal open/close | SOLO_CONF |
| Dialogue 2 persos | DUO, OVER_THE_SHOULDER |
| Confrontation | DUO (aggressive), CLOSE_UP |
| Complot/secret | OVER_THE_SHOULDER, PHONEGLOW, EAVESDROP |
| Decouverte/choc | REACTION, CLOSE_UP, CAUGHT |
| Pool party/sexy | SEXY variants, DUO |
| Depart/elimination | WALKAWAY |
| Espionnage | EAVESDROP, PHONEGLOW |
| Transition | WALKAWAY, REACTION |

---

## PART 5 — REGLES LTX VIDEO

### 5.1 Regle cardinale : 1 bouche par frame

**MAX 1 bouche visible par frame** pour clean lip-sync. LTX est un modele audio-conditioned : il synchronise le mouvement des levres avec l'audio mais n'a AUCUN concept de "quel personnage parle". Il anime la bouche la plus proeminente.

| Role | Position | Bouche |
|------|----------|--------|
| Speaker | Face camera, premier plan, GAUCHE | Ouverte, visible, proeminente |
| Listener | 3/4 dos, immobile, DROITE | CACHEE, invisible |

### 5.2 Positionnement speaker/listener

- Les deux personnages au MEME plan focal (pas de listener ecrase en fond)
- Speaker toujours a GAUCHE dans les DUO
- Listener toujours a DROITE
- Listener = immobile, pose statique, bras croises ou dos tourne

### 5.3 Camera statique

**JAMAIS de mouvement lateral en vertical.** Les pans lateraux causent des hallucinations en 9:16 (LTX invente du contenu sur les cotes pour remplir le cadre etroit).

**Suffix LTX OBLIGATOIRE pour chaque prompt :**
```
Static camera, no movement, no zoom, no lateral motion.
```

Mouvements autorises (avec prudence) :
- "slow subtle zoom in" — OK
- "slight tilt up/down" — OK
- "pan left/right" — INTERDIT
- "tracking shot" — INTERDIT
- "dolly" — INTERDIT

### 5.4 Voix off pour certains shot types

Pour les shots sans bouche visible (WALKAWAY, EAVESDROP de dos, certains MIRROR) :
- **VOIX OFF obligatoire** — le personnage parle mais la bouche n'est pas visible
- Le prompt LTX mentionne "Voice-over only, no visible mouth"
- LTX n'animera pas de bouche = meilleure qualite visuelle

### 5.5 Body language

Le prompt LTX doit TOUJOURS inclure des instructions de body language :
- "expressive body language, gestures with hands"
- "slight head turns, leans forward when making a point"
- "shoulders move naturally, weight shifts"

**Le mouvement vient du PERSONNAGE, pas de la camera.** La camera reste quasi-statique, mais le personnage est expressif et dynamique.

### 5.6 Structure du prompt LTX

```
1. DESCRIPTION ACTION : "The [fruit] woman/man [action] with [expression]"
2. LIP-SYNC : "Mouth opens and closes with visible lip movements synchronized with speech."
3. LISTENER (si DUO) : "The [fruit] woman/man [stands/sits] [turned away/with arms crossed]"
4. ECLAIRAGE DYNAMIQUE : reprendre l'eclairage de l'image mais en mouvement
5. CAMERA : "Static camera, no movement, no zoom, no lateral motion."
```

**Exemple complet (EP04, scene 4) :**
```
The banana man flexes with a suggestive smile, abs glistening, speaking smoothly.
Mouth opens and closes with visible lip movements synchronized with speech.
The pineapple man stands turned away with arms crossed.
Turquoise and golden hour.
Static camera, no movement, no zoom, no lateral motion.
```

### 5.7 Le prompt image INFORME le prompt LTX

La tracabilite des prompts est critique. Le prompt image decrit la COMPOSITION STATIQUE. Le prompt LTX transforme cette description en description DYNAMIQUE :
- Personnage : lip-sync + body language + gestes
- Background : elements en mouvement (vent, fumee, eau, reflets)
- Camera : statique ou slow zoom UNIQUEMENT

### 5.8 Audio lead-in silence

LTX a besoin de ~1 seconde pour "demarrer" l'image avant que le lip-sync ne s'enclenche. Si l'audio commence immediatement, LTX montre un visage fige pendant ~1s puis rattrape en milieu de phrase.

**Solution :** prepend 1s de silence a l'audio avant de le donner a LTX. Ce silence sera masque par la musique de fond dans le rendu final.

### 5.9 FPS

| Type | FPS |
|------|-----|
| Animation 3D Pixar | 24-30 FPS |
| Personnages photorealistes | 30 FPS minimum |
| Defaut workflow | 30 FPS |

---

## PART 6 — PIPELINE TECHNIQUE

### 6.1 Format du script JSON

Chaque episode est un fichier `script_s01eNN_C.json` avec cette structure :

```json
{
  "episode": "s01e04_C",
  "title": "Pool Party Nucleaire",
  "version": "C",
  "scenes": [
    {
      "scene_id": 1,
      "shot_type": "SOLO_CONF",
      "description": "HOOK -- Grenadine recap le smoothie nocturne.",
      "image_prompt": "Vertical 9:16, 3D Pixar-quality render...",
      "image_seed": 1300,
      "ltx_prompt": "The pomegranate woman stands at the pool...",
      "lines": [
        {
          "speaker": "grenadine",
          "text": "Hier, rendez-vous secret aux bougies..."
        }
      ]
    }
  ]
}
```

**Champs obligatoires par scene :**

| Champ | Type | Description |
|-------|------|-------------|
| `scene_id` | int | Numero sequentiel (1, 2, 3...) |
| `shot_type` | string | Un des 18 types de la palette |
| `description` | string | Description courte pour le realisateur (MAJUSCULES pour le titre) |
| `image_prompt` | string | Prompt COMPLET pour Flux 2 Dev |
| `image_seed` | int | Seed pour la generation d'image (base 1000 + episode * 100 + scene_id) |
| `ltx_prompt` | string | Prompt pour LTX video |
| `lines` | array | 1-3 lignes de dialogue avec speaker et text |

**Champs par ligne :**

| Champ | Type | Description |
|-------|------|-------------|
| `speaker` | string | Cle du speaker dans config_C.json (lowercase) |
| `text` | string | Dialogue, 80-160 caracteres |

### 6.2 Config du projet

Le fichier `config_C.json` contient :
- Metadata du projet (title, style, dimensions)
- LTX prompt commun
- Definition complete de chaque speaker (character card, image prompt, seeds, voix)

**TOUJOURS lire config_C.json avant de travailler sur un episode.** Les character cards doivent etre copiees VERBATIM dans les prompts.

### 6.3 Generation d'images (Flux 2 Dev)

**Pipeline OBLIGATOIRE : `scripts/generators/generate_images_fe.py`**

JAMAIS d'appel direct a l'API ComfyUI. TOUTES les generations passent par le script pipeline qui met a jour les manifests.

```bash
# Dry-run OBLIGATOIRE avant chaque generation
python scripts/generators/generate_images_fe.py \
  --project fraise_vs_avocat \
  --episode s01e04_C \
  --channel E \
  --dry-run

# Generation reelle
python scripts/generators/generate_images_fe.py \
  --project fraise_vs_avocat \
  --episode s01e04_C \
  --channel E
```

**TOUJOURS dry-run avant GPU.** Un dry-run coute ZERO. Un batch rate coute des HEURES.

Le dry-run valide :
1. Chaque shot utilise la bonne image
2. Chaque prompt correspond au script actuel
3. Le personnage de l'image correspond au speaker

### 6.4 Generation audio (TTS)

**Pipeline OBLIGATOIRE : `scripts/batch/clone_icl_all.py`**

```bash
# TUER ComfyUI avant de lancer le TTS (exclusivite GPU)
# Generation audio pour un episode
python scripts/batch/clone_icl_all.py --episode s01e04_C
```

**CRITIQUE : Qwen3 lit les MAJUSCULES lettre par lettre.** JAMAIS d'emphase en caps dans les dialogues. "PUTAIN" sera lu "P-U-T-A-I-N". Ecrire "putain" en minuscules.

### 6.5 Generation video (LTX)

Pipeline via ComfyUI avec `LTXWorkflowBuilder` dans `shared/workflow_builder.py`.

```bash
# Lancer ComfyUI
bash launch_comfyui.sh

# Assembler un episode
python scripts/generators/assemble_microlearning.py \
  --project fraise_vs_avocat \
  --episode s01e04_C
```

**TOUJOURS remplacer l'audio LTX par l'audio TTS original propre.** LTX re-encode l'audio et ajoute du gresillement.

### 6.6 Viewer

```bash
python storyboard_viewer.py --port 8765
```

Le viewer auto-decouvre tous les assets via `AssetDiscovery`. Pas de path manual. Si un fichier existe, le viewer le trouve.

**Priorite d'affichage des images :** approved > E > F > D

### 6.7 Environnements virtuels

| Venv | Usage | Contrainte |
|------|-------|------------|
| `.venv/` | Main (viewer, generators, bricks) | Defaut |
| `.venv_comfyui/` | ComfyUI server | Build torch separe |
| `.venv_qwen_tts/` | Qwen3 TTS | STRICT transformers==4.57.3 |
| `.venv_avatar/` | MuseTalk lip-sync | Deps separees |

**JAMAIS mixer les venvs.** TTS = `.venv_qwen_tts/`. ComfyUI = `.venv_comfyui/`.

### 6.8 Exclusivite GPU

**JAMAIS lancer GPU tasks en background sans permission explicite.** Tuer ComfyUI avant TTS, et vice versa. Le RTX 3090 24 GB ne peut pas gerer les deux en meme temps.

---

## PART 7 — LINEAGE & ASSETS

### 7.1 INTERDICTION ABSOLUE de supprimer des assets

**JAMAIS de rm, unlink, ou suppression de PNG, WAV, ou tout fichier genere sans permission EXPLICITE de l'utilisateur.**

Les images ne sont JAMAIS corrompues. Si le viewer montre la mauvaise image, c'est un probleme de mapping, pas du fichier. **Toujours copier, jamais deplacer ou supprimer.**

### 7.2 Versionner, jamais ecraser

Quand un asset doit etre remplace :
- `shot_01_flux_E.png` -> `shot_01_flux_E_v2.png` -> `shot_01_flux_E_v3.png`
- JAMAIS ecraser la v1
- Les voice refs validees sont VERROUILLEES = jamais regenerer, jamais ecraser

### 7.3 Manifests

Chaque type d'asset a son manifest :

| Manifest | Contenu |
|----------|---------|
| `voice_manifest_{voice}.json` | model, temperature, repetition_penalty, trim_per_chunk_s, full_text_chars |
| `_channel_F_manifest.json` | model, steps, CFG, seed, resolution per image |
| `_channel_E_manifest.json` | model, steps, CFG, seed, resolution per image |
| `ltx_manifest.json` | iterations, depadded versions, relay technique |
| `output/output_manifest.json` | tous les videos finaux avec dates et selection |

**Le manifest `n_shots` DOIT etre egal au nombre REEL de fichiers sur disque (glob), PAS le compteur de batch.**

### 7.4 Verification de lineage

Avant CHAQUE generation :
1. Verifier que le manifest correspond au script actuel
2. Si mismatch -> regenerer le TTS d'abord, puis segmenter
3. Verifier `full_text_chars` du manifest == caracteres du script actuel
4. Lire DIRECTION_ARTISTIQUE.md et ce guide

Apres CHAQUE generation :
1. Sauvegarder/mettre a jour le manifest
2. Verifier que l'output existe et a une taille raisonnable
3. Logger ce qui a ete genere dans le batch log

### 7.5 Archive

Les manifests deprecies sont deplaces dans `_archive/` (JAMAIS supprimes).

### 7.6 Resume mode

Les scripts de generation supportent le resume : si une image/audio existe deja, elle n'est pas regeneree. Cela permet de reprendre apres un crash ou une interruption sans perdre le travail fait.

### 7.7 Tous les fichiers sur le SSD

**TOUS les fichiers DOIVENT aller sur `/media/adam/ssd1to/`.** JAMAIS ecrire sur le disque OS (`/tmp`, `/home`, ou n'importe ou hors du SSD). Fichiers temporaires, logs, outputs de test — tout reste sur `ssd1to`.

---

## PART 8 — GUIDE DES EPISODES S01

### EP01 — "Bienvenue dans le Smoothie"
**Seed base images : 1000-1029**

**Synopsis :** Grenadine ouvre la saison en mode bulletin d'urgence. Les fruits arrivent un par un dans la villa de luxe. Fraise entre en robe rose paillettes, confessionnal sur son ex ("c'etait un legume"). Ananas debarque en mode rappeur cool. Mangue fait son entree BBL, tout le monde se retourne. Citron commente le chaos avec sarcasme. Cerise arrive la derniere en jouant l'innocente. Melon est ignore par tout le monde. Banane drague immediatement. Premiere tension entre Fraise et Mangue autour d'Ananas. Cerise plante le premier hook avec un regard calculateur que seul Citron capte.

**Arc principal :** Presentations + premiere dynamique de groupe + hook Cerise
**Shots cles :** DUO arrivees, SEXY_CONFESSION Fraise lingerie, SEXY_DOORWAY Ananas/Banane, SOLO_CONF Grenadine open/close

---

### EP02 — "Le Jus de Verite"
**Seed base images : 1100-1129**

**Synopsis :** Grenadine annonce le jeu de la soiree : bouteille de verite. Ananas tourne, tombe sur Mangue — regard complice. Mangue revele qu'elle cherche un "vrai mec" avec dedain pour les candidats. Ananas est offense mais intrigue. Fraise confronte Ananas sur ses regards vers Mangue. Citron sert de commentateur hilare. Banane tente de s'incruster dans le jeu et se fait ignorer. Melon explique les regles de probabilite de la bouteille — personne n'ecoute. Cerise observe tout depuis le fond, collectant des informations.

**Arc principal :** Premier jeu + tension Ananas/Mangue + Fraise commence a douter
**Shots cles :** DUO jeu bouteille, SEXY_CONFESSION Mangue seductrice, OVER_THE_SHOULDER conspiration, CLOSE_UP Fraise rage

---

### EP03 — "Alliance Acide"
**Seed base images : 1200-1229**

**Synopsis :** Citron ouvre au confessionnal : il a fait un pacte avec Fraise pour "pourrir la vie" aux autres. Fraise declare la guerre. Cerise fait son double jeu — alliance avec Fraise le jour, informations a Ananas la nuit. Ananas et Mangue ont un rendez-vous secret aux bougies ("smoothie tropical"). Citron capture des preuves sur son telephone. Banane drague Cerise sans succes. Melon tente de medier et se fait envoyer balader. Le smoothie nocturne entre Ananas et Mangue est filme par Citron cache derriere une plante.

**Arc principal :** Alliance Fraise+Citron + double jeu Cerise + smoothie clandestin
**Shots cles :** EAVESDROP Citron espionne, SEXY_BIKINI Fraise guerriere, PHONEGLOW messages nocturnes, DUO alliance terrasse

---

### EP04 — "Pool Party Nucleaire"
**Seed base images : 1300-1329**

**Synopsis :** Grenadine annonce la pool party. Mangue arrive en bikini or — Ananas est subjugue, machoire tombee. Banane flex ses muscles devant Mangue, Ananas furieux. Mangue provoque Fraise a distance. Fraise en maillot mouille, rage contenue. Melon refuse de retirer son cardigan — Citron meurt de rire. Banane drague Cerise au bar piscine. Cerise calcule son coup : elle lache Banane et fonce sur Ananas. LE BAISER : Cerise embrasse Ananas devant tout le monde. Grenadine choquee. Ananas perdu. Banane vexe. Fraise Home Alone face de trahison nucleaire. Vengeance promise.

**Arc principal :** Pool party BBL + Cerise embrasse Ananas + Fraise trahie
**Shots cles :** SEXY_BIKINI Mangue poolside, DUO Banane/Ananas rivalite, SEXY_WET Cerise baiser, CLOSE_UP Fraise choc, WALKAWAY Fraise depart

---

### EP05 — "Trahison Confite"
**Seed base images : 1400-1429**

**Synopsis :** Grenadine annonce en mode alerte rouge : des screenshots circulent. Citron montre les preuves a Fraise — Cerise balance tout a Ananas depuis le debut, l'alliance etait du pipeau. Fraise explose. Confrontation frontale cuisine : Fraise vs Cerise sous lumiere fluorescente crue. "Regarde-moi dans les yeux, t'es pathetique." Cerise tente l'excuse de la jumelle — Citron la detruit ("c'est un truc deco qui dort H24"). Melon intervient avec une analyse froide. Ananas au confessionnal, desoriente. Banane tente de consoler Fraise et se fait rembarrer. Fraise au confessionnal : determination glaciale, la vengeance sera terrible.

**Arc principal :** Cerise demasquee + confrontation Fraise vs Cerise + excuse jumelle detruite
**Shots cles :** PHONEGLOW preuves, DUO confrontation cuisine, CLOSE_UP Fraise fury, SEXY_CONFESSION Cerise faux pleurs, REACTION Citron hilare

---

### EP06 — "Le Tribunal du Coulis"
**Seed base images : 1500-1529**

**Synopsis :** Grenadine annonce le tribunal. Le salon est transforme en tribunal improvise (table coffee = banc du juge, chaises en rangees, seaux a champagne comme maillet). Fraise accuse Mangue — requisitoire sur le corps utilise comme arme. Mangue se defend avec calme souverain : "t'es jalouse, dis-le clairement". Ananas au banc des temoins, entre excuses et deni ("c'etait biologique"). Melon essaie d'appliquer les regles parlementaires — Citron l'envoie balader ("bulletin secret dans une villa avec des cameras"). Cerise accuse Fraise d'avoir un secret kiwi. Vote d'elimination : Mangue est eliminee. Mangue refuse de partir. Les autres sont sous le choc.

**Arc principal :** Tribunal + Fraise vs Mangue + elimination Mangue + Mangue refuse
**Shots cles :** SEXY_BIKINI tribunal spotlight, SEXY_CONFESSION Mangue calme, OVER_THE_SHOULDER confrontation, REACTION Melon procedure

---

### EP07 — "Le Noyau a Nu"
**Seed base images : 1600-1629**

**Synopsis :** Mangue revient en invitee speciale avec une robe upgrade. Citron incredule. Ananas au confessionnal, dechire entre Fraise et Mangue. Banane fait son move sur Fraise au bord de la piscine — elle le rembarre ("t'es pathetique mon gars"). Citron commente la drague de Banane avec degout. Melon donne un conseil a Ananas : "dans la theorie des jeux l'indecision c'est le pire choix" — Ananas est sincrement secoue. Melon au confessionnal, fier pour la premiere fois. Citron emu malgre lui. Ananas declare ses sentiments a Fraise. Fraise hesite. Mangue observe de loin, champagne a la main, impassible.

**Arc principal :** Retour Mangue + aveu Ananas + declaration a Fraise
**Shots cles :** SEXY_DOORWAY Mangue entree doree, DUO Melon/Ananas conseil, SEXY_BIKINI Banane poolside, REACTION Ananas surprised, SOLO_CONF Melon fier

---

### EP08 — "La Finale du Smoothie"
**Seed base images : 1700-1729**

**Synopsis :** Citron ouvre au confessionnal decore finale (disco ball, guirlandes). Grenadine en robe doree de gala. Fraise pose ses conditions a Ananas : "Une seule chance, tu merdes encore et c'est fini." Citron expose definitivement Cerise devant tout le monde — la jumelle n'existe pas, elle a manipule tout le monde depuis le debut. Melon acheve l'excuse avec de la botanique : "le fruit jumeau n'a pas de systeme nerveux". Cerise craque — la jumelle ouvre les deux yeux, masque tombe, mascara coule, villain arc complet. "Saison deux ca va etre le mode destruction." Melon livre un factoid final que personne n'a demande. Mangue fait ses adieux avec classe, champagne et ambiguite ("Mangue s'en va parce que Mangue en a marre de vous"). Grenadine ferme avec question au public. Teaser final mystere.

**Arc principal :** Cerise definitivement demasquee + villain reveal + adieux Mangue + reconciliation Fraise/Ananas + cliffhanger S02
**Shots cles :** SEXY_BACKLESS Fraise robe doree, DUO Citron expose Cerise, SEXY_CONFESSION Cerise villain, CLOSE_UP Citron fury, REACTION Melon factoid, SEXY_BACKLESS Mangue adieu

---

## PART 9 — ERREURS COURANTES

### 9.1 CORPS HUMAIN AU LIEU DE CORPS FRUIT — **WORDING FORT OBLIGATOIRE (18/04/2026)**

**Symptome :** Flux genere un corps caucasien/tan normal avec juste une tete de fruit. Pire cas observe : scene 23 Cerise EP02, rendue en fille humaine avec t-shirt imprime cerises et deux cerises en accessoire — aucun body-fruit du tout.

**Cause :** Wording faible `"Humanoid [gender] body made entirely of smooth [X]-colored skin"` = interprete comme "filtre/teinte" par Flux, pas comme "matiere". Le mot "Humanoid" declenche le default humain.

**Solution (validee 18/04/2026 sur Ananas, Fraise, Citron, Banane, Mangue, Melon, Cerise)** — formulation FORTE :

```
[CHARACTER] character. His/Her entire body is sculpted from [color] [fruit] material — 
every inch of his/her face, neck, chest, shoulders, arms, hands, [legs if visible] 
is [color] [fruit] flesh with [texture signature] covering ALL visible skin. 
No human skin anywhere[, no tan skin, no pale skin, no pink skin — 
only [color] [fruit] material everywhere].
```

**Clauses obligatoires** :
- `sculpted from [fruit] material` (remplace `made entirely of smooth [X]-colored skin`)
- Enumeration explicite body parts visibles (face, neck, shoulders, arms, hands, chest, legs si framing)
- `No human skin anywhere` en positif (Flux ne fait pas de negation)
- Pour cas extremes (Cerise) : preambule `NOT a human [gender], NOT a person with [fruit] accessories. She/He IS literally a living [fruit] fruit.`
- Pour Melon (si cardigan/posture casual) : ajouter `ADULT [gender] in his/her late 20s, adult proportions, NOT a toddler, NOT a child` pour eviter aesthetic baby.
- RETIRER `Humanoid male/female body` (declencheur human default).

Voir `memory/feedback_fruit_body.md` + `feedback_linkedin_1pass_preferred_default.md` pour exemples complets.

### 9.1-bis AUTO-FEEDBACK SUR LES IMAGES (18/04/2026)

**Processus critique** : quand un user signale un rejet sur un sous-ensemble de shots :
1. **Lire les images moi-meme** via le tool Read (multimodal PNG).
2. **Confirmer le failure mode** decrit.
3. **Auditer TOUS les shots du script** par lecture visuelle, pas juste ceux signales — les patterns sont cross-shot (ex: fruit body failure touche tous les shots Ananas avec chemise ouverte).
4. **Proposer liste exhaustive** avec diagnostic avant regen, eviter les allers-retours user.
5. **Cross-check prompt vs feedback DA** : si le wording ne contient pas `sculpted from`, marquer suspect.

Voir `memory/feedback_auto_image_audit.md`.

### 9.1-ter INDEXING SEMANTICS tracking.json (critique 18/04/2026)

**Piege** : tracking.json utilise des line IDs **0-INDEXES** (0..N-1), disk files **1-INDEXES** (line_001..line_NNN).

```
tracking["lines"]["6"]  <-->  displayed shot 7  <-->  disk line_007_speaker_*.png
```

Depuis 18/04, chaque entry tracking inclut un champ `displayed_shot` (1-indexe) pour clarte. Voir `memory/feedback_tracking_index_semantics.md`. **Regle** : `displayed_shot = int(tracking_line_id) + 1`.

### 9.2 DEUX BOUCHES VISIBLES EN DUO

**Symptome :** LTX anime les deux bouches ou la mauvaise bouche.
**Cause :** Les deux personnages sont face camera.
**Solution :** Speaker GAUCHE face camera, Listener DROITE 3/4 dos, bouche CACHEE.

### 9.3 MOUVEMENT LATERAL EN VIDEO

**Symptome :** Hallucinations sur les cotes du cadre vertical, distorsions.
**Cause :** "pan left", "tracking shot" ou absence de "Static camera" dans le prompt LTX.
**Solution :** TOUJOURS terminer par "Static camera, no movement, no zoom, no lateral motion."

### 9.4 REFLET HUMAIN DANS LE MIROIR

**Symptome :** Le reflet dans le miroir montre un visage humain au lieu du fruit.
**Cause :** "REFLECTION shows face" dans le prompt — Flux associe ca a des visages humains.
**Solution :** Miroir FLOU, ou pas de miroir, ou personnage face camera dos au miroir.

### 9.5 DIALOGUES TROP LISSES / LITTERAIRES

**Symptome :** Les lignes sonnent comme un auteur qui essaie d'etre clever.
**Cause :** Trop de jeux de mots fruitiers forces, vocabulaire trop elabore.
**Solution :** Relire chaque ligne en se demandant "un vrai candidat de 22 ans dirait ca ?" Rendre plus cru, plus direct.

### 9.6 TROP DE JEUX DE MOTS FRUITIERS

**Symptome :** Chaque replique est un jeu de mots fruit — ca sonne artificiel.
**Cause :** On est tombe dans le piege du concept.
**Solution :** Max 2-3 double-sens par episode, les MEILLEURS seulement. Le reste = drama brut.

### 9.7 MAJUSCULES DANS LES DIALOGUES TTS

**Symptome :** Qwen3 lit "PUTAIN" comme "P-U-T-A-I-N".
**Cause :** Qwen3 TTS lit les majuscules lettre par lettre.
**Solution :** JAMAIS d'emphase en caps dans les dialogues. Toujours minuscules.

### 9.8 GENERATION HORS PIPELINE

**Symptome :** Image/audio genere sans manifest mis a jour.
**Cause :** Appel direct a ComfyUI API ou TTS subprocess.
**Solution :** TOUTES les generations via `generate_images_fe.py` et `clone_icl_all.py`.

### 9.9 ASSET SUPPRIME OU ECRASE

**Symptome :** Asset precedent perdu, lineage cassee.
**Cause :** `rm`, `unlink`, ou ecrasement direct.
**Solution :** JAMAIS supprimer. Versionner (v2, v3...). Copier, jamais deplacer.

### 9.10 MANIFEST DESYNCHRONISE

**Symptome :** `n_shots` du manifest != nombre de fichiers sur disque.
**Cause :** Generation partielle, crash, ou compteur de batch au lieu de glob.
**Solution :** `n_shots` = `len(glob("shot_*"))`, pas le compteur interne.

### 9.11 PERSONNAGE AU MAUVAIS REGISTRE

**Symptome :** Citron dit "Mangue fait ce qu'elle veut" ou Melon dit "frere".
**Cause :** Melange des registres de vocabulaire entre personnages.
**Solution :** Chaque personnage a son vocabulaire PROPRE (voir Part 2). Verifier chaque ligne.

### 9.12 OVERLAP ENTRE EPISODES

**Symptome :** Meme metaphore, meme formulation, meme decor dans deux episodes differents.
**Cause :** Copie-coller ou manque de verification.
**Solution :** Verifier l'unicite de chaque prompt, dialogue, et description contre tous les autres episodes.

### 9.13 SEXY INSUFFISANT

**Symptome :** Episode avec seulement 2-3 shots sexy sur 25.
**Cause :** Auto-censure ou oubli de la regle.
**Solution :** MINIMUM 40% de shots sexy. Pas de plafond. Le sexy est l'ADN du show.

### 9.14 LISTENER PLUS GROS QUE LE SPEAKER

**Symptome :** LTX anime le listener au lieu du speaker.
**Cause :** Le listener est en premier plan ou plus grand.
**Solution :** Speaker = premier plan, plus grand, centre. Listener = arriere ou cote, plus petit ou meme echelle.

### 9.15 TENUE PAR DEFAUT REPETITIVE

**Symptome :** Fraise porte TOUJOURS sa robe rose paillettes dans chaque shot.
**Cause :** On copie le character card sans adapter la tenue a la scene.
**Solution :** Vetements alternatifs per-scene : bikini, lingerie, towel, bedsheet, robe de chambre, camisole, maillot. La tenue du character card est le DEFAUT, pas l'obligation.

### 9.16 COMFYUI ET TTS EN MEME TEMPS

**Symptome :** OOM (Out of Memory) sur le GPU.
**Cause :** ComfyUI et Qwen3 TTS lancees simultanement.
**Solution :** Exclusivite GPU. Tuer ComfyUI avant TTS. Tuer TTS avant ComfyUI.

### 9.17 DRY-RUN SAUTE

**Symptome :** Batch de 30 images genere avec les mauvais prompts.
**Cause :** Pas de dry-run avant la generation GPU.
**Solution :** TOUJOURS `--dry-run` avant `--generate`. Un dry-run coute ZERO. Un batch rate coute des HEURES.

### 9.18 TEXTE DANS LES PROMPTS IMAGE

**Symptome :** Flux genere du texte illisible hallucine sur l'image.
**Cause :** Le prompt contient des mots, labels, ou signes ecrits.
**Solution :** PROHIBITION ABSOLUE de texte dans les prompts image. Chiffres (1,2,3) OK. Mots JAMAIS.

### 9.19 CERISE SANS SA JUMELLE

**Symptome :** Cerise generee comme une seule cerise sans la deuxieme sur la tige.
**Cause :** Character card tronquee ou description incomplete.
**Solution :** TOUJOURS inclure "An anthropomorphic cherry pair connected by a green stem — only the main cherry has a face. The second smaller cherry hangs behind her shoulder" dans le prompt.

### 9.20 MELON SANS SON CARDIGAN

**Symptome :** Melon genere en maillot de bain a la pool party.
**Cause :** Adaptation de tenue qui va contre le running gag.
**Solution :** Melon est TOUJOURS en cardigan. C'est le gag. Le seul habille de la pool party.

---

## ANNEXE : FICHIERS DE REFERENCE

| Fichier | Chemin |
|---------|--------|
| Config personnages | `projects/fraise_vs_avocat/config_C.json` |
| Vocabulaire | `projects/fraise_vs_avocat/VOCABULAIRE_C.md` |
| Notes de production | `projects/fraise_vs_avocat/PRODUCTION_NOTES.md` |
| Script EP01 | `projects/fraise_vs_avocat/script_s01e01_C.json` |
| Script EP02 | `projects/fraise_vs_avocat/script_s01e02_C.json` |
| Script EP03 | `projects/fraise_vs_avocat/script_s01e03_C.json` |
| Script EP04 | `projects/fraise_vs_avocat/script_s01e04_C.json` |
| Script EP05 | `projects/fraise_vs_avocat/script_s01e05_C.json` |
| Script EP06 | `projects/fraise_vs_avocat/script_s01e06_C.json` |
| Script EP07 | `projects/fraise_vs_avocat/script_s01e07_C.json` |
| Script EP08 | `projects/fraise_vs_avocat/script_s01e08_C.json` |
| Ce guide | `projects/fraise_vs_avocat/GUIDE_PRODUCTION_ZIZIFRUITS.md` |
| Pipeline CLAUDE.md | `CLAUDE.md` (racine du projet) |
| Asset Discovery | `shared/asset_discovery.py` |
| Script Schema | `shared/script_schema.py` |
| Workflow Builder | `shared/workflow_builder.py` |

---

*Ce document est la source de verite unique pour le projet Zizi Fruits Mega Fruits.
Toute question de production doit d'abord etre resolue par ce guide.
En cas de conflit avec d'autres documents, ce guide a priorite pour les regles specifiques au projet.*
