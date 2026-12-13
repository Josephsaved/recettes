"""Ajoute une recette dans un livre : livres/<livre>/recettes/<slug>.json

Par lien :
    py scripts/import_recipe.py https://exemple.com/ma-recette
    py scripts/import_recipe.py https://exemple.com/ma-recette --livre foufou --tags "souper, rapide"
    py scripts/import_recipe.py https://exemple.com/x --html-file page.html      (test hors ligne)

Depuis une demande (page « Ajouter » ou formulaire GitHub) :
    py scripts/import_recipe.py --issue            (lit la variable ISSUE_BODY)
    py scripts/import_recipe.py --issue-file demande.md

La photo est réduite (1200 px max) et gardée dans livres/<livre>/images/<slug>.jpg.
Dans GitHub Actions, le script écrit ok, slug, title, livre et error dans $GITHUB_OUTPUT.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import unicodedata
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import requests

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_LIVRES = RACINE / "livres"

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
ENTETES = {"User-Agent": UA, "Accept-Language": "fr-CA,fr;q=0.9,en;q=0.7"}
IMAGE_MAX_PX = 1200
IMAGE_MAX_OCTETS = 20 * 1024 * 1024
PARAMS_PISTAGE = re.compile(r"^(utm_.*|fbclid|gclid|mc_[a-z]+|igshid|ref|_ga|si)$", re.I)
SANS_REPONSE = {"_no response_", "_aucune réponse_", "none", "-"}


class ErreurImport(Exception):
    """Erreur à afficher telle quelle à l'utilisateur."""


# ---------------------------------------------------------------------------
# Livres
# ---------------------------------------------------------------------------
def livres_existants() -> list[str]:
    if not DOSSIER_LIVRES.exists():
        return []
    return sorted(d.name for d in DOSSIER_LIVRES.iterdir() if (d / "livre.json").exists())


def choisir_livre(livre: str | None) -> Path:
    livres = livres_existants()
    if not livre:
        if len(livres) == 1:
            return DOSSIER_LIVRES / livres[0]
        raise ErreurImport(f"Précise le livre ({', '.join(livres) or 'aucun livre créé'}).")
    livre = livre.strip().lower()
    if livre not in livres:
        raise ErreurImport(f"Livre inconnu : « {livre} » (livres : {', '.join(livres) or 'aucun'}).")
    return DOSSIER_LIVRES / livre


# ---------------------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------------------
def normaliser_url(url: str | None) -> str:
    """Pour comparer deux liens : sans www, sans #, sans paramètres de pistage, sans / final."""
    if not url:
        return ""
    p = urlsplit(url.strip())
    hote = p.netloc.lower().removeprefix("www.")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if not PARAMS_PISTAGE.match(k)))
    chemin = p.path.rstrip("/") or "/"
    return urlunsplit(("https", hote, chemin, query, ""))


def nettoyer_url(url: str) -> str:
    """Retire les paramètres de pistage et le # pour l'URL enregistrée."""
    p = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not PARAMS_PISTAGE.match(k)])
    return urlunsplit((p.scheme, p.netloc, p.path, query, ""))


def slugifier(titre: str) -> str:
    s = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > 60:
        s = s[:60].rsplit("-", 1)[0] if "-" in s[:60] else s[:60]
    return s or "recette"


def slug_libre(livre: Path, base: str) -> str:
    slug, n = base, 2
    while (livre / "recettes" / f"{slug}.json").exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


def chercher_doublon(livre: Path, url: str) -> Path | None:
    cible = normaliser_url(url)
    for f in (livre / "recettes").glob("*.json"):
        try:
            if normaliser_url(json.loads(f.read_text(encoding="utf-8-sig")).get("source")) == cible:
                return f
        except (json.JSONDecodeError, OSError):
            continue
    return None


def entier(valeur) -> int | None:
    try:
        v = int(round(float(str(valeur).replace(",", "."))))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def lire_tags(texte: str | None) -> list[str]:
    if not texte:
        return []
    vus, tags = set(), []
    for t in re.split(r"[,;\n#]+", texte):
        t = t.strip().lower()
        if t and t not in vus:
            vus.add(t)
            tags.append(t)
    return tags


# ---------------------------------------------------------------------------
# Classement automatique (tags)
# ---------------------------------------------------------------------------
def _simple(texte: str) -> str:
    """Minuscules, sans accents, œ → oe."""
    texte = texte.lower().replace("œ", "oe").replace("æ", "ae")
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()


