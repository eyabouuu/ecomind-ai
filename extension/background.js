// Service worker : seul endroit qui parle au backend EcoMind.
// (Une page https ne peut pas appeler http://localhost : on passe donc par ici.)
const DEFAULT_API = "http://localhost:8000";

async function apiBase() {
  const { apiUrl } = await chrome.storage.sync.get("apiUrl");
  return (apiUrl || DEFAULT_API).trim().replace(/\/+$/, "");
}

async function call(path, options) {
  const base = await apiBase();
  let r;
  try {
    r = await fetch(base + path, options);
  } catch (_) {
    throw new Error(`Serveur EcoMind injoignable (${base}). Lancez le backend : uvicorn main:app --port 8000`);
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `Erreur serveur (${r.status})`);
  return data;
}

async function handle(msg) {
  switch (msg.type) {
    case "route": {
      const data = await call("/api/route", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: msg.prompt, skip_clarify: !!msg.skipClarify }),
      });
      // Le popup se ferme dès qu'on clique ailleurs : on garde la dernière réponse.
      if (data.statut !== "clarification") {
        await chrome.storage.local.set({ last: { prompt: msg.prompt, data, ts: Date.now() } });
      }
      return data;
    }
    case "simulate": {
      const q = new URLSearchParams({
        prompts: msg.prompts, saved_water_ml: msg.water, saved_carbon_g: msg.carbon,
        saved_energy_wh: msg.energy || 0,
      });
      return call("/api/simulate?" + q);
    }
    case "health":
      return call("/api/health");
    case "getLast": {
      const { last } = await chrome.storage.local.get("last");
      return last || null;
    }
    default:
      throw new Error("Message inconnu");
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  handle(msg).then((data) => sendResponse({ ok: true, data }))
             .catch((e) => sendResponse({ ok: false, error: e.message }));
  return true; // réponse asynchrone
});
