"""Génère le site statique à partir des livres de recettes.

    py scripts/build.py            → site/
    py scripts/build.py --out dist

Structure lue :
    livres/<id>/livre.json          {"nom": "Foufou", "titre": "Les recettes de Foufou"}
    livres/<id>/recettes/*.json     une recette par fichier
    livres/<id>/images/*.jpg        photos gardées à l'import

Structure produite :
    site/index.html                 liste des livres
    site/<id>/index.html            accueil du livre
    site/<id>/recettes/<slug>.html  une page par recette
    site/<id>/ajouter.html          ajout depuis le téléphone
    site/<id>/images/, site/static/

Le dépôt GitHub (pour la page « Ajouter ») vient de GITHUB_REPOSITORY.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import unicodedata
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_LIVRES = RACINE / "livres"
DOSSIER_TEMPLATES = RACINE / "templates"
DOSSIER_STATIC = RACINE / "static"

# Catégories de la page d'accueil d'un livre, dans l'ordre d'affichage :
# (tag qui place une recette dans la catégorie, nom affiché, adresse)
CATEGORIES = [
    ("déjeuner", "Déjeuners", "dejeuners"),
    ("entrée", "Entrées", "entrees"),
    ("soupe", "Soupes", "soupes"),
    ("salade", "Salades", "salades"),
    ("plat principal", "Plats principaux", "plats-principaux"),
    ("pâtes", "Pâtes", "pates"),
    ("poulet", "Poulet", "poulet"),
    ("bœuf", "Bœuf", "boeuf"),
    ("porc", "Porc", "porc"),
    ("poisson", "Poissons", "poissons"),
    ("fruits de mer", "Fruits de mer", "fruits-de-mer"),
    ("accompagnement", "Accompagnements", "accompagnements"),
    ("pain", "Pains", "pains"),
    ("sauce", "Sauces", "sauces"),
    ("dessert", "Desserts", "desserts"),
    ("boisson", "Boissons", "boissons"),
    ("collation", "Collations", "collations"),
]
AUTRES = (None, "Autres", "autres")

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def lire_json(chemin: Path):
    try:
        return json.loads(chemin.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        sys.exit(f"Erreur JSON dans {chemin.relative_to(RACINE)} : {e}")


def duree(minutes) -> str:
    """45 → « 45 min », 90 → « 1 h 30 », 120 → « 2 h »."""
    if minutes in (None, ""):
        return ""
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        return ""
    if minutes < 60:
        return f"{minutes} min"
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


def date_fr(valeur) -> str:
    """'2026-12-13' → « 13 décembre 2026 »."""
    if not valeur:
        return ""
    try:
        d = date.fromisoformat(str(valeur))
    except ValueError:
        return str(valeur)
    jour = "1er" if d.day == 1 else str(d.day)
    return f"{jour} {MOIS[d.month - 1]} {d.year}"


def chemin_image(image, base: str) -> str:
    """Photo gardée dans le livre (images/…) → chemin relatif ; sinon lien direct."""
    if not image:
        return ""
    return image if image.startswith(("http://", "https://")) else base + image


def sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte)
                   if unicodedata.category(c) != "Mn")


def charger_recettes(dossier: Path) -> list[dict]:
    recettes = []
    for fichier in sorted(dossier.glob("*.json")):
        r = lire_json(fichier)
        r["slug"] = fichier.stem
        r["temps"] = r.get("temps") or {}
        t = r["temps"]
        if not t.get("total") and (t.get("prep") or t.get("cuisson")):
            t["total"] = (t.get("prep") or 0) + (t.get("cuisson") or 0)
        r["tags"] = r.get("tags") or []
        r["ingredients"] = r.get("ingredients") or []
        r["etapes"] = r.get("etapes") or []
        # Texte de recherche : titre + ingrédients + tags, minuscules, sans accents
        morceaux = [r.get("titre") or ""] + r["tags"]
        for g in r["ingredients"]:
            morceaux += [g.get("groupe") or ""] + list(g.get("items") or [])
        r["recherche"] = sans_accents(" ".join(morceaux).lower())
        recettes.append(r)
    # Ordre alphabétique (sans tenir compte des accents ni des majuscules)
    recettes.sort(key=lambda r: sans_accents((r.get("titre") or "").lower()))
    for r in recettes:
        tags = {sans_accents(t.lower()) for t in r["tags"]}
        r["categories"] = [c for c in CATEGORIES if sans_accents(c[0]) in tags] or [AUTRES]
    return recettes


def grouper(recettes: list[dict]) -> list[dict]:
    """Catégories non vides, dans l'ordre de CATEGORIES, « Autres » à la fin."""
    groupes = []
    for cat in CATEGORIES + [AUTRES]:
        liste = [r for r in recettes if cat in r["categories"]]
        if liste:
            groupes.append({
                "nom": cat[1], "slug": cat[2], "recettes": liste,
                "couverture": next((r["image"] for r in liste if r.get("image")), None),
            })
    return groupes


