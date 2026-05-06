# Template — User-photo persona (approche 2026-05-06)

**Pivot** : on n'utilise PLUS Flux pour générer des images de sosie. L'utilisateur fournit ses **vraies photos**, et Claude génère **uniquement la couche meta** (compte + captions).

## Workflow

1. **User crée un dossier `segments/<persona_id>/photos/`** et y dépose ses vraies photos JPEG/PNG. Les noms de fichier peuvent être libres (ex. `IMG_1234.jpg` ou `01_balcon_matin.jpg`).
2. **User demande à Claude de créer la persona** : "fais-moi une persona sosie-amateur de [CELEB]". Claude écrit `<persona_id>.json` avec name/handle/bio/email/touche perso.
3. **Pour chaque photo** : user dit "ajoute la photo X, c'est moi qui [contexte]". Claude lit la photo (Read tool), interprète, écrit une caption first-person Insta-style + des hashtags.
4. **L'entrée photo est ajoutée** au tableau `photos[]` du persona JSON.

## Schema

Voir `_TEMPLATE.json` (à côté).

## Conventions naming

- `persona_id` : snake_case, court (`joules`, `jules_marseille`, `riguette`, etc.)
- `display_name` : ce qui apparaît sur le compte (peut différer du handle)
- `handle` : `@xxxxxxxx` Insta — souvent `prenom.suffixe` ou `prenom_xxx`
- `email` : `prenom.suffixe@gmail.com` plausible

## Tone / vocab par target

| Target | Vocab marqueurs | Hashtags récurrents |
|---|---|---|
| **JUL** | wesh, frérot, ouais ouais, 13, claquettes-chaussettes, OM, Marseille à mort, planète mars, OVNI | #DOREDEPLATINE #OM #Marseille #13 #JUL |
| **Booba** | Le DUC, on ne parle plus, OKLM, sale, on a mis K.O., Boulbi | #Booba #OKLM #Boulbi #92 |
| **Brigitte M.** | (cas spécial — sosie senior) absolument, élégance à la française, Élysée, Tuileries | #SosieParodie #Paris7 (pas de hashtags polémiques) |
| **Aya Nakamura** | gangsta, chéri, djadja, Aya, paris-bamako, pookie | #Aya #Djadja #Pookie #Paris |

## Règles caption (first-person classic Insta FR)

- **Ton** : très casual, parlant comme si on postait sur son propre compte
- **Longueur** : 30-150 chars en moyenne (parfois plus pour un caption "réflexion")
- **Émojis** : 1-3 par caption, jamais 5+
- **Hashtags** : 3-8 à la fin, dont 2-3 marqueurs persona (ex: `#DOREDEPLATINE` toujours sur les posts JUL-sosie)
- **Première personne** : "moi", "j'ai", "on a", "wesh les frères"
- **Pas de méta-réflexion sur le sosie** dans la caption (= reste IN-PERSONA, pas "je ressemble à X")
- **Géolocalisation** : balancer un quartier/ville/département quand pertinent ("13013", "Vieux-Port", "Calanques")

## Ne PAS faire

- ❌ Captions génériques ChatGPT-style ("Magnifique journée pleine de soleil et de bonheur")
- ❌ Mentionner que c'est un compte sosie/parodie dans la caption (la bio le dit déjà)
- ❌ Hashtags trop nombreux (>8) → lecture tag-spam
- ❌ Trop d'emojis → cringe
- ❌ Phrases trop construites/littéraires → casser le ton "vrai mec"
- ❌ Tutoiement explicite à l'audience ("comme vous le savez") → laisser implicite
- ❌ Captions toutes pareilles → varier longueur, ton (boastful/contemplative/blagueur), structure

## Validation user

Tout ce que je génère est **proposé**, pas pushé direct. User valide avant que ça aille dans le persona JSON. User peut dire "remplace par X" ou "plus court" ou "trop neutre, plus marseillais".
