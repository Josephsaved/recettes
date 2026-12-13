"use strict";
/* Page « Ajouter » : crée une demande (issue GitHub) que le robot du dépôt
   transforme en recette, puis suit son avancement jusqu'à la publication. */

(function ajouter() {
  const racine = document.getElementById("ajout");
  if (!racine) return;

  const REPO = racine.dataset.repo;          // « proprietaire/depot »
  const LIVRE = racine.dataset.livre;        // « foufou »
  const API = "https://api.github.com";
  const CLE_STOCKAGE = `recettes-cle:${REPO}`;
  const $ = (id) => document.getElementById(id);

  /* ---------------- Clé d'accès ---------------- */
  const cle = () => localStorage.getItem(CLE_STOCKAGE) || "";
  function majEtatCle() {
    $("cle-etat").textContent = cle() ? "✓ enregistrée" : "— à configurer";
    $("cle").open = !cle();
  }

  async function api(chemin, options = {}) {
    const rep = await fetch(API + chemin, {
      ...options,
      headers: {
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        Authorization: `Bearer ${cle()}`,
        ...(options.body ? { "Content-Type": "application/json" } : {}),
      },
    });
    if (!rep.ok) {
      let detail = "";
      try { detail = (await rep.json()).message || ""; } catch { /* rien */ }
      const msg = {
        401: "Clé invalide ou expirée.",
        403: "La clé n'a pas les droits nécessaires (Issues et Contents en écriture).",
        404: "Dépôt introuvable avec cette clé (vérifie qu'elle donne accès à ce dépôt).",
      }[rep.status] || `Erreur GitHub ${rep.status}${detail ? " : " + detail : ""}`;
      throw new Error(msg);
    }
    return rep.status === 204 ? null : rep.json();
  }

  $("cle-enregistrer").addEventListener("click", async () => {
    const v = $("cle-valeur").value.trim();
    const m = $("cle-message");
    if (!v) { m.textContent = "Colle d'abord la clé."; return; }
    localStorage.setItem(CLE_STOCKAGE, v);
    m.textContent = "Vérification…";
    try {
      await api(`/repos/${REPO}`);
      $("cle-valeur").value = "";
      m.textContent = "Clé enregistrée sur cet appareil.";
      majEtatCle();
    } catch (e) {
      localStorage.removeItem(CLE_STOCKAGE);
      m.textContent = e.message;
      majEtatCle();
    }
  });
  $("cle-oublier").addEventListener("click", () => {
    localStorage.removeItem(CLE_STOCKAGE);
    $("cle-message").textContent = "Clé effacée de cet appareil.";
    majEtatCle();
  });

  /* ---------------- Onglets ---------------- */
  for (const o of document.querySelectorAll(".onglet")) {
    o.addEventListener("click", () => {
      for (const p of document.querySelectorAll(".onglet")) p.setAttribute("aria-selected", String(p === o));
      $("form-lien").hidden = o.dataset.onglet !== "lien";
      $("form-saisie").hidden = o.dataset.onglet !== "saisie";
    });
  }

  /* ---------------- Photo : réduite dans le téléphone avant l'envoi ---------------- */
  async function photoEnBase64(fichier) {
    const MAX = 1600;
    let source;
    try { source = await createImageBitmap(fichier, { imageOrientation: "from-image" }); }
    catch {
      source = await new Promise((ok, ko) => {
        const img = new Image();
        img.onload = () => ok(img);
        img.onerror = () => ko(new Error("Photo illisible."));
        img.src = URL.createObjectURL(fichier);
      });
    }
    const echelle = Math.min(1, MAX / Math.max(source.width, source.height));
    const c = document.createElement("canvas");
    c.width = Math.round(source.width * echelle);
    c.height = Math.round(source.height * echelle);
    c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
    const blob = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.85));
    const url = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });
    return url.split(",")[1];
  }

  /* ---------------- Envoi ---------------- */
  const section = (titre, valeur) => `### ${titre}\n\n${(valeur || "").trim() || "_No response_"}\n`;

  function afficher(texte, lien) {
    $("suivi").hidden = false;
    $("suivi-texte").textContent = texte;
    $("suivi-lien").innerHTML = "";
    if (lien) {
      const a = document.createElement("a");
      a.href = lien.href; a.textContent = lien.texte; a.className = "bouton bouton--plein";
      $("suivi-lien").append(a);
    }
    $("suivi").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function envoyer(form) {
    const d = new FormData(form);
    const mode = form.dataset.mode;
    if (!REPO) throw new Error("L'ajout fonctionne seulement sur le site en ligne.");
    if (!cle()) { $("cle").open = true; throw new Error("Configure d'abord la clé d'accès (en haut)."); }

    let titre, corps;
    if (mode === "lien") {
      const lien = (d.get("lien") || "").trim();
      if (!/^https?:\/\/\S+$/i.test(lien)) throw new Error("Colle un lien complet (qui commence par https://).");
      titre = `Lien : ${lien}`.slice(0, 200);
      corps = [section("livre", LIVRE), section("lien", lien), section("tags", d.get("tags")), section("notes", d.get("notes"))].join("\n");
    } else {
      for (const [champ, nom] of [["titre", "le titre"], ["ingredients", "les ingrédients"], ["etapes", "les étapes"]]) {
        if (!(d.get(champ) || "").trim()) throw new Error(`Il manque ${nom}.`);
      }
      let photo = "";
      const fichier = d.get("photo");
      if (fichier && fichier.size) {
        afficher("Envoi de la photo…");
        const chemin = `livres/${LIVRE}/images/_envoi/${Date.now()}-${Math.random().toString(36).slice(2, 8)}.jpg`;
        await api(`/repos/${REPO}/contents/${chemin}`, {
          method: "PUT",
          body: JSON.stringify({ message: `Photo pour « ${d.get("titre").trim()} »`, content: await photoEnBase64(fichier) }),
        });
        photo = chemin;
      }
      titre = `Recette : ${d.get("titre").trim()}`.slice(0, 200);
      corps = [
        section("livre", LIVRE), section("titre", d.get("titre")), section("portions", d.get("portions")),
        section("préparation (min)", d.get("preparation")), section("cuisson (min)", d.get("cuisson")),
        section("ingrédients", d.get("ingredients")), section("étapes", d.get("etapes")),
        section("source", d.get("source")), section("photo", photo),
        section("tags", d.get("tags")), section("notes", d.get("notes")),
      ].join("\n");
    }

    afficher("Envoi de la demande…");
    const issue = await api(`/repos/${REPO}/issues`, {
      method: "POST",
      body: JSON.stringify({ title: titre, body: corps, labels: ["recette"] }),
    });
    form.reset();
    await suivre(issue.number);
  }

  /* ---------------- Suivi jusqu'à la publication ---------------- */
  const pause = (ms) => new Promise((ok) => setTimeout(ok, ms));
  async function suivre(numero) {
    const debut = Date.now();
    afficher("Demande reçue. Le robot importe la recette… (environ 1 à 2 minutes)");
    while (Date.now() - debut < 6 * 60 * 1000) {
      await pause(6000);
      let issue, commentaires;
      try {
        [issue, commentaires] = await Promise.all([
          api(`/repos/${REPO}/issues/${numero}`),
          api(`/repos/${REPO}/issues/${numero}/comments?per_page=20`),
        ]);
      } catch { continue; } // réseau capricieux : on réessaie
      const textes = commentaires.map((c) => c.body || "");
      const erreur = textes.find((t) => t.includes("<!-- recette-erreur -->"));
      if (erreur) {
        afficher("Oups : " + erreur.replace(/<!--[\s\S]*?-->/g, "").replace(/[*_`>#]/g, "").trim());
        return;
      }
      const ok = textes.map((t) => t.match(/<!-- recette-ok slug=([\w-]+) -->/)).find(Boolean);
      if (ok && issue.state === "closed") {
        afficher("Recette ajoutée et publiée !", { href: `recettes/${ok[1]}.html`, texte: "Voir la recette" });
        return;
      }
      if (ok) afficher("Recette importée. Publication du site en cours…");
    }
    afficher(`Toujours en cours. Reviens dans quelques minutes (demande n° ${numero}).`);
  }

  for (const form of [$("form-lien"), $("form-saisie")]) {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const bouton = form.querySelector("[type=submit]");
      bouton.disabled = true;
      try { await envoyer(form); }
      catch (e) { afficher(e.message); }
      finally { bouton.disabled = false; }
    });
  }

  majEtatCle();
  if (location.hash === "#saisie") document.querySelector('[data-onglet="saisie"]').click();
})();
