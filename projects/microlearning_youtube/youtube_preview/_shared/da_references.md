# Références DA — chaînes YouTube inspirantes

Document vivant. Sert de référence visuelle + éditoriale pour les 2 chaînes
qu'on construit :

- **Projet 1 — "Petit malin"** (ce projet, `microlearning_youtube/`)
  → DA orange vive, stickers/bonhommes, rythme rapide. Inspiré de
  **KnowSense** + **SimpleMindMap**.
- **Projet 2 — à créer plus tard** (futur projet, à scaffolder dans son
  propre dossier)
  → Calme, images travaillées (pas de stickers), rythme lent, public + âgé.
  Inspiré de **PsyMinute**.

> ⚠️ Limitation technique : WebFetch sur les pages chaîne YouTube ne ramène
> que le chrome générique (le contenu réel est rendu côté client en JS).
> Les sections "À VÉRIFIER" ci-dessous attendent soit des screenshots fournis
> par l'utilisateur, soit une vérification visuelle directe.

---

## Référence 1 — KnowSense (KnowSense01)

URL : https://www.youtube.com/@KnowSense01/videos
Langue : Anglais
Genre : Psychologie / self-improvement / vulgarisation

### À vérifier via screenshot
- [ ] Banner — couleur exacte (jaune ? rouge ? autre teinte chaude ?)
- [ ] Profile pic — illustration / logotype / monochrome ?
- [ ] Thumbnails : layout (texte gauche / dessin droite ?) confirmé ?
- [ ] Couleur de surlignage des mots-clés
- [ ] Police principale (sans-serif épaisse italique ?)
- [ ] Tonalité narration en voix off

### Pattern thumbnails attendu (à confirmer)
- Texte court, **mots clés en couleur d'accent** (jaune ou rouge selon la
  charte), **MAJUSCULES**, gras condensé.
- Dessin à droite (illustration simple, parfois bonhomme stick, parfois objet).
- Fond uni clair (souvent blanc ou crème) ou le ton de l'accent.

### Notes de production
- Format vidéo : courtes (5-10 min), narration EN
- Volume publication : régulier
- Rythme : moyen-rapide

---

## Référence 2 — SimpleMindMap

URL : à confirmer (handle exact non donné par user)
Langue : à confirmer (probablement Anglais)
Genre : Mind map / éducation / vulgarisation visuelle

### À vérifier via screenshot
- [ ] Handle YouTube exact
- [ ] Banner — couleur dominante
- [ ] Style mind map dans les thumbnails ?
- [ ] Pattern des mots-clés mis en valeur

### Hypothèse
Chaîne mind-map oriented où les thumbnails reproduisent un style "schéma
manuel" avec branches colorées. À vérifier avant de citer comme référence
de DA.

---

## Référence 3 — PsyMinute

URL : à confirmer (handle exact non donné par user)
Langue : Français
Genre : Psychologie / santé mentale / public + âgé

### À vérifier via screenshot
- [ ] Handle YouTube exact (@psyminute ?)
- [ ] Banner — couleur dominante (probablement teinte douce, sérieuse)
- [ ] Profile pic — logo type / illustration
- [ ] Thumbnails : photos travaillées ? Illustrations réalistes ?
- [ ] Pas de stick-figures
- [ ] Police, mise en page

### Pattern d'inspiration pour Projet 2
- **Pas de bonhommes stickers**
- Images plus **travaillées** (illustration éditoriale, photo, peinture
  digitale ?)
- Rythme **lent** : moins de coupes/shots par minute
- Cible **+ âgée** : ton plus posé, vocabulaire plus précis, références
  plus matures

---

## Proposition palette orange pour Projet 1 "Petit malin"

User a demandé : orange **vif + profond**, dans la même vibe que les couleurs
fortes utilisées par KnowSense / SimpleMindMap.

3 candidats hex à départager :

| Hex | Nom proposé | Caractère | RGB | Usage type |
|---|---|---|---|---|
| `#FF6A00` | **Orange brûlé** | équilibré, chaud, lisible sur fond clair et sombre | 255,106,0 | banner + accent |
| `#FF5A1F` | **Orange agrumes** | légèrement plus rouge, énergique, "pop" | 255,90,31 | accent fort, mots surlignés thumbnail |
| `#F26B00` | **Orange Pantone 1505 C** | un peu désaturé, plus posé, design system pro | 242,107,0 | si on veut moins agressif |

Recommandation par défaut : **`#FF6A00`** comme `accent_color` dans le
`channel.json` (déjà placé). Switcher vers `#FF5A1F` si la perception en
preview semble trop "calme". `#F26B00` si trop tape-à-l'œil.

### Test pratique pour choisir
1. Préparer 3 mockups de thumbnail avec les 3 oranges sur le même shot
   (ex. v02 "AVANT / APRÈS dopamine").
2. Mettre les 3 côte à côte dans le viewer en mode `/youtube/compare`.
3. Verdict utilisateur.

---

## TODO pour avancer le brief DA

- [ ] User fournit screenshots des 3 chaînes (ou liens images directs) →
      je remplis les sections "À vérifier"
- [ ] Trancher l'orange (3 candidats ci-dessus, ou autre suggéré par user)
- [ ] Définir le pattern thumbnail Petit malin (template précis :
      "drawing à droite + texte gauche + mot surligné orange en majuscules")
- [ ] Choisir le nom définitif (Petit malin ? Ptit malin ? autre ?)
- [ ] Banner concept (à briefer pour génération Flux 2 Dev 2560×1440)
- [ ] Profile picture concept (logotype simple, 800×800, lisible en 98 px)
- [ ] Décider du scope du Projet 2 (sera-t-il un fork de microlearning_youtube
      avec autre DA, ou un nouveau projet from scratch ?)
