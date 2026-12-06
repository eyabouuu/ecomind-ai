const $ = (id) => document.getElementById(id);
const fmt = (n, d = 2) => Number(n).toLocaleString("fr-FR", { maximumFractionDigits: d });
// Grands nombres : 1 234 567 -> "1,2 M"
const fmtBig = (n, d = 1) =>
  Math.abs(n) >= 1e7
    ? Number(n).toLocaleString("fr-FR", { notation: "compact", maximumFractionDigits: d })
    : fmt(n, Math.abs(n) >= 100 ? 0 : d);

let saved = null;          // économies par prompt de la dernière réponse
let scope = "tn";          // "tn" | "world"

/* ---------- Décor : lumières de villes sur le globe ---------- */
(function lights() {
  const g = $("lights");
  let s = 7; const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  let out = "";
  for (let i = 0; i < 90; i++) {
    const x = 105 + rnd() * 85, y = 70 + rnd() * 130;
    out += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(0.7 + rnd() * 1.1).toFixed(1)}" fill="#ffd27a" opacity="${(0.4 + rnd() * 0.6).toFixed(2)}"/>`;
  }
  g.innerHTML = out;
})();

/* ---------- Statut du serveur ---------- */
fetch("/api/health").then((r) => r.ok ? setOnline(true) : setOnline(false)).catch(() => setOnline(false));
function setOnline(ok) {
  $("online").className = "online " + (ok ? "up" : "down");
  $("onlineTxt").textContent = ok ? "En ligne" : "Hors ligne";
}

/* ---------- Pipeline (étapes 3 et 4) ---------- */
const stepEl = (n) => document.querySelector(`#steps li[data-step="${n}"]`);
function setStep(n, state) { stepEl(n).className = state; }
const STEP_TXT = {
  1: "Recherche d'une question similaire (≥ 70 %)",
  2: "Détection des questions trop vagues",
  3: "Réponse concise (300 tokens)",
  4: "Modèle optimal sélectionné",
};
function resetSteps() {
  [1, 2, 3, 4].forEach((n) => { setStep(n, "idle"); $(`s${n}`).textContent = STEP_TXT[n]; });
}
// États finaux du pipeline selon la réponse du serveur
function applySteps(res) {
  if (res.statut === "clarification") {
    setStep(1, "done"); $("s1").textContent = "Aucune question similaire en cache";
    setStep(2, "active"); $("s2").textContent = "Question trop vague : choisissez une reformulation";
    setStep(3, "idle"); setStep(4, "idle");
  } else if (res.source === "cache") {
    setStep(1, "done"); $("s1").textContent = `Réponse en cache (${res.cache.similarite} % de similarité) · 0 mL d'eau`;
    [2, 3, 4].forEach((n) => { setStep(n, "todo"); $(`s${n}`).textContent = "Non nécessaire"; });
  } else {
    setStep(1, "done"); $("s1").textContent = "Aucune question similaire en cache";
    setStep(2, "done"); $("s2").textContent = "Question assez précise";
    setStep(3, "done"); $("s3").textContent = "Réponse concise (300 tokens)";
    setStep(4, "done"); $("s4").textContent = `${res.modele.nom} · ${res.host.nom} → Groq ${res.modele.groq_id}`;
  }
}
function setReady(kind, text) {
  $("ready").className = "ready" + (kind ? " " + kind : "");
  $("readyTxt").textContent = text;
}

/* ---------- Affichage du résultat ---------- */
const DOMAIN_LABEL = { code: "Code", maths: "Maths", science: "Science", general: "Général",
  long_document: "Long document", agent: "Agent", image: "Image" };
const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");

function pct(v) { return `−${fmt(v, 1)} %`; }

