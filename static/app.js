"use strict";

/* ======================================================================
   Outils
   ====================================================================== */
const sansAccents = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");

/* ======================================================================
   Accueil : recherche instantanée + filtres par tag
   ====================================================================== */
(function accueil() {
  const champ = document.getElementById("recherche");
  const grille = document.getElementById("grille");
  if (!champ || !grille) return;

  const cartes = [...grille.querySelectorAll(".carte")];
  const puces = [...document.querySelectorAll(".puce")];
  const compteur = document.getElementById("compteur");
  const vide = document.getElementById("vide");
  const categories = document.getElementById("categories");
  let tagActif = "";

  function filtrer() {
    const mots = sansAccents(champ.value.toLowerCase()).split(/\s+/).filter(Boolean);
    let n = 0;
    for (const c of cartes) {
      const texte = c.dataset.search;
      const tags = c.dataset.tags ? c.dataset.tags.split("|") : [];
      const ok = mots.every((m) => texte.includes(m)) && (!tagActif || tags.includes(tagActif));
      c.hidden = !ok;
      if (ok) n++;
    }
    compteur.textContent = `${n} recette${n > 1 ? "s" : ""}`;
    vide.hidden = n > 0;
    // Accueil du livre : les catégories, sauf pendant une recherche
    if (categories) {
      const cherche = mots.length > 0;
      categories.hidden = cherche;
      grille.hidden = !cherche;
      compteur.hidden = !cherche;
      vide.hidden = !cherche || n > 0;
    }
  }

  champ.addEventListener("input", filtrer);
  for (const p of puces) {
    p.addEventListener("click", () => {
      tagActif = p.dataset.tag;
      for (const q of puces) q.setAttribute("aria-pressed", String(q === p));
      filtrer();
    });
  }
  // Safari garde le texte du champ au retour arrière
  window.addEventListener("pageshow", filtrer);
})();

/* ======================================================================
   Mise à l'échelle des quantités
   « ½ tasse » ×2 → « 1 tasse », « 1 1/2 » ×2 → « 3 », « 2-3 » ×2 → « 4-6 »
   ====================================================================== */
const FRACTIONS = { "½": 1 / 2, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 1 / 4, "¾": 3 / 4, "⅛": 1 / 8, "⅜": 3 / 8, "⅝": 5 / 8, "⅞": 7 / 8 };
const CAR_FRAC = Object.keys(FRACTIONS).join("");
const NOMBRE = `(?:\\d+\\s+\\d+\\/\\d+|\\d+\\/\\d+|\\d+\\s*[${CAR_FRAC}]|[${CAR_FRAC}]|\\d+(?:[.,]\\d+)?)`;
const RE_QTE = new RegExp(`^(${NOMBRE})(?:(\\s*(?:-|–|à)\\s*)(${NOMBRE}))?(?![\\d/])`);

function lireNombre(txt) {
  txt = txt.trim();
  let m;
  if ((m = txt.match(/^(\d+)\s+(\d+)\/(\d+)$/))) return +m[1] + m[2] / m[3];
  if ((m = txt.match(/^(\d+)\/(\d+)$/))) return m[1] / m[2];
  if ((m = txt.match(new RegExp(`^(\\d*)\\s*([${CAR_FRAC}])$`)))) return (+m[1] || 0) + FRACTIONS[m[2]];
  return parseFloat(txt.replace(",", "."));
}

const CIBLES = [[0, ""], [1 / 8, "⅛"], [1 / 4, "¼"], [1 / 3, "⅓"], [3 / 8, "⅜"], [1 / 2, "½"],
                [5 / 8, "⅝"], [2 / 3, "⅔"], [3 / 4, "¾"], [7 / 8, "⅞"], [1, ""]];

function ecrireNombre(v) {
  if (v >= 10) return String(Math.round(v));
  let entier = Math.floor(v);
  const reste = v - entier;
  let meilleur = CIBLES[0];
  for (const c of CIBLES) if (Math.abs(c[0] - reste) < Math.abs(meilleur[0] - reste)) meilleur = c;
  if (Math.abs(meilleur[0] - reste) < 0.04) {
    if (meilleur[0] === 1) entier += 1;
    const frac = meilleur[1];
    if (!frac) return String(entier);
    return entier ? `${entier} ${frac}` : frac;
  }
  return (Math.round(v * 10) / 10).toString().replace(".", ",");
}

function mettreAEchelle(texte, facteur) {
  if (facteur === 1) return texte;
  const m = texte.match(RE_QTE);
  if (!m) return texte;
  let qte = ecrireNombre(lireNombre(m[1]) * facteur);
  if (m[3]) qte += m[2] + ecrireNombre(lireNombre(m[3]) * facteur);
  let reste = texte.slice(m[0].length);
  // Deuxième mesure entre parenthèses : « 115 g (3/4 tasse) »
  const p = reste.match(/^(\s*[^\s(]{0,12}\s*\()([^)]*)\)/);
  if (p && RE_QTE.test(p[2])) reste = p[1] + mettreAEchelle(p[2], facteur) + ")" + reste.slice(p[0].length);
  return qte + reste;
}
window.mettreAEchelle = mettreAEchelle; // pour les tests dans la console

/* ======================================================================
   Page recette
   ====================================================================== */
(function recette() {
  const article = document.querySelector(".recette");
  if (!article) return;

  // --- Portions −/+ ---
  const base = parseInt(article.dataset.portions, 10);
  const affichage = document.getElementById("nb-portions");
  if (base && affichage) {
    let portions = base;
    const ingredients = [...article.querySelectorAll(".ingredient")];
    const boutons = [...article.querySelectorAll("[data-portions]")].filter((b) => b.tagName === "BUTTON");
    const majPortions = () => {
      affichage.textContent = portions;
      affichage.parentElement.lastChild.textContent = portions > 1 ? " portions" : " portion";
      for (const el of ingredients) el.textContent = mettreAEchelle(el.dataset.orig, portions / base);
      for (const b of boutons) if (b.dataset.portions === "-1") b.disabled = portions <= 1;
    };
    for (const b of boutons) {
      b.addEventListener("click", () => {
        portions = Math.min(99, Math.max(1, portions + parseInt(b.dataset.portions, 10)));
        majPortions();
      });
    }
    majPortions();
  }

  // --- Étape courante surlignée ---
  const etapes = [...article.querySelectorAll(".etapes li")];
  const choisir = (li) => {
    const deja = li.classList.contains("courante");
    for (const e of etapes) e.classList.remove("courante");
    if (!deja) li.classList.add("courante");
  };
  for (const li of etapes) {
    li.addEventListener("click", (ev) => { if (!ev.target.closest("a")) choisir(li); });
    li.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); choisir(li); }
    });
  }

  // --- Écran allumé (Screen Wake Lock, Safari 16.4+) ---
  const bouton = document.getElementById("ecran");
  if (bouton && "wakeLock" in navigator) {
    bouton.hidden = false;
    let verrou = null;
    let voulu = false;
    const maj = () => bouton.setAttribute("aria-pressed", String(!!verrou));
    const activer = async () => {
      try {
        verrou = await navigator.wakeLock.request("screen");
        verrou.addEventListener("release", () => { verrou = null; maj(); });
      } catch { verrou = null; }
      maj();
    };
    bouton.addEventListener("click", async () => {
      voulu = !verrou;
      if (verrou) { await verrou.release(); verrou = null; maj(); }
      else await activer();
    });
    // Le verrou saute quand on quitte l'onglet : on le reprend au retour
    document.addEventListener("visibilitychange", () => {
      if (voulu && !verrou && document.visibilityState === "visible") activer();
    });
  }
})();