def charger_livres() -> list[dict]:
    livres = []
    if DOSSIER_LIVRES.exists():
        for d in sorted(DOSSIER_LIVRES.iterdir()):
            if not (d / "livre.json").exists():
                continue
            livre = lire_json(d / "livre.json")
            livre["id"] = d.name
            livre.setdefault("nom", d.name.capitalize())
            livre.setdefault("titre", f"Les recettes de {livre['nom']}")
            livre["dossier"] = d
            livre["recettes"] = charger_recettes(d / "recettes")
            livre["couverture"] = next((r["image"] for r in livre["recettes"] if r.get("image")), None)
            livres.append(livre)
    return livres


def manifest_livre(livre: dict) -> str:
    return json.dumps({
        "name": livre["titre"],
        "short_name": livre["nom"],
        "lang": "fr",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#f6f1f0",
        "theme_color": "#f6f1f0",
        "icons": [
            {"src": "../static/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"},
            {"src": "../static/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }, ensure_ascii=False, indent=2)


def construire(sortie: Path) -> None:
    env = Environment(
        loader=FileSystemLoader(DOSSIER_TEMPLATES),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["duree"] = duree
    env.filters["date_fr"] = date_fr
    env.filters["chemin_image"] = chemin_image

    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    livres = charger_livres()
    # Version des fichiers statiques : change dès qu'un fichier change (contourne le cache)
    empreinte = hashlib.sha1()
    for f in sorted(DOSSIER_STATIC.rglob("*")):
        if f.is_file():
            empreinte.update(f.name.encode() + f.read_bytes())
    env.globals["v"] = empreinte.hexdigest()[:8]

    if sortie.exists():
        shutil.rmtree(sortie)
    sortie.mkdir(parents=True)
    shutil.copytree(DOSSIER_STATIC, sortie / "static")

    # Page d'accueil : la liste des livres
    page = env.get_template("accueil.html").render(racine="", livres=livres, livre=None)
    (sortie / "index.html").write_text(page, encoding="utf-8")

    gabarit_recette = env.get_template("recipe.html")
    total = 0
    for livre in livres:
        out = sortie / livre["id"]
        (out / "recettes").mkdir(parents=True)
        if (livre["dossier"] / "images").exists():
            shutil.copytree(livre["dossier"] / "images", out / "images",
                            ignore=shutil.ignore_patterns("_envoi"))
        (out / "manifest.webmanifest").write_text(manifest_livre(livre), encoding="utf-8")

        recettes = livre["recettes"]
        categories = grouper(recettes)
        commun = {"livre": livre, "repo": repo}

        # Accueil du livre : les catégories (+ recherche dans toutes les recettes)
        page = env.get_template("index.html").render(
            racine="../", base="", recettes=recettes, categories=categories, **commun)
        (out / "index.html").write_text(page, encoding="utf-8")

        # Une page par catégorie : recettes en ordre alphabétique
        (out / "categories").mkdir()
        noms_categories = {sans_accents(c[0]) for c in CATEGORIES}
        for cat in categories:
            tags = sorted({t for r in cat["recettes"] for t in r["tags"]
                           if sans_accents(t.lower()) not in noms_categories},
                          key=lambda t: sans_accents(t.lower()))
            page = env.get_template("categorie.html").render(
                racine="../../", base="../", cat=cat, recettes=cat["recettes"], tags=tags, **commun)
            (out / "categories" / f"{cat['slug']}.html").write_text(page, encoding="utf-8")

        page = env.get_template("ajouter.html").render(racine="../", base="", **commun)
        (out / "ajouter.html").write_text(page, encoding="utf-8")

        for r in recettes:
            page = gabarit_recette.render(racine="../../", base="../", r=r, **commun)
            (out / "recettes" / f"{r['slug']}.html").write_text(page, encoding="utf-8")
        total += len(recettes)

    # Pas de traitement Jekyll sur GitHub Pages
    (sortie / ".nojekyll").write_text("", encoding="utf-8")
    print(f"{len(livres)} livre(s), {total} recette(s) générée(s) dans {sortie}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=str(RACINE / "site"), help="dossier de sortie")
    construire(Path(p.parse_args().out))


if __name__ == "__main__":
    main()