function show(res) {
  const m = res.modele, h = res.host, i = res.impact, b = res.baseline, e = res.economies;

  // Réponse + routage
  $("result").hidden = false;
  $("answer").textContent = res.reponse;
  const fromCache = res.source === "cache";
  const tags = fromCache
    ? [`Réponse du cache (${res.cache.similarite} % de similarité)`,
       `Générée par : ${m.nom}`,
       `Domaine : ${DOMAIN_LABEL[res.domaine] || res.domaine}`]
    : [`Modèle recommandé (dataset) : ${m.nom} · ${m.taille}`,
       `Exécuté sur Groq : ${m.groq_id}`,
       `Raisonnement : ${m.raisonnement}`,
       `Data center : ${h.nom}, ${h.region}`,
       `${fmt(h.temperature_c, 1)} °C`,
       `Domaine : ${DOMAIN_LABEL[res.domaine] || res.domaine}`];
  $("route").innerHTML = tags.map((t) => `<li>${esc(t)}</li>`).join("");

  // Pourquoi ce data center : classement des régions comparées (météo en direct)
  const rank = h.classement || [];
  $("climateBox").hidden = rank.length === 0;
  $("climate").innerHTML = rank.map((r, k) =>
    `<li class="${k === 0 ? "best" : ""}"><b>${String(r.region).replace(/</g, "&lt;")}</b>` +
    `<span>${fmt(r.temperature_c, 1)} °C</span><span>${fmt(r.water_ml, 3)} mL</span></li>`).join("");

  // Tableau détaillé
  $("bWater").textContent = fmt(b.water_ml, 2);
  $("eWater").textContent = fmt(i.water_ml, 2);
  $("sWater").textContent = `−${fmt(e.water_ml, 2)} (${fmt(e.water_pct, 1)} %)`;
  $("bCarbon").textContent = fmt(b.carbon_g, 3);
  $("eCarbon").textContent = fmt(i.carbon_g, 3);
  $("sCarbon").textContent = `−${fmt(e.carbon_g, 3)} (${fmt(e.carbon_pct, 1)} %)`;
  $("bEnergy").textContent = fmt(b.energy_wh, 2);
  $("eEnergy").textContent = fmt(i.energy_wh, 2);
  $("sEnergy").textContent = `−${fmt(e.energy_wh, 2)} (${fmt(e.energy_pct, 1)} %)`;

  const d = res.decomposition && res.decomposition.water;
  $("decomp").textContent = d
    ? `D'où vient l'économie d'eau : ${fmt(d.routing_pct, 0)} % du choix du modèle, ${fmt(d.slim_pct, 0)} % de la réponse courte.`
    : "";
  $("quality").textContent =
    !fromCache && m.qualite_score != null && b.score_domaine != null
      ? `Qualité (${m.qualite_colonne}) : ${m.nom} obtient ${fmt(m.qualite_score, 1)} contre ${fmt(b.score_domaine, 1)} pour la baseline ${b.modele}. ` +
        `L'impact affiché est celui de ${m.nom} (lu dans le dataset) ; la réponse est générée par ${m.groq_id}, modèle Groq de même gamme.`
      : "";
  // Features (JSON d'Eya) + top-3 du routeur XGBoost
  const f = res.features;
  $("feat").innerHTML = f && !fromCache
    ? `<b>Features :</b> ${esc(f.domaine)}/${esc(f.sous_domaine)} · ${esc(f.difficulte)} · raisonnement ${f.raisonnement ? esc(f.effort_raisonnement) : "non"} · ` +
      `longueur ${esc(f.length)} · fiabilité ${f.besoin_fiabilite ? "oui" : "non"} · urgence ${f.urgence ? "oui" : "non"} · ${f.tokens_entree} tokens`
    : "";
  $("topk").innerHTML = (res.top3 || []).length
    ? `<b>Top-3 du routeur (${esc(m.routeur || "ML")}) :</b> ` + res.top3.map((t, k) =>
        `${k + 1}. ${esc(t.modele)} (${t.probabilite == null ? "règle" : fmt(100 * t.probabilite, 1) + " %"}, ${fmt(t.energy_wh, 3)} Wh, ${fmt(t.water_ml, 2)} mL)`).join(" · ") +
      `<br><b>Baseline :</b> ${esc(b.label)}`
    : "";

  // Cartes du haut
  $("stWater").textContent = pct(e.water_pct);
  $("stEnergy").textContent = pct(e.energy_pct);
  $("stCarbon").textContent = pct(e.carbon_pct);

  // Comparaison baseline (barres proportionnelles à l'eau)
  const max = Math.max(b.water_ml, i.water_ml, 0.0001);
  $("barBase").style.height = Math.max(4, (b.water_ml / max) * 140) + "px";
  $("barEco").style.height = Math.max(4, (i.water_ml / max) * 140) + "px";
  $("vBase").textContent = `${fmt(b.water_ml, 1)} mL`;
  $("vEco").textContent = `${fmt(i.water_ml, 1)} mL`;
  document.querySelector(".bars").classList.add("live");

  // Carte « Vous économisez »
  $("saveMl").textContent = `≈ ${fmt(e.water_ml, 1)} mL`;

  // Chips : domaine détecté
  document.querySelectorAll(".chip").forEach((c) =>
    c.classList.toggle("on", c.dataset.domain === res.domaine));

  // Pipeline
  applySteps(res);
  $("stTokens").textContent = fromCache ? "−100 %" : "−80 %";

  saved = { water: e.water_ml, carbon: e.carbon_g, energy: e.energy_wh };
  updateSim();
}

/* ---------- Clarification (étape 2) ---------- */
function showClarify(d) {
  $("clarifyMsg").textContent = d.raison;
  $("clarifyList").replaceChildren(...d.suggestions.map((sug) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = sug;
    b.addEventListener("click", () => send(sug, { skipClarify: true }));
    return b;
  }));
  $("clarify").hidden = false;
}
$("clarifyKeep").addEventListener("click", () => send($("prompt").value, { skipClarify: true }));

