# Suivi d'avancement — Livre de recettes

Référence : [brief-site-recettes.md](brief-site-recettes.md)
Dernière mise à jour : 2026-12-13

**Avancement global : 47 / 50 tâches (94 %)** — 🌐 en ligne : https://josephsaved.github.io/recettes/foufou/

Légende : `[ ]` à faire · `[~]` en cours · `[x]` fait · `[!]` bloqué

### 📌 Décisions
- **13 déc. — Plusieurs livres dans un seul dépôt.** Premier livre : **Foufou** (`livres/foufou/`). Ajouter un livre plus tard : `py scripts/nouveau_livre.py "Prénom"`. Pas de 2ᵉ compte GitHub (interdit par GitHub) : tout est sur ton compte.
- **13 déc. — Ajout depuis le site lui-même** (page « + Ajouter » : lien ou saisie rapide, photo du téléphone). Elle passe par GitHub en coulisse avec une **clé d'accès** collée une seule fois sur chaque téléphone ; tes proches n'ont pas besoin de compte GitHub.
- **13 déc. — Accueil d'un livre = catégories ; recettes en ordre alphabétique dans chaque catégorie.**
- **13 déc. — Couleurs : automne / bordeaux** (pas de crème ni de terracotta). Mode sombre : charbon + bordeaux + or.
- **13 déc. — Photos gardées dans le dépôt** (`livres/<livre>/images/<slug>.jpg`, 1200 px max). Lien d'origine en secours si le téléchargement échoue.

### ⚠️ Points d'attention
- Lancer Python avec **`py`** (la commande `python` tombe sur le raccourci du Microsoft Store). Pour corriger : Paramètres → Applications → Paramètres avancés des applications → Alias d'exécution → désactiver « python.exe » et « python3.exe ».
- Voir le site en local : `py scripts/build.py` puis `py -m http.server -d site` → http://localhost:8000
- La page « Ajouter » ne marche qu'une fois en ligne (en local, elle affiche la commande à utiliser).
- Limite connue : en changeant les portions, l'accord n'est pas ajusté (« 3 tasse »).

---

## 1. Structure du projet — 3/3 ✅
- [x] Arborescence : `livres/<livre>/{livre.json, recettes/, images/}`, `scripts/`, `templates/`, `static/`, `.github/`, `tests/`
- [x] `requirements.txt` (recipe-scrapers, requests, jinja2, pillow)
- [x] Recettes d'exemple dans Foufou : pouding chômeur, pâtes au pesto, cookies (importée d'Allrecipes, avec photo)

