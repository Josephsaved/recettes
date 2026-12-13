"""Crée un nouveau livre de recettes.

    py scripts/nouveau_livre.py "Marie"
    py scripts/nouveau_livre.py "Grand-maman Lise" --titre "Les recettes de grand-maman"

Le livre sera en ligne à l'adresse  https://<compte>.github.io/<depot>/<identifiant>/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_recipe import DOSSIER_LIVRES, slugifier  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description="Crée un nouveau livre de recettes.")
    p.add_argument("nom", help="nom affiché (ex. Marie)")
    p.add_argument("--titre", help="titre du livre (défaut : « Les recettes de <nom> »)")
    p.add_argument("--id", help="identifiant dans l'adresse (défaut : tiré du nom)")
    a = p.parse_args()

    nom = a.nom.strip()
    ident = slugifier(a.id or nom)
    dossier = DOSSIER_LIVRES / ident
    if dossier.exists():
        print(f"Le livre « {ident} » existe déjà.", file=sys.stderr)
        return 1

    (dossier / "recettes").mkdir(parents=True)
    (dossier / "images").mkdir()
    (dossier / "recettes" / ".gitkeep").write_text("", encoding="utf-8")
    (dossier / "images" / ".gitkeep").write_text("", encoding="utf-8")
    info = {"nom": nom, "titre": a.titre or f"Les recettes de {nom}"}
    (dossier / "livre.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Livre créé : livres/{ident}/  (« {info['titre']} »)")
    print(f"Adresse une fois publié : https://<compte>.github.io/<depot>/{ident}/")
    print("Publie-le (commit + push), puis donne l'adresse et la clé d'accès à la personne.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
