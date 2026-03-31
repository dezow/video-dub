# Scènes Antiques (POV Historique) — Notes de production

## Concept
Personnages historiques célèbres qui filment en mode selfie/vlog et racontent des anecdotes de leur vie à la première personne. Format vertical TikTok. Ton moderne et décalé ("et si Cléopâtre avait TikTok").

## Style visuel
- **Ultra-réaliste** : photo-quality, 8K, texture de peau visible, grain film
- **POV selfie** : le personnage tient la caméra en contre-plongée (bras tendu)
- **Objectif** : 24mm grand angle, légère distorsion selfie, f/2.0
- **Le personnage remplit le cadre** : visage au premier plan, décor en arrière-plan
- **Décor** : hyper-détaillé, reconnaissable immédiatement (pyramides, colonnes, etc.)

## Personnages testés

### Cléopâtre
- **Époque** : Alexandrie, ~30 av. J.-C.
- **Apparence** : 30 ans, peau olive, yeux kohl, couronne cobra dorée, robe lin blanc, bijoux lapis-lazuli
- **Voix** : femme séductrice 30 ans, joueuse, légèrement arrogante, influenceuse beauté, rires
- **Seed image** : 3030
- **Seed voix** : 500
- **Décor** : palais d'Alexandrie, colonnes granit rose, vue mer, serviteurs, chat doré
- **Ton** : confession intime, gossip, mode vlog beauté

### Jules César
- **Époque** : Alésia, 52 av. J.-C.
- **Apparence** : 50 ans, cheveux gris courts, mâchoire carrée, armure bronze, cape rouge, laurier, coupure joue
- **Voix** : homme confiant 50 ans, énergie commandant militaire, humour sec, CEO LinkedIn
- **Seed image** : 4444
- **Seed voix** : 501
- **Décor** : champ de bataille post-Alésia, légions romaines, aigles dorés, fumée, collines Gaule
- **Ton** : personal branding, conseil stratégique, vlog victoire

### Toutânkhamon (pas encore testé)
- **Époque** : Vallée des Rois, ~1323 av. J.-C.
- **Apparence** : ado 18 ans, peau brune, yeux kohl, coiffe nemes bleu/or, pectoral scarabée
- **Voix** : ado français 17-18 ans, Gen-Z anxieux essayant d'être cool, nerveux
- **Seed image** : 1323
- **Seed voix** : 502
- **Décor** : intérieur tombeau, hiéroglyphes peints, sarcophage doré, trésors
- **Ton** : teenager overwhelmed, humour auto-dérision, "les adultes sont bizarres"

## Règles LTX

- **Personnage face caméra** (selfie POV), bouche bien visible
- **Prompt LTX** : "[Personnage] filming themselves in selfie mode, talking directly to camera with animated expressions. Static camera, very slow subtle zoom in. No lateral movement. [ambiance spécifique]"
- **JAMAIS** de mouvement latéral
- **Le personnage gesticule** : pointe derrière lui, montre le décor, hausse les épaules
- **Durée** : calée sur la durée de la narration TTS (~15-25s)

## Règles images Flux 2

- **TOUJOURS commencer par** : "Vertical 9:16 selfie POV composition, ultra-realistic 8K photograph"
- **Le personnage tient une caméra invisible** : "holding an invisible camera at arm's length, slight low angle"
- **Spécifier l'objectif** : "Shot on [marque], 24mm wide angle, f/2.0, slight lens distortion from selfie angle"
- **Le décor est DERRIÈRE le personnage** (arrière-plan) : pas de gros plan sur le décor
- **Expression faciale** : doit correspondre au ton de la narration (mischievous, confident, nervous)

## Narrations — principes d'écriture

- **À la première personne** ("Salut, c'est Cléopâtre")
- **Ton moderne** : langage contemporain, références actuelles ("personal branding")
- **Anecdotes intimes** : vie privée, confessions, détails clichés mais amusants
- **Hook en 2 secondes** : première phrase = accroche immédiate
- **Punchline finale** : dernière phrase = twist ou chute
- **Durée** : 15-25s (4-6 phrases)

## Leçons apprises

1. ✅ POV selfie avec 1 personnage = LTX lip-sync fonctionne
2. ✅ Les narrations à la première personne en ton moderne = viral
3. ❌ Le prompt LTX ne doit PAS décrire la scène (c'est l'image qui le fait)
4. ❌ Résolution 1280×720 pour un format vertical = LTX le met en portrait quand même
5. ✅ Le prompt LTX doit préciser "static camera, no lateral movement" pour le format vertical

## Prochaines scènes à produire

- Néfertiti (au miroir, commentant sa propre beauté)
- Spartacus (dans l'arène, avant le combat)
- Marie-Antoinette (au château de Versailles, "qu'ils mangent de la brioche")
- Léonard de Vinci (dans son atelier, montrant la Joconde en cours)
- Napoléon (à cheval, vlog de campagne)
