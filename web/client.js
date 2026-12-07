// Client web de l'API /v1 : la page n'a pas de modèle, tout passe par l'API.

// L'API renvoie aujourd'hui {"detail": ...} : on retrouve le code d'erreur par le statut HTTP.
const CODES_HTTP = { 401: "NON_AUTHENTIFIE", 403: "ACCES_REFUSE", 422: "ENTREE_INVALIDE", 500: "ERREUR_INTERNE", 503: "MODELE_INDISPONIBLE" };

async function predire(texte, apiUrl, apiKey) {
    try {
        const reponse = await fetch(`${apiUrl}/v1/predict`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-API-Key": apiKey
            },
            body: JSON.stringify({ text: texte })
        });
        const corps = await reponse.json();
        if (reponse.ok) {
            return { ok: true, label: corps.label, score: corps.score };
        }
        return { ok: false, code: corps.erreur?.code || CODES_HTTP[reponse.status] || "ERREUR", message: corps.erreur?.message };
    } catch (e) {
        return { ok: false, code: "INJOIGNABLE", message: "API injoignable" };
    }
}

async function predireLot(textes, apiUrl, apiKey) {
    try {
        const reponse = await fetch(`${apiUrl}/v1/predict/lot`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
            body: JSON.stringify({ avis: textes })
        });
        const corps = await reponse.json();
        if (reponse.ok) return { ok: true, resultats: corps.resultats, resume: corps.resume };
        return { ok: false, code: corps.erreur?.code || CODES_HTTP[reponse.status] || "ERREUR", message: corps.erreur?.message };
    } catch (e) {
        return { ok: false, code: "INJOIGNABLE", message: "API injoignable" };
    }
}

async function lireJson(url) {
    try {
        const reponse = await fetch(url);
        const corps = await reponse.json();
        return reponse.ok ? { ok: true, corps } : { ok: false, message: `Erreur ${reponse.status}` };
    } catch (e) {
        return { ok: false, message: "API injoignable" };
    }
}

// --- Présentation des verdicts ---
const VERDICTS = {
    POSITIVE:    { classe: "positif", emoji: "😊", nom: "Avis positif", court: "Positif" },
    NEGATIVE:    { classe: "negatif", emoji: "😠", nom: "Avis négatif", court: "Négatif" },
    INDETERMINE: { classe: "doute",   emoji: "🤔", nom: "Je ne sais pas", court: "À vérifier" }
};
const MESSAGES = {
    INJOIGNABLE: "API injoignable : lancez d'abord uvicorn api.main:app et vérifiez l'adresse.",
    NON_AUTHENTIFIE: "Clé d'API manquante ou invalide : renseignez-la dans « Connexion à l'API ».",
    ACCES_REFUSE: "Cette clé n'a pas le droit d'analyser des avis.",
    ENTREE_INVALIDE: "Texte refusé : vide, fait d'espaces, ou de plus de 2000 caractères.",
    MODELE_INDISPONIBLE: "Modèle non chargé : python src/train.py, puis relancer l'API.",
    ERREUR_INTERNE: "Erreur interne de l'API, réessayez."
};
const CIRCONFERENCE = 2 * Math.PI * 52;

const $ = (id) => document.getElementById(id);
const pourcent = (x) => `${Math.round(x * 100)}%`;
const messageErreur = (r) => MESSAGES[r.code] || r.message || "Erreur inattendue de l'API.";

function reglages() {
    return { apiUrl: $("api-url").value.trim().replace(/\/+$/, ""), apiKey: $("api-key").value };
}

function occupe(bouton, oui) {
    bouton.setAttribute("aria-busy", oui ? "true" : "false");
}

