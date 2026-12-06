const $ = (id) => document.getElementById(id);
let saved = null, scope = "tn", answerText = "";

/* ---------- Statut du backend ---------- */
function setOnline(ok) {
  $("online").className = "online " + (ok ? "up" : "down");
  $("onlineTxt").textContent = ok ? "En ligne" : "Hors ligne";
}
Eco.send({ type: "health" }).then((h) => {
  setOnline(true);
  if (!h.version) {               // backend d'avant la correction
    $("status").className = "error";
    $("status").textContent = "Backend obsolète : lancez le backend du zip corrigé (dossier backend/).";
  } else if (String(h.groq_cle).startsWith("ABSENTE")) {
    $("status").className = "error";
    $("status").textContent = "Clé Groq " + h.groq_cle;
  }
}).catch(() => setOnline(false));

/* ---------- Affichage ---------- */
function show(res) {
  const s = Eco.summarize(res);
  $("result").hidden = false;
  answerText = res.reponse;
  $("answer").textContent = res.reponse;
  $("tags").replaceChildren(...s.tags.map((t) => Object.assign(document.createElement("li"), { textContent: t })));
  $("pWater").textContent = s.pct.water;
  $("pEnergy").textContent = s.pct.energy;
  $("pCarbon").textContent = s.pct.carbon;

  const max = Math.max(s.baseWater, s.ecoWater, 0.0001);
  $("barBase").style.height = Math.max(4, (s.baseWater / max) * 80) + "px";
  $("barEco").style.height = Math.max(4, (s.ecoWater / max) * 80) + "px";
  $("vBase").textContent = `${Eco.fmt(s.baseWater, 1)} mL`;
  $("vEco").textContent = `${Eco.fmt(s.ecoWater, 1)} mL`;
  $("baseName").textContent = `(${s.baseName})`;
  $("saveMl").textContent = `≈ ${Eco.fmt(s.savedWater, 1)} mL`;

  saved = { water: s.savedWater, carbon: s.savedCarbon, energy: s.savedEnergy };
  updateSim();
}

async function updateSim() {
  if (!saved) return;
  const users = scope === "tn" ? 1e6 : 1e9;
  const prompts = users * 10 * 365;
  $("simUsers").textContent = scope === "tn" ? "1 M" : "1 Md";
  try {
    const s = await Eco.send({ type: "simulate", prompts, water: saved.water, carbon: saved.carbon, energy: saved.energy });
    $("simWater").textContent = `≈ ${Eco.fmtBig(s.water_saved_kl)} m³`;
    $("simPools").textContent = `≈ ${Eco.fmtBig(s.olympic_pools)}`;
    $("simEq").textContent =
      `${Eco.fmtBig(s.people_drinking_water_for_a_year)} personnes : eau potable pour un an · ${Eco.fmtBig(s.atlantic_flights)} vols transatlantiques évités`;
  } catch (_) { /* on garde l'affichage précédent */ }
}

/* ---------- Envoi ---------- */
function showClarify(d) {
  $("clarifyMsg").textContent = d.raison;
  $("clarifyList").replaceChildren(...d.suggestions.map((sug) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = sug;
    b.addEventListener("click", () => { $("prompt").value = sug; send(true); });
    return b;
  }));
  $("clarify").hidden = false;
}
$("clarifyKeep").addEventListener("click", () => send(true));

async function send(skipClarify = false) {
  const prompt = $("prompt").value.trim();
  if (!prompt) return;
  $("go").disabled = true; $("go").classList.add("loading");
  $("clarify").hidden = true;
  $("status").className = ""; $("status").textContent = "Cache, clarification, optimisation, routage…";
  try {
    const res = await Eco.send({ type: "route", prompt, skipClarify });
    setOnline(true); $("status").textContent = "";
    if (res.statut === "clarification") { $("result").hidden = true; showClarify(res); }
    else show(res);
  } catch (e) {
    $("status").className = "error"; $("status").textContent = e.message;
  } finally {
    $("go").disabled = false; $("go").classList.remove("loading");
  }
}

$("go").addEventListener("click", () => send());
$("prompt").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); send(); }
});
$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText(answerText);
  $("copy").textContent = "Copié !";
  setTimeout(() => ($("copy").textContent = "Copier la réponse"), 1400);
});
document.querySelectorAll(".seg button").forEach((b) =>
  b.addEventListener("click", () => {
    scope = b.dataset.sc;
    document.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x === b));
    updateSim();
  }));

/* ---------- Réglages : adresse du backend ---------- */
$("gear").addEventListener("click", () => { $("settings").hidden = !$("settings").hidden; });
chrome.storage.sync.get("apiUrl").then(({ apiUrl }) => { $("apiUrl").value = apiUrl || "http://localhost:8000"; });
$("saveApi").addEventListener("click", async () => {
  let url = $("apiUrl").value.trim().replace(/\/+$/, "");
  if (!/^https?:\/\//.test(url)) { $("apiMsg").textContent = "L'adresse doit commencer par http:// ou https://"; return; }
  const origin = new URL(url).origin;
  const local = /^https?:\/\/(localhost|127\.0\.0\.1):8000$/.test(origin);
  if (!local) {
    const ok = await chrome.permissions.request({ origins: [origin + "/*"] });
    if (!ok) { $("apiMsg").textContent = "Autorisation refusée : adresse non enregistrée."; return; }
  }
  await chrome.storage.sync.set({ apiUrl: url });
  $("apiMsg").textContent = "Enregistré. Test de connexion…";
  Eco.send({ type: "health" })
    .then(() => { setOnline(true); $("apiMsg").textContent = "Connexion réussie."; })
    .catch((e) => { setOnline(false); $("apiMsg").textContent = e.message; });
});

/* ---------- À l'ouverture : on retrouve la dernière réponse ---------- */
Eco.send({ type: "getLast" }).then((last) => {
  // On ignore une réponse mémorisée par l'ancienne version (sans routeur ML)
  if (!last || !last.data || !last.data.modele || !last.data.modele.routeur) return;
  $("prompt").value = last.prompt;
  show(last.data);
}).catch(() => {});
