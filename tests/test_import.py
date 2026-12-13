"""Tests du script d'import (hors ligne).

    py -m unittest discover -s tests -v
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "scripts"))
import import_recipe as imp  # noqa: E402


class AvecLivreTemporaire(unittest.TestCase):
    """Chaque test travaille dans un dépôt temporaire avec un livre « test »."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._racine, self._livres = imp.RACINE, imp.DOSSIER_LIVRES
        imp.RACINE, imp.DOSSIER_LIVRES = self.tmp, self.tmp / "livres"
        self.livre = imp.DOSSIER_LIVRES / "test"
        (self.livre / "recettes").mkdir(parents=True)
        (self.livre / "livre.json").write_text('{"nom": "Test"}', encoding="utf-8")

    def tearDown(self):
        imp.RACINE, imp.DOSSIER_LIVRES = self._racine, self._livres
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lire(self, slug):
        return json.loads((self.livre / "recettes" / f"{slug}.json").read_text(encoding="utf-8"))


def corps(**champs):
    return "\n".join(f"### {k}\n\n{v}\n" for k, v in champs.items())


class TestParseur(unittest.TestCase):
    def test_puces_et_numeros(self):
        texte = "- 400 g de pâtes\n* sel\n• poivre\n1. huile\n2) ail\n[ ] basilic\n- [x] 1. citron\n\n"
        self.assertEqual(imp.lire_etapes(texte),
                         ["400 g de pâtes", "Sel", "Poivre", "Huile", "Ail", "Basilic", "Citron"])

    def test_fractions_et_decimales_intactes(self):
        self.assertEqual(imp.nettoyer_ligne("1/2 tasse de lait"), "1/2 tasse de lait")
        self.assertEqual(imp.nettoyer_ligne("1.5 kg de bœuf"), "1.5 kg de bœuf")
        self.assertEqual(imp.nettoyer_ligne("- 2 œufs"), "2 œufs")

    def test_groupes(self):
        g = imp.lire_ingredients("400 g de pâtes\nSauce :\n- 250 ml de crème\n- parmesan\nGarniture:\nbasilic")
        self.assertEqual(g, [
            {"groupe": None, "items": ["400 g de pâtes"]},
            {"groupe": "Sauce", "items": ["250 ml de crème", "Parmesan"]},
            {"groupe": "Garniture", "items": ["Basilic"]},
        ])

    def test_groupe_en_premier(self):
        g = imp.lire_ingredients("Pâte :\nfarine")
        self.assertEqual(g, [{"groupe": "Pâte", "items": ["Farine"]}])

    def test_temps(self):
        cas = {"15": 15, "1h30": 90, "1 h 30": 90, "2h": 120, "45 min": 45, "45 minutes": 45,
               "1h30min": 90, "1:30": 90, "": None, None: None, "environ": None}
        for texte, attendu in cas.items():
            self.assertEqual(imp.lire_temps(texte), attendu, texte)

    def test_photo(self):
        self.assertEqual(imp.lire_photo("![IMG_1234](https://github.com/user-attachments/assets/abc)"),
                         "https://github.com/user-attachments/assets/abc")
        self.assertEqual(imp.lire_photo('<img width="300" alt="x" src="https://ex.com/a.jpg">'), "https://ex.com/a.jpg")
        self.assertEqual(imp.lire_photo("livres/foufou/images/_envoi/123-abc.jpg"),
                         "livres/foufou/images/_envoi/123-abc.jpg")
        self.assertIsNone(imp.lire_photo(""))

    def test_sections_et_no_response(self):
        s = imp.lire_sections(corps(**{"Titre": "Tarte", "Préparation (min)": "20",
                                       "Ingrédients": "farine", "Notes": "_No response_"}))
        self.assertEqual(s["titre"], "Tarte")
        self.assertEqual(s["preparation"], "20")
        self.assertEqual(s["ingredients"], "farine")
        self.assertEqual(s["notes"], "")

    def test_slug(self):
        self.assertEqual(imp.slugifier("Pâtes au pesto & citron !"), "pates-au-pesto-citron")
        self.assertLessEqual(len(imp.slugifier("mot " * 40)), 60)
        self.assertEqual(imp.slugifier("!!!"), "recette")

    def test_normaliser_url(self):
        a = imp.normaliser_url("https://www.ex.com/recette/?utm_source=fb&id=3#avis")
        b = imp.normaliser_url("http://ex.com/recette?id=3")
        self.assertEqual(a, b)


class TestClassement(unittest.TestCase):
    def test_categorie_du_site(self):
        self.assertEqual(imp.classer("Brownies moelleux", "Desserts",
                                     None, ["recette de brownies", "dessert au chocolat"]),
                         ["dessert", "chocolat"])
        tags = imp.classer("Chicken Pot Pie", "Main Dish")
        self.assertEqual(tags[0], "plat principal")
        self.assertIn("poulet", tags)

    def test_deduit_du_titre(self):
        self.assertEqual(imp.classer("Best Chocolate Chip Cookies"), ["dessert", "chocolat"])
        self.assertEqual(imp.classer("Soupe aux pois"), ["soupe"])
        self.assertEqual(imp.classer("Spaghetti bolognaise"), ["pâtes"])
        self.assertEqual(imp.classer("Pâté chinois"), ["bœuf"])
        self.assertEqual(imp.classer("Saumon à l'érable"), ["poisson", "érable"])
        self.assertEqual(imp.classer("Ma recette mystère"), [])

    def test_fusion(self):
        self.assertEqual(imp.fusionner_tags(["Dessert", "famille"], ["dessert", "chocolat"]),
                         ["Dessert", "famille", "chocolat"])