## 2. Import par lien (`scripts/import_recipe.py`) — 6/6 ✅
- [x] Récupération de la page (`requests` + User-Agent navigateur)
- [x] Extraction avec `recipe-scrapers` (champs en try/except, groupes d'ingrédients)
- [x] Erreur claire si aucun ingrédient / étape (suggère la saisie rapide)
- [x] Doublons (lien normalisé : sans www, `utm_…`, `#`, `/` final), par livre
- [x] Photo gardée dans le dépôt
- [x] Option `--html-file` pour tester hors ligne

## 3. Saisie rapide (même script, mode `--issue`) — 7/7 ✅
- [x] Détection auto du mode (ingrédients + étapes remplis → saisie ; sinon → lien)
- [x] Retrait des puces / numéros / cases `[ ]` / « Étape 1 : », majuscule en début de ligne
- [x] Groupes d'ingrédients (`Sauce :`)
- [x] Temps (`15`, `1h30`, `1 h 30`, `2h`, `45 min`, `1:30`)
- [x] Photo : envoyée depuis la page « Ajouter » ou jointe sur GitHub
- [x] `_No response_` ignoré
- [x] Slug (ASCII, 60 car. max, `-2`, `-3`…) + JSON + `$GITHUB_OUTPUT` (ok, slug, title, livre, error)

## 4. Génération du site (`scripts/build.py` + templates) — 5/5 ✅
- [x] `build.py` (Jinja2 → `site/`, dépôt lu dans `GITHUB_REPOSITORY`)
- [x] **Plusieurs livres** : page d'accueil des livres, une adresse et une icône d'app par livre
- [x] `base.html` (PWA, viewport-fit, theme-color clair/sombre)
- [x] `index.html` du livre (recherche, filtres par tag, grille, compteur)
- [x] `recipe.html` (gabarit unique)

## 5. Front-end (`static/`) — 8/8 ✅ (à confirmer sur iPhone)
- [x] `style.css` (clair/sombre auto, safe-area, ui-serif / system-ui)
- [x] Recherche instantanée (sans tenir compte des accents) + filtres tags
- [x] Portions −/+ (entiers, décimales, fractions, ½ ¼ ¾ ⅓, mixtes, plages)
- [x] Ingrédients à cocher (barrés)
- [x] Étape courante surlignée
- [x] Bouton « Écran allumé » (Wake Lock + `visibilitychange`)
- [x] Bouton « + Ajouter » (mène à la page d'ajout du livre)
- [x] Manifest + icônes 180 px / 512 px

## 5 bis. Page « Ajouter » (`templates/ajouter.html`, `static/ajouter.js`) — 5/5 ✅ (à tester en ligne)
- [x] Clé d'accès enregistrée sur l'appareil (vérifiée auprès de GitHub)
- [x] Onglets « Par lien » / « Saisie rapide » (`ajouter.html#saisie` ouvre la saisie)
- [x] Photo du téléphone réduite (1600 px) puis envoyée
- [x] Suivi en direct : « importée… publication… » → bouton « Voir la recette », ou message d'erreur
- [x] `scripts/nouveau_livre.py` pour créer un livre

## 6. GitHub (formulaires + workflows) — 5/5 ✅ (à tester en ligne)
- [x] `ISSUE_TEMPLATE/1-lien.yml` (champ Livre facultatif)
- [x] `ISSUE_TEMPLATE/2-saisie-rapide.yml`
- [x] `ISSUE_TEMPLATE/config.yml` (`blank_issues_enabled: false`)
- [x] `workflows/import.yml` : label + propriétaire, `ISSUE_BODY` en variable d'env., commit, publication, commentaire, fermeture ; erreur → commentaire, demande laissée ouverte
- [x] `workflows/deploy.yml` : `workflow_call` depuis l'import, checkout de la branche par défaut, ignore les envois de photo

## 7. Tests — 5/5 ✅
- [x] Import hors ligne (`tests/page-recette.html`)
- [x] Parseur de saisie rapide + classement — `py -m unittest discover -s tests` : **22/22 OK**
- [x] Doublons
- [x] Rendu mobile 390 px clair/sombre (accueil des livres, livre, recette, page Ajouter)
- [x] Mise à l'échelle des portions : 17/17, dont les mesures entre parenthèses (`tests/echelle.html`)

## 8. Mise en ligne — 3/6
Dépôt : https://github.com/Josephsaved/recettes (public)
- [x] Créer le dépôt GitHub et pousser le code (commits signés avec l'adresse « noreply » de GitHub, pas ton courriel)
- [x] Settings → Pages → Source : **GitHub Actions** — 1ʳᵉ publication réussie (27 s)
- [x] Créer la **clé d'accès** (token fine-grained : ce dépôt seulement, Issues + Contents en écriture)
- [~] Premier ajout réel depuis le site : lien ✅ (Ricardo), saisie rapide avec photo à essayer
- [ ] Sur iPhone : Safari → Partager → **Sur l'écran d'accueil** ; vérifier « Écran allumé »
- [ ] Donner l'adresse du livre + la clé à Foufou

---

## Journal
- **2026-12-13** — Brief lu, suivi créé.
- **2026-12-13** — Section 1 : dossiers, `requirements.txt`, 2 recettes d'exemple. (Python est bien installé : utiliser `py`.)
- **2026-12-13** — Sections 4 et 5 : génération du site, gabarits, style, JS, icônes. Testé à 390 px clair/sombre.
- **2026-12-13** — Section 2 : import par lien avec photo gardée. Testé hors ligne et sur Allrecipes.
- **2026-12-13** — Nouvelle orientation : plusieurs livres (Foufou en premier) + ajout depuis le site. Recettes déplacées dans `livres/foufou/`. Sections 3, 5 bis, 6 et 7 faites : saisie rapide, page « Ajouter », formulaires et workflows GitHub, 19 tests automatiques OK, YAML validé.
- **2026-12-13** — Mise en ligne : dépôt `Josephsaved/recettes` créé, Pages en mode GitHub Actions, code poussé, site publié et vérifié.
- **2026-12-13** — Clé d'accès créée par toi et validée (enregistrée dans Chrome sur le PC).
- **2026-12-13** — Retours : palette **vert sauge + gris** (au lieu du crème/terracotta), bouton « + Ajouter une recette », lien « ‹ Les recettes » pour revenir. Les fichiers de style ont maintenant un numéro de version, pour que les téléphones ne gardent plus l'ancienne version en cache.
- **2026-12-13** — Palette changée pour une palette **automne : bordeaux** (#7b1e2e), surlignage moutarde, gris chauds rosés ; vieux rose en mode sombre. Icône bordeaux.
- **2026-12-13** — Mode sombre refait (le vieux rose n'allait pas) : fond charbon chaud, boutons bordeaux à texte blanc, liens et petits titres **or** (#e3b868).
- **2026-12-13** — ✅ **Premier ajout réel par lien** : « Brownies moelleux » (Ricardo), importée avec sa photo et publiée.
- **2026-12-13** — Retour : la recette n'était pas classée. Ajout du **classement automatique** : catégorie du site (« Desserts » → dessert, « Main Dish » → plat principal…) + catégorie déduite du titre (brownies → dessert + chocolat, poulet, pâtes, soupe…). Tes tags passent en premier. `scripts/classer.py` a classé les recettes existantes. 22 tests OK.
- **2026-12-13** — Retour : **l'accueil du livre montre seulement les catégories** (Déjeuners, Entrées, Soupes, Salades, Plats principaux, Pâtes, Poulet, Bœuf, Porc, Poissons, Fruits de mer, Accompagnements, Pains, Sauces, Desserts, Boissons, Collations, Autres ; seulement celles qui ont des recettes). Dans une catégorie : recettes **par ordre alphabétique**, filtres par tags (chocolat, érable…). La recherche de l'accueil cherche dans toutes les recettes. Sur une recette, le retour mène à sa catégorie (« ‹ Desserts »).
- **2026-12-13** — Retour : le lien d'origine était seulement en bas de page. Ajout d'un bouton **« Voir la recette originale ↗ »** sous le titre (« Voir la source ↗ » pour une saisie rapide avec lien vidéo), ouvert dans un nouvel onglet. Corrigé aussi : les portions changent maintenant la 2ᵉ mesure entre parenthèses (« 115 g (3/4 tasse) » ×2 → « 230 g (1 ½ tasse) »). 17/17 cas OK.
- **2026-12-14** — Liens redonnés (livre, Ajouter, dépôt, Actions). Expliqué comment mettre le site en **app sur iPhone** : Safari → Partager → « Sur l'écran d'accueil ». Dans l'app, il faut recoller la clé une fois, parce qu'elle a sa propre mémoire, séparée de Safari. « Écran allumé » demande iOS 16.4 ou plus. Le serveur local du PC (port 8000) a été arrêté par Windows faute de mémoire ; il n'est plus utile depuis la mise en ligne.
- **2026-12-14** — Conversation et avancement enregistrés.
- **Prochaine étape :** essayer la saisie rapide avec une photo, puis installer l'app sur l'iPhone et vérifier « Écran allumé ».

### 🔁 Pour reprendre plus tard
- Livre : https://josephsaved.github.io/recettes/foufou/
- Ajouter : https://josephsaved.github.io/recettes/foufou/ajouter.html
- Dépôt : https://github.com/Josephsaved/recettes · Actions : https://github.com/Josephsaved/recettes/actions
- Tests : `py -m unittest discover -s tests` · Générer le site : `py scripts/build.py`
- Nouveau livre : `py scripts/nouveau_livre.py "Nom"` · Reclasser : `py scripts/classer.py`
