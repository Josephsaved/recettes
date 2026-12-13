"""Ajoute les tags automatiques (déduits du titre) aux recettes déjà présentes.
Les tags existants sont gardés.

    py scripts/classer.py            tous les livres
    py scripts/classer.py foufou     un seul livre
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_recipe import DOSSIER_LIVRES, classer, fusionner_tags, livres_existants  # noqa: E402


def main() -> int:
    livres = sys.argv[1:] or livres_existants()
    for livre in livres:
        for f in sorted((DOSSIER_LIVRES / livre / "recettes").glob("*.json")):
            r = json.loads(f.read_text(encoding="utf-8-sig"))
            avant = r.get("tags") or []
            apres = fusionner_tags(avant, classer(r.get("titre")))
            if apres != avant:
                r["tags"] = apres
                f.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"{livre}/{f.stem} : {', '.join(apres)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