# Catégorie fournie par le site (schema.org recipeCategory) → tag
CATEGORIES_SITE = {
    "dessert": "dessert", "desserts": "dessert", "patisserie": "dessert", "patisseries": "dessert",
    "biscuits": "dessert", "gateaux": "dessert", "cakes": "dessert", "cookies": "dessert", "pies": "dessert",
    "plat principal": "plat principal", "plats principaux": "plat principal", "main dish": "plat principal",
    "main course": "plat principal", "main": "plat principal", "dinner": "plat principal", "souper": "plat principal",
    "entree": "entrée", "entrees": "entrée", "appetizer": "entrée", "appetizers": "entrée", "hors d'oeuvre": "entrée",
    "starter": "entrée", "bouchees": "entrée",
    "accompagnement": "accompagnement", "accompagnements": "accompagnement", "side dish": "accompagnement",
    "side": "accompagnement", "sides": "accompagnement",
    "soupe": "soupe", "soupes": "soupe", "soup": "soupe", "soups": "soupe", "potages": "soupe",
    "salade": "salade", "salades": "salade", "salad": "salade", "salads": "salade",
    "dejeuner": "déjeuner", "dejeuners": "déjeuner", "brunch": "déjeuner", "breakfast": "déjeuner",
    "dejeuners et brunchs": "déjeuner", "dejeuners-brunch": "déjeuner",
    "boisson": "boisson", "boissons": "boisson", "drink": "boisson", "drinks": "boisson", "cocktails": "boisson",
    "collation": "collation", "collations": "collation", "snack": "collation", "snacks": "collation",
    "pain": "pain", "pains": "pain", "bread": "pain", "breads": "pain",
    "sauce": "sauce", "sauces": "sauce", "condiments": "sauce",
}

# Mots du titre → tag (quand le site ne donne rien, ou en plus)
MOTS_TITRE = [
    ("dessert", r"gateaux?|tartes?|brownies?|biscuits?|cookies?|muffins?|pouding|poudings|mousse|carres?|"
                r"sucre a la creme|cupcakes?|cheesecakes?|fudge|cakes?|pies?|crumble|croustade|beignes?|"
                r"donuts?|macarons?|tiramisu|creme brulee|blondies?|sablees?|dessert"),
    ("soupe", r"soupes?|potages?|veloutes?|chaudrees?|soups?|chowder|bouillon|ramen|pho|minestrone"),
    ("salade", r"salades?|salads?|taboule|coleslaw"),
    ("pâtes", r"pates|spaghettis?|lasagnes?|macaronis?|penne|linguines?|fettuccines?|pasta|raviolis?|"
              r"gnocchis?|tortellinis?|rigatonis?|orzo|nouilles|noodles"),
    ("poulet", r"poulets?|chicken|volailles?|dindes?|turkey"),
    ("bœuf", r"boeuf|beef|steaks?|burgers?|hamburgers?|bavette|surlonge|pate chinois|chili"),
    ("porc", r"porc|pork|jambon|ham|bacon|cotelettes?|filet mignon de porc|saucisses?|sausages?"),
    ("poisson", r"poissons?|saumon|salmon|truite|morue|thon|tuna|fish|tilapia|aiglefin|flétan|fletan|sole"),
    ("fruits de mer", r"crevettes?|shrimps?|homard|lobster|petoncles?|moules|mussels|crabe|crab|calmars?"),
    ("déjeuner", r"crepes?|gaufres?|pancakes?|omelettes?|waffles?|pain dore|french toast|gruau|oatmeal|granola"),
    ("pain", r"pains?|bread|brioches?|focaccia|bagels?|baguettes?"),
    ("chocolat", r"chocolats?|chocolate|brownies?|cacao"),
    ("érable", r"erable|maple"),
]


