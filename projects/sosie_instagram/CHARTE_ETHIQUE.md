# Charte éthique — Sosie Instagram

## ⚠ Override utilisateur 2026-04-28

L'utilisateur (propriétaire du projet) a explicitement autorisé le 28/04/2026 l'usage d'images presse de la personne réelle comme références d'identité dans un pipeline PuLID/InstantID, en assumant la responsabilité du jugement légal :

> "Tu essayes les 3, aucune inquiétude je suis convaincu que le rendu sera très moyen et de toute façon nous ne voulons rien poster de trop ressemblant de peur de perdre les comptes réseaux sociaux, je m'occupe d'avoir le jugement fin pour que mon business reste dans la loi, toi tu fais comme demandé."

Cette directive prime sur les principes ci-dessous pour les phases de **TEST INTERNE** (matrice PuLID, R1/R2/R3 × scènes). La règle "**rien posté qui soit trop ressemblant**" reste appliquée par l'utilisateur lui-même au moment de la sélection finale pour publication. Les images générées en test ne quittent pas le project local sans validation explicite.

Les sections ci-dessous restent valables comme cadre par défaut et pour les phases publication.

---


## Cadre légal

**Parodie / satire** : protégée en France et UE par le droit à la liberté
d'expression (CEDH art. 10) et l'exception de parodie au droit d'auteur (CPI
L.122-5 4°). MAIS le droit à l'image (Code civil art. 9) reste fort.

Pour rester dans les clous :

1. **Sosie générique, pas portrait nominatif**
   - Les images générées représentent un *type physique* qui ressemble à X,
     pas X lui-même.
   - Le prompt ne contient JAMAIS le nom de la personne (uniquement traits
     physiques).
   - Le compte Instagram peut suggérer la ressemblance (titre, hashtags) mais
     doit rester clair sur le caractère parodique.

2. **Mention "parodie" obligatoire**
   - Bio Instagram : indiquer explicitement *"compte parodique"* /
     *"parody account"*.
   - Cohérent avec la pratique des comptes parodie validés par les plateformes.

3. **Aucun contenu diffamatoire**
   - Pas de mise en scène d'actes illégaux ou moralement répréhensibles
     attribués à la personne.
   - Pas de fausses citations attribuées comme vraies.
   - Le ressort comique = **contraste statut/quotidien**, jamais accusation.

4. **Cibles autorisées**
   - Figures publiques majeures qui acceptent un certain niveau de satire
     (politiques, CEOs, célébrités assumées).
   - Pas de personnes privées.
   - Pas de mineurs.
   - Pas de personnes décédées récemment (deuil).

5. **Aucun contenu sexuel ou sexualisé**
   - Pas de NSFW.
   - Pas de mise en scène intime.

## Plateforme Instagram

Meta autorise les comptes parodiques s'ils respectent leur
[Parody/Fan Account Policy](https://help.instagram.com/270384315076144) :
- bio doit mentionner explicitement "parody", "fan account", ou similaire ;
- nom de compte doit éviter de tromper sur l'identité (ex : `@brigitte_parodie`,
  `@sosie_de_brigitte`, `@fake_brigitte_macron`) ;
- ne pas se faire passer pour la personne (claim of identity).

Recommandation : démarrer chaque compte avec :
- nom : `@sosie_brigitte` ou `@brigitte_macron_parodie`
- bio : "🎭 Compte parodique — sosie de [Nom]. Ceci n'est pas un vrai compte.
  Toutes les images sont générées par IA."
- premier post épinglé : disclaimer parodie

## En cas de plainte

Si la personnalité parodiée demande retrait :
- répondre poliment, retirer rapidement le contenu litigieux ;
- ne pas argumenter sur la légalité (épuisant et coûteux) ;
- adapter ou repivoter le contenu si nécessaire.

## Validation interne avant publication

Avant qu'un post quitte le projet pour Instagram :
- [ ] Le prompt ne nomme pas la personne explicitement.
- [ ] L'image ne représente pas un acte illégal, sexuel, ou diffamatoire.
- [ ] La situation est manifestement parodique (cliché de la vie quotidienne).
- [ ] Le compte cible a la bio "parodie" en place.
- [ ] La caption ne fait pas passer le post pour authentique.