function creerLigne(texte, label, score) {
    const v = VERDICTS[label];
    const li = document.createElement("li");
    li.className = "ligne";
    li.innerHTML = `<span class="etiquette"></span><span class="texte"></span>
        <span class="score"><span class="barre"><span></span></span><span class="valeur"></span></span>`;
    const etiquette = li.querySelector(".etiquette");
    etiquette.classList.add(v.classe);
    etiquette.textContent = v.court;
    li.querySelector(".texte").textContent = texte;
    li.querySelector(".texte").title = texte;
    const barre = li.querySelector(".barre span");
    barre.style.width = pourcent(score);
    barre.style.setProperty("--c", `var(--${v.classe})`);
    li.querySelector(".valeur").textContent = pourcent(score);
    return li;
}

// --- Un avis ---
function afficherResultat(r) {
    const bloc = $("resultat");
    const arc = $("jauge-arc");
    if (r.ok) {
        const v = VERDICTS[r.label];
        bloc.dataset.etat = v.classe;
        $("resultat-emoji").textContent = v.emoji;
        $("resultat-score").textContent = pourcent(r.score);
        $("resultat-verdict").textContent = v.nom;
        $("resultat-detail").textContent = r.label === "INDETERMINE"
            ? `Confiance de ${pourcent(r.score)}, sous le seuil d'abstention : à faire vérifier par un humain.`
            : `Le modèle est confiant à ${pourcent(r.score)}.`;
        arc.style.strokeDashoffset = CIRCONFERENCE * (1 - r.score);
    } else {
        bloc.dataset.etat = "erreur";
        $("resultat-emoji").textContent = "⚠️";
        $("resultat-score").textContent = "";
        $("resultat-verdict").textContent = "Erreur";
        $("resultat-detail").textContent = messageErreur(r);
        arc.style.strokeDashoffset = 0;
    }
}

async function analyserAvis() {
    const bouton = $("analyser");
    const texte = $("avis").value;
    const { apiUrl, apiKey } = reglages();

    occupe(bouton, true);
    $("resultat").dataset.etat = "chargement";
    $("resultat-emoji").textContent = "";
    $("resultat-score").textContent = "";
    $("resultat-verdict").textContent = "Analyse en cours…";
    $("resultat-detail").textContent = "";

    const r = await predire(texte, apiUrl, apiKey);
    occupe(bouton, false);
    afficherResultat(r);

    if (r.ok) {
        $("bloc-historique").hidden = false;
        const liste = $("historique");
        liste.prepend(creerLigne(texte.trim(), r.label, r.score));
        while (liste.children.length > 6) liste.lastChild.remove();
    }
}

// --- Un lot d'avis ---
let dernierLot = [];

function lignesDuLot() {
    return $("lot").value.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
}

// Lit la colonne "text" d'un CSV (guillemets et virgules dans les champs gérés).
function lireCsv(contenu) {
    const lignes = [];
    let champ = "", ligne = [], guillemets = false;
    for (let i = 0; i < contenu.length; i++) {
        const c = contenu[i];
        if (guillemets) {
            if (c === '"' && contenu[i + 1] === '"') { champ += '"'; i++; }
            else if (c === '"') guillemets = false;
            else champ += c;
        } else if (c === '"') guillemets = true;
        else if (c === ",") { ligne.push(champ); champ = ""; }
        else if (c === "\n" || c === "\r") {
            if (c === "\r" && contenu[i + 1] === "\n") i++;
            ligne.push(champ); lignes.push(ligne); ligne = []; champ = "";
        } else champ += c;
    }
    if (champ || ligne.length) { ligne.push(champ); lignes.push(ligne); }
    const entete = (lignes.shift() || []).map((x) => x.trim().replace(/^﻿/, ""));
    const col = entete.indexOf("text");
    if (col < 0) return null;
    return lignes.map((l) => (l[col] || "").replace(/\s+/g, " ").trim()).filter(Boolean);
}

function majCompteurLot() {
    $("compteur-lot").textContent = lignesDuLot().length;
}