def classer(titre: str | None, categorie=None, cuisine=None, mots_cles=None) -> list[str]:
    """Tags tirés de la catégorie du site, de la cuisine, de mots-clés courts et du titre."""
    tags: list[str] = []

    def ajouter(t):
        if t and t not in tags:
            tags.append(t)

    def morceaux(valeur):
        if not valeur:
            return []
        if isinstance(valeur, str):
            valeur = re.split(r"[,;/|]", valeur)
        return [v.strip() for v in valeur if isinstance(v, str) and v.strip()]

    for c in morceaux(categorie):
        cle = _simple(c)
        if cle in CATEGORIES_SITE:
            ajouter(CATEGORIES_SITE[cle])
        elif len(cle.split()) <= 3 and not re.search(r"recette|recipe", cle):
            ajouter(c.strip().lower())
    for c in morceaux(cuisine):
        cle = _simple(c)
        if len(cle.split()) <= 2 and cle not in {"american", "americaine", "canadian"}:
            ajouter(c.strip().lower())
    for c in morceaux(mots_cles):
        cle = _simple(c)
        if cle in CATEGORIES_SITE:
            ajouter(CATEGORIES_SITE[cle])
    titre_simple = _simple(titre or "")
    for tag, motif in MOTS_TITRE:
        if re.search(rf"\b(?:{motif})\b", titre_simple):
            ajouter(tag)
    return tags[:5]


def fusionner_tags(*listes) -> list[str]:
    tags: list[str] = []
    vus: set[str] = set()
    for liste in listes:
        for t in liste or []:
            cle = _simple(t)
            if t and cle not in vus:
                vus.add(cle)
                tags.append(t)
    return tags


