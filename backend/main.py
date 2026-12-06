"""API + site EcoMind.  Lancer :  uvicorn main:app --reload --port 8000
Puis ouvrir http://localhost:8000

Pipeline : 1) Cache RAG  2) Clarification  3) Régime Minceur
           4) Routage ML (XGBoost sur dataset_clean.csv) + météo -> exécution Groq (modèle vivant de même gamme)
"""
import asyncio
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import cache
import clarifier
import groq_client
import router
from config import TARGET_LENGTH
from features import extract
from groq_client import ask_groq, DEMO_PREFIX
from optimizer import slim_prompt

app = FastAPI(title="EcoMind API")
# Autorise aussi l'extension Chrome (autre origine) à appeler l'API
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

ZERO_IMPACT = {"length": "-", "water_ml": 0.0, "carbon_g": 0.0, "energy_wh": 0.0}
UI_DOMAINS = {"code", "maths", "science", "general"}      # puces de l'interface


class RouteIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    skip_clarify: bool = False      # l'utilisateur a choisi une reformulation ou « envoyer tel quel »
    features: dict | None = None    # JSON d'Eya (10 champs) : s'il est fourni, il remplace l'extraction par règles


@app.on_event("startup")
def _startup():
    router.load()                                   # charge XGBoost + dataset une seule fois
    print("Clé Groq :", groq_client.key_status())
    try:
        live = groq_client.live_models(force=True)
        print("Groq : modèles visibles =", sorted(live) if live else "inconnu (réseau ?)")
    except RuntimeError as e:
        print("⚠ Groq :", e)


def _features(body: RouteIn, prompt: str) -> dict:
    j = extract(prompt)
    if body.features:
        j.update({k: v for k, v in body.features.items() if k in j})
    return j


def _from_cache(hit: dict, j: dict) -> dict:
    """Étape 1 : réponse servie sans aucun appel LLM -> 0 mL d'eau."""
    e = hit["entry"]
    base = router.baseline(j)
    return {
        "statut": "ok", "source": "cache",
        "cache": {"similarite": round(hit["score"] * 100), "question_origine": e["prompt"]},
        "reponse": e["answer"], "domaine": e.get("domaine", j["domaine"]), "features": j,
        "prompt_optimise": None,
        "modele": {"nom": e.get("modele", "—"), "groq_id": e.get("groq_id"), "qualite_colonne": None,
                   "qualite_score": None, "intelligence_index": None},
        "host": {"nom": e.get("host", "—"), "region": e.get("region", "—"),
                 "temperature_c": e.get("temperature_c", 0), "facteur_eau": 1.0, "classement": []},
        "impact": ZERO_IMPACT, "baseline": base,
        "economies": router.savings(ZERO_IMPACT, base), "decomposition": {}, "top3": [],
    }


@app.get("/api/groq/models")
def groq_models():
    """Diagnostic : modèles visibles avec la clé + modèle Groq retenu pour chaque gamme."""
    try:
        live = groq_client.live_models(force=True)
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    from config import GROQ_MODELS_BY_SIZE
    return {"visibles": sorted(live or []),
            "par_gamme": {s: (groq_client.candidates(s) or [None])[0] for s in GROQ_MODELS_BY_SIZE},
            "refuses": groq_client.DEAD}


@app.post("/api/models/reset")
def reset_models():
    groq_client.DEAD.clear()
    return {"ok": True}


@app.post("/api/route")
async def route(body: RouteIn):
    prompt = body.prompt.strip()
    j = _features(body, prompt)                       # les 10 features du routeur
    domain = j["domaine"] if j["domaine"] in UI_DOMAINS else "general"

    # ---- Filtre 1 : Cache RAG ------------------------------------------------
    hit = cache.lookup(prompt)
    if hit:
        return _from_cache(hit, j)

    # ---- Filtre 2 : Clarification --------------------------------------------
    if not body.skip_clarify:
        c = clarifier.analyze(prompt, domain)
        if c:
            return {"statut": "clarification", "domaine": j["domaine"], "features": j, **c}

    # ---- Filtre 3 : Régime Minceur -------------------------------------------
    slim = slim_prompt(prompt)
    j_exec = {**j, "length": j["length"] if j["domaine"] == "long_document" else TARGET_LENGTH}

    # ---- Filtre 4 : Routage ML (dataset) + météo, puis exécution Groq ----------
    try:
        ch = await asyncio.to_thread(router.choose, j_exec, j)
    except Exception as e:
        raise HTTPException(500, f"Routeur : {e}")
    t1, reg, imp, base = ch["choix"], ch["region"], ch["impact"], ch["baseline"]
    effort = j["effort_raisonnement"] if j["raisonnement"] else "low"
    try:
        answer, groq_id = await ask_groq(t1["size"], slim, effort)
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"Erreur Groq {e.response.status_code} : {e.response.text[:300]}")
    except Exception as e:
        raise HTTPException(502, f"Erreur Groq : {e}")

    best = reg["best"]
    if not answer.startswith(DEMO_PREFIX):
        cache.store(prompt, answer, {
            "domaine": domain, "modele": t1["modele"], "groq_id": groq_id, "host": t1["host"],
            "region": best["region"], "temperature_c": best["temperature_c"]})

    impact = {"length": j_exec["length"], "water_ml": imp["water_ml"],
              "carbon_g": imp["carbon_g"], "energy_wh": imp["energy_wh"]}
    return {
        "statut": "ok", "source": "groq",
        "reponse": answer,
        "domaine": domain,
        "features": j,
        "prompt_optimise": slim,
        "modele": {"nom": t1["modele"], "groq_id": groq_id, "taille": t1["size"], "routeur": router.load()["mode"],
                   "probabilite": t1["probabilite"],
                   "qualite_colonne": router.score_key(j).removeprefix("score_"),
                   "qualite_score": t1["score_domaine"],
                   "intelligence_index": t1["intelligence_index"],
                   "raisonnement": effort if j["raisonnement"] else "désactivé"},
        "top3": [{k: t[k] for k in ("modele", "probabilite", "host", "size", "score_domaine",
                                    "energy_wh", "water_ml", "carbon_g")} for t in ch["top"]],
        "host": {"nom": t1["host"], "region": best["region"], "temperature_c": best["temperature_c"],
                 "facteur_eau": best["facteur"], "classement": reg["ranking"]},
        "impact": impact,
        "baseline": {**base, "label": base["label"]},
        "economies": router.savings(impact, base),
        "decomposition": router.decompose(t1["modele"], best["facteur"], j_exec, j, base),
    }


@app.get("/api/simulate")
def simulate(prompts: float, saved_water_ml: float, saved_carbon_g: float, saved_energy_wh: float = 0.0):
    """Ex : /api/simulate?prompts=1e9&saved_water_ml=30&saved_carbon_g=2&saved_energy_wh=1"""
    return router.scale(saved_water_ml, saved_carbon_g, prompts, saved_energy_wh)


@app.get("/api/cache")
def cache_stats():
    return cache.stats()


@app.delete("/api/cache")
def cache_clear():
    cache.clear()
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True, "version": "v4", "groq_cle": groq_client.key_status(),
            "routeur": router.load()["mode"]}


# Le site (dossier ecomind/web) est servi par le même serveur. À mettre EN DERNIER.
WEB_DIR = Path(__file__).parent.parent / "web"
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")