function animerNombre(el, cible) {
    const debut = performance.now();
    const pas = (t) => {
        const k = Math.min(1, (t - debut) / 700);
        el.textContent = Math.round(cible * (1 - Math.pow(1 - k, 3)));
        if (k < 1) requestAnimationFrame(pas);
    };
    requestAnimationFrame(pas);
}

async function analyserLot() {
    const bouton = $("analyser-lot");
    const erreur = $("erreur-lot");
    const textes = lignesDuLot();
    erreur.hidden = true;

    if (textes.length === 0) { erreur.textContent = "Ajoutez au moins un avis, un par ligne."; erreur.hidden = false; return; }
    if (textes.length > 100) { erreur.textContent = `${textes.length} avis : l'API en accepte 100 au maximum par lot.`; erreur.hidden = false; return; }

    const { apiUrl, apiKey } = reglages();
    occupe(bouton, true);
    const r = await predireLot(textes, apiUrl, apiKey);
    occupe(bouton, false);

    if (!r.ok) { erreur.textContent = messageErreur(r); erreur.hidden = false; return; }

    const { total, POSITIVE, NEGATIVE, INDETERMINE } = r.resume;
    $("bilan").hidden = false;
    animerNombre($("anneau-total"), total);
    animerNombre($("nb-pos"), POSITIVE);
    animerNombre($("nb-neg"), NEGATIVE);
    animerNombre($("nb-ind"), INDETERMINE);
    const anneau = $("anneau");
    anneau.style.setProperty("--p", (100 * POSITIVE) / total);
    anneau.style.setProperty("--n", (100 * NEGATIVE) / total);

    const liste = $("liste-lot");
    liste.replaceChildren();
    dernierLot = textes.map((t, i) => ({ text: t, ...r.resultats[i] }));
    dernierLot.forEach((x, i) => {
        const li = creerLigne(x.text, x.label, x.score);
        li.style.animationDelay = `${Math.min(i, 20) * 30}ms`;
        liste.append(li);
    });
    $("bilan").scrollIntoView({ behavior: "smooth", block: "start" });
}

function telechargerCsv() {
    const echapper = (s) => `"${String(s).replace(/"/g, '""')}"`;
    const lignes = ["text,label,score", ...dernierLot.map((x) => `${echapper(x.text)},${x.label},${x.score}`)];
    const blob = new Blob(["﻿" + lignes.join("\n")], { type: "text/csv;charset=utf-8" });
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(blob);
    lien.download = "resultats.csv";
    lien.click();
    URL.revokeObjectURL(lien.href);
}

// --- Le modèle et l'état de l'API ---
async function verifierApi() {
    const pastille = $("etat-api");
    $("etat-texte").textContent = "Vérification…";
    const r = await lireJson(`${reglages().apiUrl}/v1/health`);
    pastille.dataset.etat = r.ok ? "ok" : "ko";
    pastille.title = r.ok ? `Modèle servi : ${r.corps.model}` : "Vérifier l'API";
    $("etat-texte").textContent = r.ok ? "API prête" : (r.message === "API injoignable" ? "API injoignable" : "Modèle non chargé");
}

function carteStat(nom, valeur, options = {}) {
    const div = document.createElement("div");
    div.className = "stat";
    div.innerHTML = `<div class="nom"></div><div class="valeur"></div>`;
    div.querySelector(".nom").textContent = nom;
    const v = div.querySelector(".valeur");
    v.textContent = valeur;
    if (options.petit) v.classList.add("petit");
    if (options.barre !== undefined) {
        const b = document.createElement("div");
        b.className = "barre";
        b.innerHTML = "<span></span>";
        b.firstChild.style.width = pourcent(options.barre);
        div.append(b);
    }
    return div;
}