/* ---------- Envoi ---------- */
async function send(text, { skipClarify = false } = {}) {
  const prompt = (text ?? $("prompt").value).trim();
  if (!prompt) return;
  $("prompt").value = prompt;
  autosize();

  $("go").disabled = true; $("go").classList.add("loading");
  $("status").className = ""; $("status").textContent = "";
  $("clarify").hidden = true;
  resetSteps(); setStep(1, "active");
  setReady("busy", "Recherche dans le cache…");
  // Animation de progression (l'état réel est appliqué à l'arrivée de la réponse)
  const timers = [
    setTimeout(() => { setStep(1, "done"); setStep(2, "active"); setReady("busy", "Analyse de la question…"); }, 350),
    setTimeout(() => { setStep(2, "done"); setStep(3, "active"); setReady("busy", "Optimisation et envoi…"); }, 800),
    setTimeout(() => { setStep(3, "done"); setStep(4, "active"); setReady("busy", "Routage vers le meilleur modèle…"); }, 1250),
  ];
  const stop = () => timers.forEach(clearTimeout);

  try {
    const r = await fetch("/api/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, skip_clarify: skipClarify }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "Erreur serveur");
    stop();
    if (data.statut === "clarification") {
      applySteps(data); showClarify(data);
      setReady("", "Précisez votre question");
    } else {
      show(data);
      setReady("", data.source === "cache" ? "Réponse trouvée en cache !" : "Prêt à répondre !");
      $("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (err) {
    stop();
    resetSteps();
    setReady("err", "Une erreur est survenue");
    $("status").className = "error";
    $("status").textContent = err.message || "Impossible de joindre le serveur.";
  } finally {
    $("go").disabled = false; $("go").classList.remove("loading");
  }
}

/* ---------- Simulateur à grande échelle ---------- */
async function updateSim() {
  if (!saved) return;
  const users = parseFloat($("users").value) || 0;
  const perDay = parseFloat($("perDay").value) || 0;
  const prompts = users * perDay * 365;
  if (prompts <= 0) return;
  const q = new URLSearchParams({ prompts, saved_water_ml: saved.water, saved_carbon_g: saved.carbon, saved_energy_wh: saved.energy || 0 });
  try {
    const r = await fetch("/api/simulate?" + q);
    if (!r.ok) return;
    const s = await r.json();
    $("simHint").textContent =
      `Sur un an : ${fmtBig(prompts, 1)} prompts, avec l'économie par prompt de votre dernière question. Hypothèses modifiables : à justifier avec une source.`;
    $("simWater").textContent = `≈ ${fmtBig(s.water_saved_kl)} m³`;
    $("simPools").textContent = `≈ ${fmtBig(s.olympic_pools)}`;
    $("simPeople").textContent = fmtBig(s.people_drinking_water_for_a_year);
    $("simFlights").textContent = fmtBig(s.atlantic_flights);
  } catch (_) { /* serveur indisponible : on garde l'affichage */ }
}

function setScope(sc) {
  scope = sc;
  document.querySelectorAll(".seg button").forEach((b) => {
    const on = b.dataset.sc === sc;
    b.classList.toggle("on", on); b.setAttribute("aria-selected", on);
  });
  $("mapTn").classList.toggle("hidden", sc !== "tn");
  $("mapWorld").classList.toggle("hidden", sc === "tn");
  $("scaleWhere").textContent = sc === "tn" ? "en Tunisie" : "dans le monde";
  // Hypothèses de départ : 1 million d'utilisateurs (Tunisie) / 1 milliard (Monde)
  $("users").value = sc === "tn" ? 1000000 : 1000000000;
  $("perDay").value = 10;
  updateSim();
}

/* ---------- Interactions ---------- */
function autosize() {
  const t = $("prompt");
  t.style.height = "auto";
  t.style.height = Math.min(t.scrollHeight, 180) + "px";
}

const EXAMPLES = {
  code: "Écris une fonction python qui trie une liste",
  maths: "Résous l'équation 2x + 6 = 14",
  science: "Explique comment fonctionne la gravité en physique",
  general: "Quelles sont les meilleures façons d'apprendre une langue ?",
};

$("go").addEventListener("click", () => send());
$("prompt").addEventListener("input", autosize);
$("prompt").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); send(); }
});
$("quick").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && $("quick").value.trim()) {
    const v = $("quick").value; $("quick").value = "";
    $("ask").scrollIntoView({ behavior: "smooth", block: "center" });
    send(v);
  }
});
document.querySelectorAll(".chip").forEach((c) =>
  c.addEventListener("click", () => {
    $("prompt").value = EXAMPLES[c.dataset.domain];
    autosize(); $("prompt").focus();
    document.querySelectorAll(".chip").forEach((x) => x.classList.toggle("on", x === c));
  }));
document.querySelectorAll(".seg button").forEach((b) =>
  b.addEventListener("click", () => setScope(b.dataset.sc)));
["users", "perDay"].forEach((id) => $(id).addEventListener("input", updateSim));

document.querySelectorAll(".navItem[data-go]").forEach((a) =>
  a.addEventListener("click", (ev) => {
    ev.preventDefault();
    document.querySelectorAll(".navItem").forEach((x) => x.classList.toggle("active", x === a));
    const go = a.dataset.go;
    if (go === "top") window.scrollTo({ top: 0, behavior: "smooth" });
    else { $(go).scrollIntoView({ behavior: "smooth", block: "start" }); if (go === "ask") $("prompt").focus({ preventScroll: true }); }
  }));