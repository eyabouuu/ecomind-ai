// Utilitaires communs au popup et au widget injecté dans les pages.
const Eco = (() => {
  const fmt = (n, d = 2) => Number(n).toLocaleString("fr-FR", { maximumFractionDigits: d });
  const fmtBig = (n, d = 1) =>
    Math.abs(n) >= 1e7
      ? Number(n).toLocaleString("fr-FR", { notation: "compact", maximumFractionDigits: d })
      : fmt(n, Math.abs(n) >= 100 ? 0 : d);

  // Envoie un message au service worker et renvoie la donnée (ou lève une erreur lisible).
  function send(msg) {
    return new Promise((resolve, reject) => {
      try {
        chrome.runtime.sendMessage(msg, (res) => {
          if (chrome.runtime.lastError) return reject(new Error("Extension rechargée : rafraîchissez la page."));
          if (!res || !res.ok) return reject(new Error((res && res.error) || "Erreur inconnue"));
          resolve(res.data);
        });
      } catch (_) { reject(new Error("Extension rechargée : rafraîchissez la page.")); }
    });
  }

  const DOMAINES = { code: "Code", maths: "Maths", science: "Science", general: "Général",
    long_document: "Long document", agent: "Agent", image: "Image" };
  // Pourcentage d'économie : 1 décimale (99,5 % ne doit pas s'afficher « 100 % »)
  const pctTxt = (v) => `−${fmt(v, 1)} %`;

  // Résumé prêt à afficher d'une réponse /api/route
  function summarize(res) {
    const m = res.modele, h = res.host, e = res.economies, b = res.baseline, i = res.impact;
    return {
      tags: res.source === "cache"
        ? [`Réponse du cache (${res.cache.similarite} % de similarité)`,
           `Générée par : ${m.nom}`,
           `Domaine : ${DOMAINES[res.domaine] || res.domaine}`]
        : [`Modèle choisi (dataset) : ${m.nom} · ${m.taille || ""}`,
           `Réponse générée par Groq : ${m.groq_id}`,
           `Raisonnement : ${m.raisonnement || "—"}`,
           `Routeur : ${m.routeur || "—"}${m.probabilite != null ? ` (${fmt(100 * m.probabilite, 1)} %)` : ""}`,
           `Data center : ${h.nom}, ${h.region} · ${fmt(h.temperature_c, 1)} °C`,
           `Domaine : ${DOMAINES[res.domaine] || res.domaine}`,
           `Énergie : ${fmt(i.energy_wh, 3)} Wh contre ${fmt(b.energy_wh, 3)} Wh (baseline ${b.modele || ""})`],
      pct: { water: pctTxt(e.water_pct), energy: pctTxt(e.energy_pct), carbon: pctTxt(e.carbon_pct) },
      baseName: b.modele || "LLM Large",
      baseWater: b.water_ml, ecoWater: i.water_ml, savedWater: e.water_ml, savedCarbon: e.carbon_g,
      savedEnergy: e.energy_wh,
    };
  }
  return { fmt, fmtBig, send, summarize };
})();