async function chargerModele() {
    const zone = $("stats-modele");
    const r = await lireJson(`${reglages().apiUrl}/v1/modele`);
    zone.replaceChildren();
    if (!r.ok) {
        const p = document.createElement("p");
        p.className = "message-erreur";
        p.textContent = r.message === "API injoignable" ? MESSAGES.INJOIGNABLE : MESSAGES.MODELE_INDISPONIBLE;
        zone.append(p);
        return;
    }
    const { model, seuil_abstention, metriques } = r.corps;
    zone.append(carteStat("Modèle", model, { petit: true }));
    zone.append(carteStat("Seuil d'abstention", pourcent(seuil_abstention), { barre: seuil_abstention }));
    for (const [cle, valeur] of Object.entries(metriques || {})) {
        if (typeof valeur === "number" && valeur > 0 && valeur <= 1) {
            zone.append(carteStat(cle.replace(/_/g, " "), pourcent(valeur), { barre: valeur }));
        } else {
            zone.append(carteStat(cle.replace(/_/g, " "), String(valeur), { petit: typeof valeur === "string" }));
        }
    }
    if (!metriques) {
        const p = document.createElement("p");
        p.className = "detail";
        p.textContent = "models/metrics.json est absent : lancez python src/train.py.";
        zone.append(p);
    }
}

// --- Onglets ---
function placerCurseur() {
    const actif = document.querySelector(".onglet.actif");
    const curseur = document.querySelector(".curseur-onglet");
    curseur.style.width = `${actif.offsetWidth}px`;
    curseur.style.transform = `translateX(${actif.offsetLeft - 5}px)`;
}

function ouvrirOnglet(onglet) {
    document.querySelectorAll(".onglet").forEach((o) => {
        const actif = o === onglet;
        o.classList.toggle("actif", actif);
        o.setAttribute("aria-selected", actif);
        const panneau = $(o.dataset.panneau);
        panneau.hidden = !actif;
        panneau.classList.toggle("actif", actif);
    });
    placerCurseur();
    if (onglet.dataset.panneau === "panneau-modele") chargerModele();
}

document.addEventListener("DOMContentLoaded", () => {
    // Adresse de l'API mémorisée ; la clé ne l'est jamais.
    const urlMemo = localStorage.getItem("sentimetre-api-url");
    if (urlMemo) $("api-url").value = urlMemo;
    $("resume-reglages").textContent = $("api-url").value;
    $("api-url").addEventListener("change", () => {
        localStorage.setItem("sentimetre-api-url", reglages().apiUrl);
        $("resume-reglages").textContent = reglages().apiUrl;
        verifierApi();
    });
    if (!$("api-key").value) $("reglages").open = true;

    document.querySelectorAll(".onglet").forEach((o) => o.addEventListener("click", () => ouvrirOnglet(o)));
    window.addEventListener("resize", placerCurseur);
    placerCurseur();

    $("avis").addEventListener("input", () => { $("compteur").textContent = $("avis").value.length; });
    $("avis").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) analyserAvis(); });
    document.querySelectorAll(".puce").forEach((p) => p.addEventListener("click", () => {
        $("avis").value = p.dataset.exemple;
        $("compteur").textContent = $("avis").value.length;
        analyserAvis();
    }));
    $("analyser").addEventListener("click", analyserAvis);
    $("vider-historique").addEventListener("click", () => {
        $("historique").replaceChildren();
        $("bloc-historique").hidden = true;
    });

    $("lot").addEventListener("input", majCompteurLot);
    $("fichier-csv").addEventListener("change", async (e) => {
        const fichier = e.target.files[0];
        if (!fichier) return;
        const textes = lireCsv(await fichier.text());
        if (textes === null) {
            $("erreur-lot").textContent = "Colonne text absente du fichier.";
            $("erreur-lot").hidden = false;
        } else {
            $("erreur-lot").hidden = true;
            $("lot").value = textes.join("\n");
            majCompteurLot();
        }
        e.target.value = "";
    });
    $("analyser-lot").addEventListener("click", analyserLot);
    $("telecharger").addEventListener("click", telechargerCsv);

    $("charger-modele").addEventListener("click", chargerModele);
    $("etat-api").addEventListener("click", verifierApi);
    verifierApi();
});
