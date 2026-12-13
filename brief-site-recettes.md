# Projet : site recueil de recettes (GitHub Pages, accès iPhone/iPad)

## Objectif
Site statique de recettes avec un **gabarit constant** pour toutes les recettes.
Ajout depuis le téléphone, **sans IA**, de deux façons :
1. **Par lien** : on colle l'URL d'une page de recette et elle est importée automatiquement.
2. **Saisie rapide** : on tape vite les ingrédients et les étapes (vidéo, recette de famille, etc.) et un script remet le tout au format.

## Architecture
```
recettes/
├── recipes/*.json                 # 1 recette = 1 fichier JSON
├── scripts/
│   ├── import_recipe.py           # lien → JSON, ou corps d'issue → JSON
│   └── build.py                   # Jinja2 → site/
├── templates/                     # base.html, index.html, recipe.html (gabarit unique)
├── static/                        # style.css, app.js, manifest, icônes
├── .github/
│   ├── ISSUE_TEMPLATE/            # 1-lien.yml, 2-saisie-rapide.yml, config.yml
│   └── workflows/                 # import.yml, deploy.yml
└── requirements.txt               # recipe-scrapers, requests, jinja2
```

### Import par lien
- Utiliser `recipe-scrapers` (`scrape_html(html, org_url=url, supported_only=False)`) : la librairie lit les données schema.org/Recipe en JSON-LD publiées par la plupart des sites.
- Récupérer la page avec `requests` et un User-Agent de navigateur.
- Lire chaque champ à l'intérieur d'un try/except (certains sites n'ont pas tous les champs).
- Si aucun ingrédient ou aucune étape n'est trouvé : afficher une erreur claire qui suggère la saisie rapide.
- Avant d'écrire, vérifier que la recette n'existe pas déjà (comparaison sur l'URL source normalisée).

### Saisie rapide (formulaire d'issue)
Champs : titre, portions, préparation (min), cuisson (min), ingrédients, étapes, source (lien vidéo, optionnel), photo jointe (optionnelle), tags, notes.

Règles du parseur :
- Une ligne = un ingrédient ou une étape.
- Retirer les puces et la numérotation (`-`, `*`, `•`, `1.`, `1)`, `[ ]`).
- Une ligne d'ingrédient qui finit par `:` ouvre un groupe (ex. `Sauce :`).
- Mettre une majuscule en début de ligne.
- Temps : `15` → 15, `1h30` / `1 h 30` → 90, `2h` → 120, `45 min` → 45.
- Photo : extraire l'URL de l'image jointe (`![...](url)` ou `<img src="...">`).
- Ignorer les sections vides (`_No response_`).
- Distinguer le mode automatiquement : si le corps contient les sections « Ingrédients » et « Étapes », c'est une saisie manuelle ; sinon, c'est un lien.

## Schéma JSON
```json
{
  "titre": "Pâtes au pesto",
  "source": "https://…",
  "site": "exemple.com",
  "auteur": null,
  "image": "https://…/photo.jpg",
  "description": null,
  "portions": 4,
  "rendement": "4 portions",
  "temps": { "prep": 10, "cuisson": 12, "total": 22 },
  "ingredients": [
    { "groupe": null, "items": ["400 g de pâtes", "2 gousses d'ail"] },
    { "groupe": "Sauce", "items": ["250 ml de crème 35 %"] }
  ],
  "etapes": ["Cuire les pâtes al dente.", "…"],
  "tags": ["rapide", "végé"],
  "notes": null,
  "manuel": false,
  "ajoute_le": "2026-12-12"
}
```
- Temps en minutes (entiers ou `null`).
- Le slug du fichier est tiré du titre (ASCII, tirets, 60 caractères max). En cas de doublon, ajouter `-2`, `-3`, etc.

## Workflows GitHub Actions

### `import.yml`
- Déclencheur : `issues: [opened]`.
- Condition : label `recette` **ET** `github.event.issue.user.login == github.repository_owner`. Sinon, n'importe qui pourrait ajouter des recettes sur un dépôt public.
- Passer le corps de l'issue au script par une **variable d'environnement** (`ISSUE_BODY`), jamais interpolé directement dans le shell (risque d'injection).
- Le script écrit `ok`, `slug`, `title` et `error` dans `$GITHUB_OUTPUT`.
- Si c'est réussi : commit + push, commentaire avec le lien de la page, puis fermeture de l'issue.
- Si ça échoue : commentaire avec l'erreur, et l'issue reste ouverte.
- Permissions : `contents: write`, `issues: write`.

### `deploy.yml`
- Déclencheurs : `push` sur main, `workflow_dispatch`, `workflow_call`.
- Étapes : build Python, puis `actions/upload-pages-artifact`, puis `actions/deploy-pages`.
- ⚠️ **Piège** : un push fait avec `GITHUB_TOKEN` **ne déclenche pas** d'autre workflow. `import.yml` doit donc appeler `deploy.yml` en `workflow_call` (job `deploy: needs: import`), et le checkout doit viser `ref: ${{ github.event.repository.default_branch }}` pour inclure le commit qu'on vient de faire.
- Permissions : `pages: write`, `id-token: write`.

### Formulaires d'issue
- `1-lien.yml` et `2-saisie-rapide.yml`, avec `labels: ["recette"]`.
- `config.yml` : `blank_issues_enabled: false`.
- Les intitulés des champs doivent correspondre exactement aux clés que lit le parseur (en minuscules).

## Front-end (iOS d'abord)
- **PWA** : `manifest.webmanifest`, `apple-touch-icon` 180 px, icône 512 px, `apple-mobile-web-app-capable`, `viewport-fit=cover` et marges `env(safe-area-inset-*)`.
- **Clair/sombre automatique** (`prefers-color-scheme`), `theme-color` pour les deux modes.
- Typo : `ui-serif` pour les titres (New York sur iOS), `system-ui` pour le texte.
- Liens relatifs (le site est servi sous `/<nom-du-repo>/`).
- Images en hotlink avec `referrerpolicy="no-referrer"` et `loading="lazy"`.

### Page d'accueil
- Recherche instantanée dans le titre, les ingrédients et les tags (attribut `data-search` en minuscules, filtrage en JS).
- Filtres par tag (puces cliquables).
- Grille de cartes : photo (ou initiale si pas de photo), titre, temps total, site source.
- Compteur de résultats et message « aucune recette ».

### Page recette (gabarit unique)
- Photo, titre, description.
- Temps de préparation, de cuisson et total (format `1 h 30`).
- **Portions −/+** qui recalculent les quantités au début de chaque ingrédient : entiers, décimales avec virgule, fractions `1/2`, fractions Unicode `½ ¼ ¾ ⅓`, nombres mixtes `1 1/2`, plages `2-3`. Garder le texte d'origine dans `data-orig`.
- Ingrédients **à cocher** (texte barré quand coché).
- Étape **courante surlignée** au toucher.
- Bouton **« Écran allumé »** avec la Screen Wake Lock API (Safari 16.4+). Le réactiver sur `visibilitychange`.
- Lien vers la source, auteur, date d'ajout, notes perso.
- Bouton **« + Ajouter »** dans l'en-tête, qui pointe vers `https://github.com/<repo>/issues/new/choose` (le repo vient de `GITHUB_REPOSITORY` au moment du build, et le bouton est caché en local).

## Tests à faire
1. Import hors ligne : option `--html-file` qui donne au script une page HTML locale contenant un JSON-LD Recipe.
2. Parseur de saisie rapide : puces, numéros, groupes `Sauce :`, `_No response_`, temps `1h30`, photo jointe.
3. Détection des doublons (même URL source).
4. `python scripts/build.py`, puis `python -m http.server -d site`, puis vérification du rendu mobile (390 px) en clair et en sombre.
5. Script de mise à l'échelle des portions : `½ tasse` ×2 → `1 tasse`, `1 1/2` ×2 → `3`, `2-3` ×2 → `4-6`.

## Mise en ligne
1. Créer le dépôt GitHub (public, ou privé avec GitHub Pro, inclus dans le Student Developer Pack).
2. Settings → Pages → Source : **GitHub Actions**.
3. Créer le label `recette`.
4. Pousser le code : `deploy.yml` publie le site sur `https://<user>.github.io/<repo>/`.
5. Sur iPhone/iPad : ouvrir le site dans Safari, puis Partager → **Sur l'écran d'accueil**.
6. Installer l'app GitHub pour remplir les formulaires (et joindre des photos).

## Améliorations possibles (plus tard)
- Raccourci iOS « Ajouter recette » dans la feuille de partage de Safari : il crée l'issue par l'API GitHub avec un token fine-grained limité à ce dépôt (Issues : lecture/écriture).
- Service worker pour consulter les recettes hors ligne.
- Import vidéo (yt-dlp, Whisper, LLM) si un jour l'option avec IA devient intéressante.