def enregistrer(livre: Path, recette: dict, slug: str) -> Path:
    (livre / "recettes").mkdir(parents=True, exist_ok=True)
    chemin = livre / "recettes" / f"{slug}.json"
    chemin.write_text(json.dumps(recette, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return chemin


# ---------------------------------------------------------------------------
# Photos
# ---------------------------------------------------------------------------
def enregistrer_image(donnees: bytes, livre: Path, slug: str) -> str:
    from PIL import Image, ImageOps

    img = Image.open(io.BytesIO(donnees))
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        fond = Image.new("RGB", img.size, (255, 255, 255))
        img = img.convert("RGBA")
        fond.paste(img, mask=img.getchannel("A"))
        img = fond
    img.thumbnail((IMAGE_MAX_PX, IMAGE_MAX_PX), Image.LANCZOS)
    (livre / "images").mkdir(parents=True, exist_ok=True)
    img.save(livre / "images" / f"{slug}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
    return f"images/{slug}.jpg"


def telecharger_image(url_image: str | None, livre: Path, slug: str, referer: str | None = None) -> str | None:
    """Télécharge et réduit la photo. Retourne « images/<slug>.jpg », ou l'URL
    d'origine si le téléchargement échoue (affichage en lien direct)."""
    if not url_image or not url_image.startswith(("http://", "https://")):
        return None
    try:
        entetes = dict(ENTETES, Accept="image/avif,image/webp,image/*,*/*;q=0.8")
        if referer:
            entetes["Referer"] = referer
        hote = urlsplit(url_image).netloc.lower()
        if os.environ.get("GITHUB_TOKEN") and (hote == "github.com" or hote.endswith(".githubusercontent.com")):
            entetes["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
        rep = requests.get(url_image, headers=entetes, timeout=30, stream=True)
        rep.raise_for_status()
        donnees = rep.raw.read(IMAGE_MAX_OCTETS + 1, decode_content=True)
        if len(donnees) > IMAGE_MAX_OCTETS:
            raise ValueError("image trop lourde")
        return enregistrer_image(donnees, livre, slug)
    except Exception as e:  # noqa: BLE001 — une photo ratée ne doit pas bloquer l'import
        print(f"Avertissement : photo non téléchargée ({e}). Lien direct conservé.", file=sys.stderr)
        return url_image


def photo_envoyee(chemin: str, livre: Path, slug: str) -> str | None:
    """Photo envoyée par la page « Ajouter » dans livres/<livre>/images/_envoi/ :
    on la convertit en images/<slug>.jpg puis on efface l'envoi."""
    fichier = (RACINE / chemin).resolve()
    dossier_envoi = (livre / "images" / "_envoi").resolve()
    if fichier.parent != dossier_envoi or not fichier.is_file():
        print(f"Avertissement : photo envoyée introuvable ({chemin}).", file=sys.stderr)
        return None
    try:
        image = enregistrer_image(fichier.read_bytes(), livre, slug)
    except Exception as e:  # noqa: BLE001
        print(f"Avertissement : photo envoyée illisible ({e}).", file=sys.stderr)
        image = None
    fichier.unlink()
    return image


# ---------------------------------------------------------------------------
# Import par lien
# ---------------------------------------------------------------------------
def _champ(scraper, nom):
    """Lit un champ sans planter si le site ne le fournit pas."""
    try:
        v = getattr(scraper, nom)()
    except Exception:  # noqa: BLE001
        return None
    if isinstance(v, str):
        v = v.strip()
    return v or None


def _rendement_fr(texte: str | None) -> str | None:
    if not texte:
        return None
    for en, fr in [(r"servings?", "portions"), (r"items?", "unités"), (r"dozen", "douzaine")]:
        texte = re.sub(rf"\b{en}\b", fr, texte, flags=re.I)
    return re.sub(r"\b1 portions\b", "1 portion", texte)


def importer_lien(livre: Path, url: str, html: str | None = None, tags: list[str] | None = None,
                  notes: str | None = None) -> tuple[str, dict]:
    from recipe_scrapers import scrape_html

    url = url.strip()
    if not re.match(r"^https?://\S+$", url):
        raise ErreurImport(f"Ce n'est pas un lien valide : « {url} ».")

    doublon = chercher_doublon(livre, url)
    if doublon:
        raise ErreurImport(f"Cette recette est déjà dans le livre ({doublon.stem}).")

    if html is None:
        try:
            rep = requests.get(url, headers=dict(ENTETES, Accept="text/html,*/*"), timeout=30)
            rep.raise_for_status()
        except requests.RequestException as e:
            raise ErreurImport(f"Impossible d'ouvrir la page : {e}") from e
        if not rep.encoding or rep.encoding.lower() == "iso-8859-1":
            rep.encoding = rep.apparent_encoding
        html = rep.text
        if normaliser_url(rep.url) != normaliser_url(url):
            url = rep.url
            if chercher_doublon(livre, url):
                raise ErreurImport("Cette recette est déjà dans le livre.")

    try:
        s = scrape_html(html, org_url=url, supported_only=False)
    except Exception as e:  # noqa: BLE001
        raise ErreurImport("Aucune recette lisible sur cette page. Utilise plutôt la saisie rapide.") from e

    titre = _champ(s, "title")
    ingredients = []
    for g in _champ(s, "ingredient_groups") or []:
        items = [i.strip() for i in (getattr(g, "ingredients", None) or []) if i and i.strip()]
        if items:
            ingredients.append({"groupe": (getattr(g, "purpose", None) or None), "items": items})
    if not ingredients:
        items = [i.strip() for i in (_champ(s, "ingredients") or []) if i and i.strip()]
        if items:
            ingredients = [{"groupe": None, "items": items}]
    etapes = [e.strip() for e in (_champ(s, "instructions_list") or []) if e and e.strip()]

    manque = [m for m, v in [("titre", titre), ("ingrédients", ingredients), ("étapes", etapes)] if not v]
    if manque:
        raise ErreurImport(f"Recette incomplète sur cette page (manque : {', '.join(manque)}). "
                           "Utilise plutôt la saisie rapide.")

    rendement = _rendement_fr(_champ(s, "yields"))
    nombre = re.search(r"\d+", rendement or "")
    prep, cuisson, total = entier(_champ(s, "prep_time")), entier(_champ(s, "cook_time")), entier(_champ(s, "total_time"))
    if not total and (prep or cuisson):
        total = (prep or 0) + (cuisson or 0)

    image = _champ(s, "image")
    if isinstance(image, list):
        image = image[0] if image else None
    if image:
        image = urljoin(url, image)

    url = nettoyer_url(url)
    slug = slug_libre(livre, slugifier(titre))
    recette = {
        "titre": titre,
        "source": url,
        "site": urlsplit(url).netloc.lower().removeprefix("www."),
        "auteur": _champ(s, "author"),
        "image": telecharger_image(image, livre, slug, referer=url),
        "description": _champ(s, "description"),
        "portions": entier(nombre.group()) if nombre else None,
        "rendement": rendement,
        "temps": {"prep": prep, "cuisson": cuisson, "total": total},
        "ingredients": ingredients,
        "etapes": etapes,
        "tags": fusionner_tags(tags, classer(titre, _champ(s, "category"), _champ(s, "cuisine"),
                                             _champ(s, "keywords"))),
        "notes": notes or None,
        "manuel": False,
        "ajoute_le": date.today().isoformat(),
    }
    enregistrer(livre, recette, slug)
    return slug, recette


# ---------------------------------------------------------------------------
# Saisie rapide (corps de demande)
# ---------------------------------------------------------------------------
def cle_section(intitule: str) -> str:
    """« Préparation (min) » → « preparation »."""
    s = re.sub(r"\(.*?\)", "", intitule)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


def lire_sections(corps: str) -> dict[str, str]:
    """Découpe un corps « ### intitulé\\n\\nvaleur » (formulaire GitHub) en dictionnaire."""
    sections, cle, lignes = {}, None, []
    for ligne in (corps or "").replace("\r\n", "\n").split("\n"):
        m = re.match(r"^#{2,4}\s+(.+?)\s*$", ligne)
        if m:
            if cle is not None:
                sections[cle] = "\n".join(lignes).strip()
            cle, lignes = cle_section(m.group(1)), []
        elif cle is not None:
            lignes.append(ligne)
    if cle is not None:
        sections[cle] = "\n".join(lignes).strip()
    return {k: ("" if v.strip().lower() in SANS_REPONSE else v) for k, v in sections.items()}


PUCE = re.compile(r"^\s*(?:[-*+•·–—]\s*|\d{1,2}\s*[.)]\s+|\[[ xX]?\]\s*|étape\s*\d+\s*[:.)-]?\s*)", re.I)


def nettoyer_ligne(ligne: str) -> str:
    ligne = ligne.strip()
    precedente = None
    while ligne and ligne != precedente:  # « - [ ] 1. … » : on retire tout
        precedente = ligne
        ligne = PUCE.sub("", ligne, count=1).strip()
    return ligne[:1].upper() + ligne[1:]


def lire_ingredients(texte: str) -> list[dict]:
    groupes = [{"groupe": None, "items": []}]
    for brute in texte.split("\n"):
        ligne = nettoyer_ligne(brute)
        if not ligne:
            continue
        if ligne.endswith(":"):
            groupes.append({"groupe": ligne.rstrip(": ").strip(), "items": []})
        else:
            groupes[-1]["items"].append(ligne)
    return [g for g in groupes if g["items"]]


def lire_etapes(texte: str) -> list[str]:
    return [l for l in (nettoyer_ligne(b) for b in texte.split("\n")) if l]


def lire_temps(texte: str | None) -> int | None:
    """15 → 15 ; 1h30 / 1 h 30 → 90 ; 2h → 120 ; 45 min → 45 ; 1:30 → 90."""
    if not texte:
        return None
    t = texte.strip().lower().replace(",", ".")
    m = re.fullmatch(r"(\d+)\s*(?:h|heures?|:)\s*(\d+)?\s*(?:min(?:utes?)?)?", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2) or 0) or None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:min(?:utes?)?|m)?", t)
    if m:
        return round(float(m.group(1))) or None
    return None


def lire_photo(texte: str | None) -> str | None:
    """Chemin envoyé par la page « Ajouter », ou URL d'une image jointe sur GitHub."""
    if not texte:
        return None
    texte = texte.strip()
    if re.fullmatch(r"livres/[a-z0-9-]+/images/_envoi/[\w.-]+", texte):
        return texte
    for motif in (r"!\[[^\]]*\]\((\S+?)\)", r"<img[^>]*\bsrc=[\"']([^\"']+)[\"']", r"(https?://\S+)"):
        m = re.search(motif, texte, re.I)
        if m:
            return m.group(1)
    return None


def premier_lien(texte: str | None) -> str | None:
    m = re.search(r"https?://[^\s<>()\"']+", texte or "")
    return m.group(0).rstrip(".,;") if m else None


def importer_saisie(livre: Path, s: dict[str, str]) -> tuple[str, dict]:
    titre = nettoyer_ligne(s.get("titre", ""))
    ingredients = lire_ingredients(s.get("ingredients", ""))
    etapes = lire_etapes(s.get("etapes", ""))
    manque = [m for m, v in [("titre", titre), ("ingrédients", ingredients), ("étapes", etapes)] if not v]
    if manque:
        raise ErreurImport(f"Il manque : {', '.join(manque)}.")

    prep, cuisson = lire_temps(s.get("preparation")), lire_temps(s.get("cuisson"))
    portions = entier(re.search(r"\d+", s.get("portions", "")).group()) if re.search(r"\d+", s.get("portions", "")) else None
    source = premier_lien(s.get("source"))
    slug = slug_libre(livre, slugifier(titre))

    photo = lire_photo(s.get("photo"))
    if photo and photo.startswith("livres/"):
        image = photo_envoyee(photo, livre, slug)
    else:
        image = telecharger_image(photo, livre, slug)

    recette = {
        "titre": titre,
        "source": nettoyer_url(source) if source else None,
        "site": urlsplit(source).netloc.lower().removeprefix("www.") if source else None,
        "auteur": None,
        "image": image,
        "description": None,
        "portions": portions,
        "rendement": f"{portions} portion{'s' if portions > 1 else ''}" if portions else None,
        "temps": {"prep": prep, "cuisson": cuisson,
                  "total": (prep or 0) + (cuisson or 0) if (prep or cuisson) else None},
        "ingredients": ingredients,
        "etapes": etapes,
        "tags": fusionner_tags(lire_tags(s.get("tags")), classer(titre)),
        "notes": s.get("notes") or None,
        "manuel": True,
        "ajoute_le": date.today().isoformat(),
    }
    enregistrer(livre, recette, slug)
    return slug, recette


def importer_demande(corps: str) -> tuple[Path, str, dict]:
    """Corps d'une demande : saisie rapide si « ingrédients » et « étapes » sont remplis, sinon lien."""
    s = lire_sections(corps)
    livre = choisir_livre(s.get("livre"))
    if s.get("ingredients") and s.get("etapes"):
        slug, r = importer_saisie(livre, s)
    else:
        lien = premier_lien(s.get("lien")) or premier_lien(corps)
        if not lien:
            raise ErreurImport("Aucun lien trouvé. Colle le lien de la recette, ou remplis les ingrédients et les étapes.")
        slug, r = importer_lien(livre, lien, tags=lire_tags(s.get("tags")), notes=s.get("notes") or None)
    return livre, slug, r


# ---------------------------------------------------------------------------
# Sorties pour GitHub Actions
# ---------------------------------------------------------------------------
def ecrire_sorties(**valeurs) -> None:
    fichier = os.environ.get("GITHUB_OUTPUT")
    if not fichier:
        return
    with open(fichier, "a", encoding="utf-8") as f:
        for cle, val in valeurs.items():
            val = "" if val is None else str(val)
            delim = f"FIN_{uuid.uuid4().hex}"
            f.write(f"{cle}<<{delim}\n{val}\n{delim}\n")


def main() -> int:
    p = argparse.ArgumentParser(description="Ajoute une recette dans un livre.")
    p.add_argument("url", nargs="?", help="lien de la page de recette")
    p.add_argument("--livre", help="identifiant du livre (ex. foufou) ; facultatif s'il n'y en a qu'un")
    p.add_argument("--html-file", help="lire la page depuis un fichier local (test hors ligne)")
    p.add_argument("--tags", help="tags séparés par des virgules")
    p.add_argument("--notes", help="notes perso")
    p.add_argument("--issue", action="store_true", help="lire la demande dans la variable ISSUE_BODY")
    p.add_argument("--issue-file", help="lire la demande dans un fichier")
    a = p.parse_args()

    try:
        if a.issue or a.issue_file:
            corps = Path(a.issue_file).read_text(encoding="utf-8-sig") if a.issue_file else os.environ.get("ISSUE_BODY", "")
            livre, slug, r = importer_demande(corps)
        elif a.url:
            livre = choisir_livre(a.livre)
            html = Path(a.html_file).read_text(encoding="utf-8") if a.html_file else None
            slug, r = importer_lien(livre, a.url, html=html, tags=lire_tags(a.tags), notes=a.notes)
        else:
            p.error("donne un lien, ou --issue")
    except ErreurImport as e:
        print(f"Erreur : {e}", file=sys.stderr)
        ecrire_sorties(ok="false", slug="", title="", livre="", error=str(e))
        return 1

    print(f"Recette ajoutée dans « {livre.name} » : {r['titre']} → {livre.name}/recettes/{slug}.json"
          + (f" (photo : {r['image']})" if r["image"] else " (sans photo)"))
    ecrire_sorties(ok="true", slug=slug, title=r["titre"], livre=livre.name, error="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