class TestSaisie(AvecLivreTemporaire):
    def test_saisie_complete(self):
        livre, slug, r = imp.importer_demande(corps(**{
            "Titre": "tarte au sucre", "Livre": "_No response_", "Portions": "8 parts",
            "Préparation (min)": "20", "Cuisson (min)": "1h",
            "Ingrédients": "Pâte :\n- 1 abaisse\nGarniture :\n- 1 tasse de cassonade\n- 1/2 tasse de crème",
            "Étapes": "1. Préchauffer le four.\n2. Mélanger.\n3. Cuire.",
            "Source": "https://youtube.com/watch?v=abc", "Photo": "_No response_",
            "Tags": "dessert, Famille, dessert", "Notes": "Celle de grand-maman.",
        }))
        self.assertEqual(slug, "tarte-au-sucre")
        r = self.lire(slug)
        self.assertEqual(r["titre"], "Tarte au sucre")
        self.assertEqual(r["portions"], 8)
        self.assertEqual(r["temps"], {"prep": 20, "cuisson": 60, "total": 80})
        self.assertEqual(r["ingredients"][1], {"groupe": "Garniture", "items": ["1 tasse de cassonade", "1/2 tasse de crème"]})
        self.assertEqual(r["etapes"], ["Préchauffer le four.", "Mélanger.", "Cuire."])
        self.assertEqual(r["tags"], ["dessert", "famille"])  # « tarte » → dessert, déjà là
        self.assertEqual(r["site"], "youtube.com")
        self.assertTrue(r["manuel"])
        self.assertIsNone(r["image"])

    def test_slug_doublon(self):
        for _ in range(3):
            imp.importer_demande(corps(Titre="Crêpes", Ingrédients="farine", Étapes="mélanger"))
        noms = sorted(p.stem for p in (self.livre / "recettes").glob("*.json"))
        self.assertEqual(noms, ["crepes", "crepes-2", "crepes-3"])

    def test_champs_manquants(self):
        with self.assertRaises(imp.ErreurImport) as e:
            imp.importer_demande(corps(Titre="", Ingrédients="farine", Étapes="mélanger"))
        self.assertIn("titre", str(e.exception))

    def test_photo_envoyee(self):
        from PIL import Image
        envoi = self.livre / "images" / "_envoi"
        envoi.mkdir(parents=True)
        Image.new("RGB", (2400, 1600), (200, 100, 50)).save(envoi / "1-abc.jpg")
        _, slug, r = imp.importer_demande(corps(
            Livre="test", Titre="Gâteau", Ingrédients="farine", Étapes="cuire",
            Photo="livres/test/images/_envoi/1-abc.jpg"))
        self.assertEqual(r["image"], f"images/{slug}.jpg")
        with Image.open(self.livre / r["image"]) as im:
            self.assertEqual(im.size, (1200, 800))
        self.assertFalse((envoi / "1-abc.jpg").exists())

    def test_photo_envoyee_hors_dossier_refusee(self):
        (self.tmp / "secret.jpg").write_bytes(b"x")
        _, _, r = imp.importer_demande(corps(
            Livre="test", Titre="Essai", Ingrédients="a", Étapes="b",
            Photo="livres/test/images/_envoi/../../../../secret.jpg"))
        self.assertIsNone(r["image"])
        self.assertTrue((self.tmp / "secret.jpg").exists())

    def test_livre_inconnu(self):
        with self.assertRaises(imp.ErreurImport):
            imp.importer_demande(corps(Livre="personne", Titre="x", Ingrédients="a", Étapes="b"))


class TestLien(AvecLivreTemporaire):
    HTML = (ICI / "page-recette.html").read_text(encoding="utf-8")

    def test_import_hors_ligne(self):
        slug, r = imp.importer_lien(self.livre, "https://www.ex.com/soupe/?utm_source=fb", html=self.HTML,
                                    tags=["soupe"])
        r = self.lire(slug)
        self.assertEqual(r["titre"], "Soupe aux pois (test)")
        self.assertEqual(r["source"], "https://www.ex.com/soupe/")
        self.assertEqual(r["portions"], 6)
        self.assertEqual(r["temps"], {"prep": 20, "cuisson": 150, "total": 170})
        self.assertEqual(len(r["ingredients"][0]["items"]), 5)
        self.assertEqual(len(r["etapes"]), 3)
        self.assertFalse(r["manuel"])

    def test_doublon(self):
        imp.importer_lien(self.livre, "https://www.ex.com/soupe/", html=self.HTML)
        with self.assertRaises(imp.ErreurImport) as e:
            imp.importer_lien(self.livre, "http://ex.com/soupe?utm_medium=x#haut", html=self.HTML)
        self.assertIn("déjà", str(e.exception))

    def test_page_sans_recette(self):
        with self.assertRaises(imp.ErreurImport) as e:
            imp.importer_lien(self.livre, "https://ex.com/rien", html="<html><body>Bonjour</body></html>")
        self.assertIn("saisie rapide", str(e.exception))

    def test_demande_sans_lien(self):
        # Corps tel que l'envoie la page « Ajouter » (mode lien), sans vrai lien
        with self.assertRaises(imp.ErreurImport) as e:
            imp.importer_demande(corps(livre="test", lien="pas un lien", tags="_No response_", notes="_No response_"))
        self.assertIn("Aucun lien", str(e.exception))


if __name__ == "__main__":
    unittest.main()
