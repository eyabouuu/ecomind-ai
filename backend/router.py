"""Filtre 4 : routage ML (XGBoost du notebook) sur dataset_clean.csv + météo du data center.

1. features (10 champs d'Eya)  ->  XGBoost (format natif .json)  ->  top-3 des modèles du DATASET
   (si XGBoost ne se charge pas : repli automatique sur la règle oracle du notebook)
2. garde-fous du notebook : modèle présent au dernier relevé, contexte suffisant, image
3. impact LU dans le dataset (pas prédit) : énergie, eau, CO2 du modèle pour cette longueur
4. météo : l'eau « Site » (refroidissement) du data center est corrigée par la température
5. baseline = modèle le plus performant du domaine, à la longueur demandée, sans optimisation
"""
import json

import numpy as np
import pandas as pd

from config import (DATA_PATH, ROUTER_MODEL_PATH, ROUTER_META_PATH, DATACENTERS, KL_PER_OLYMPIC_POOL,
                    KL_PER_PERSON_YEAR, TONS_CO2_PER_ATLANTIC_FLIGHT)
from weather import get_temperature, water_factor

E, W, C = "Mean Combined Energy (Wh)", "Mean Combined Water (Site & Source, mL)", "Mean Combined Carbon (gCO2e)"
SE, SW, SC = "Std Combined Energy (Wh)", "Std Combined Water (Site & Source, mL)", "Std Combined Carbon (gCO2e)"
II = "Artificial Analysis Intelligence Index"

# Benchmarks par (domaine, sous-domaine) : identiques au notebook (BENCH_SD)
BENCH_SD = {
    "code|simple": ["HumanEval (Coding)", "LiveCodeBench (Coding)"],
    "code|algo": ["LiveCodeBench (Coding)"],
    "code|scientifique": ["SciCode (Coding)"],
    "code|terminal": ["Terminal-Bench Hard (Agentic Coding & Terminal Use)"],
    "maths|aucun": ["AIME 2025 (Competition Math)", "Math 500 (Competition Math)"],
    "science|physique": ["CritPt (Physics Reasoning)", "GPQA Diamond (Scientific Reasoning)"],
    "science|autre": ["GPQA Diamond (Scientific Reasoning)", "Humanity's Last Exam (Reasoning & Knowledge)"],
    "general|instruction": ["IFBench (Instruction Following)"],
    "general|connaissance": ["MMLU-Pro (Reasoning & Knowledge)", "AA-OmniscienceAccuracy"],
    "general|tache_pro": ["GDPval-AA"],
    "long_document|aucun": ["AA-LCR (Long Context Reasoning)"],
    "agent|aucun": ["𝜏²-Bench Telecom (Agentic Tool Use)", "Terminal-Bench Hard (Agentic Coding & Terminal Use)"],
    "image|aucun": ["score_image"],
}
SOUS_DOMAINES = {"code", "science", "general"}
BINAIRES = ["raisonnement", "besoin_fiabilite", "urgence"]

NIV_EFFORT = {"minimal": 1, "low": 1, "medium": 2, "high": 3}

_state: dict = {}


def _load_ml():
    """Booster XGBoost au format NATIF + méta-données JSON (pas de pickle). None si impossible."""
    try:
        import xgboost as xgb
        meta = json.loads(ROUTER_META_PATH.read_text(encoding="utf-8"))
        booster = xgb.Booster()
        booster.load_model(str(ROUTER_MODEL_PATH))
        return {"booster": booster, "meta": meta}
    except Exception as e:                      # jamais de plantage au démarrage
        print(f"⚠ Routeur ML indisponible ({type(e).__name__}: {str(e).splitlines()[0][:200]}) -> repli sur la règle du notebook")
        return None


def load() -> dict:
    """Charge une seule fois : routeur ML + catalogue « aujourd'hui » (dernier relevé de chaque longueur)."""
    if _state:
        return _state
    df = pd.read_csv(DATA_PATH, low_memory=False)
    for key, cols in BENCH_SD.items():
        df[f"score_{key}"] = df[[c for c in cols if c in df.columns]].mean(axis=1)
    last = df[df["_date"] == df.groupby("length")["_date"].transform("max")].drop_duplicates(["Model", "length"])
    _state.update(ml=_load_ml(), catalogue={l: g.set_index("Model") for l, g in last.groupby("length")})
    _state["mode"] = "XGBoost" if _state["ml"] else "règle (repli)"
    print("Routeur :", _state["mode"])
    return _state


def score_key(j: dict) -> str:
    sd = j["sous_domaine"] if j["domaine"] in SOUS_DOMAINES else "aucun"
    return f"score_{j['domaine']}|{sd}"


def _vector(j: dict, meta: dict) -> np.ndarray:
    """Reproduit le ColumnTransformer du notebook (one-hot, ordinal, binaires, log1p + StandardScaler)."""
    v = []
    for col, cats in meta["onehot"].items():                       # handle_unknown="ignore" -> zéros
        v += [1.0 if str(j[col]) == c else 0.0 for c in cats]
    for col, cats in meta["ordinal"].items():
        v.append(float(cats.index(j[col])) if j[col] in cats else 0.0)
    for col in meta["binaires"]:
        v.append(float(str(j[col]).lower() in ("true", "1")))
    t = np.log1p(float(j["tokens_entree"]))
    v.append((t - meta["tokens_log1p_mean"]) / meta["tokens_log1p_scale"])
    return np.array([v], dtype=np.float32)


def rule_candidates(g: pd.DataFrame, j: dict) -> pd.DataFrame:
    """Règle oracle du notebook (celle qui a créé y) : modèles valides triés par énergie croissante."""
    s = g[score_key(j)]
    q = min(0.40 + (0.25 if j["difficulte"] == "difficile" else 0) + (0.20 if j["besoin_fiabilite"] else 0), 0.95)
    dur = g["ContextWindow_tokens"] >= j["tokens_entree"] + g["Query Length"]
    if j["modalite"] == "image":
        dur &= g["supports_image"] == 1
    ok = dur & (s >= s[dur].quantile(q))
    if j["raisonnement"]:
        ok &= g["reasoning_level"] >= NIV_EFFORT[j["effort_raisonnement"]]
    if j["urgence"]:
        ok &= g["First AnswerToken (s)"] <= g["First AnswerToken (s)"].median()
    cand = g[ok]
    if cand.empty:
        cand = g[dur].loc[[s[dur].idxmax()]] if dur.any() and s[dur].notna().any() else g.loc[[g[II].idxmax()]]
    return cand.sort_values(E)


def _split_water(r) -> tuple[float, float]:
    """Eau Site (refroidissement sur place) et Source (production d'électricité), en mL.
    Site = E/PUE × WUE_site ; Source = E × WUE_source  (somme = colonne du dataset)."""
    site = r[E] / r["PUE"] * r["WUE (Site)"]
    return float(site), float(r[W] - site)


def impact(model: str, length: str, factor: float = 1.0) -> dict:
    r = load()["catalogue"][length].loc[model]
    site, source = _split_water(r)
    return {"modele": model, "host": r["Host"], "entreprise": r["Company"], "size": r["Size"],
            "reasoning_level": int(r["reasoning_level"]),
            "latence_1er_token_s": round(float(r["First AnswerToken (s)"]), 2),
            "energy_wh": round(float(r[E]), 4), "energy_std": round(float(r[SE]), 4),
            "water_ml": round(source + site * factor, 3), "water_std": round(float(r[SW]), 3),
            "carbon_g": round(float(r[C]), 4), "carbon_std": round(float(r[SC]), 4),
            "intelligence_index": None if pd.isna(r[II]) else float(r[II])}


def ml_top(j: dict, k: int = 3) -> list[dict]:
    """Top-k du XGBoost filtré par les garde-fous du notebook ; sinon (repli) top-k de la règle."""
    st = load()
    g = st["catalogue"][j["length"]]
    sc = score_key(j)
    ranked = []
    if st["ml"]:
        import xgboost as xgb
        meta = st["ml"]["meta"]
        proba = st["ml"]["booster"].predict(xgb.DMatrix(_vector(j, meta)))[0]
        ranked = [(meta["classes"][c], float(proba[c])) for c in np.argsort(proba)[::-1]]
    else:
        ranked = [(m, None) for m in rule_candidates(g.reset_index(), j)["Model"]]
    out = []
    for m, p in ranked:
        if m not in g.index:
            continue
        if j["modalite"] == "image" and not g.loc[m, "supports_image"]:
            continue
        if g.loc[m, "ContextWindow_tokens"] < j["tokens_entree"] + g.loc[m, "Query Length"]:
            continue
        s = g.loc[m, sc]
        out.append({"modele": m, "probabilite": None if p is None else round(p, 3),
                    "score_domaine": None if pd.isna(s) else round(float(s), 1)})
        if len(out) == k:
            break
    if not out:
        raise RuntimeError("Le routeur n'a trouvé aucun modèle valide pour ces features.")
    return out


def baseline(j: dict) -> dict:
    """Modèle le plus performant du domaine (contraintes dures respectées), sans optimisation."""
    g = load()["catalogue"][j["length"]]
    sc = score_key(j)
    ok = g[(g["ContextWindow_tokens"] >= j["tokens_entree"] + g["Query Length"])
           & ((j["modalite"] != "image") | (g["supports_image"] == 1))]
    best = ok[sc].idxmax() if ok[sc].notna().any() else ok[II].idxmax()
    b = impact(best, j["length"])
    b["score_domaine"] = None if pd.isna(g.loc[best, sc]) else round(float(g.loc[best, sc]), 1)
    b["label"] = f"{best} ({b['host']}), réponse {j['length']} non optimisée"
    return b


def best_region(host: str, model: str, length: str, temps_override: dict | None = None) -> dict:
    """Parmi les data centers de l'hébergeur, celui où il fait le plus frais (moins d'eau Site)."""
    ranking = []
    for dc in DATACENTERS.get(host, [{"region": "inconnue", "lat": None, "lon": None}]):
        t = (temps_override or {}).get(dc["region"])
        if t is None:
            t = get_temperature(dc["lat"], dc["lon"]) if dc["lat"] is not None else 20.0
        f = water_factor(t)
        ranking.append({"region": dc["region"], "temperature_c": round(t, 1), "facteur": round(f, 2),
                        "water_ml": impact(model, length, f)["water_ml"]})
    ranking.sort(key=lambda x: x["water_ml"])
    return {"best": ranking[0], "ranking": ranking}


def choose(j_exec: dict, j_orig: dict) -> dict:
    """j_exec = features après Régime Minceur (length=Short), j_orig = demande initiale."""
    top = ml_top(j_exec)
    for t in top:
        t.update(impact(t["modele"], j_exec["length"]))
    t1 = top[0]
    reg = best_region(t1["host"], t1["modele"], j_exec["length"])
    t1_imp = impact(t1["modele"], j_exec["length"], reg["best"]["facteur"])
    base = baseline(j_orig)
    return {"top": top, "choix": t1, "region": reg, "impact": t1_imp, "baseline": base}


def savings(imp: dict, base: dict) -> dict:
    out = {}
    for k in ("water_ml", "carbon_g", "energy_wh"):
        saved = base[k] - imp[k]
        out[k] = round(saved, 4)
        out[k.split("_")[0] + "_pct"] = round(100 * saved / base[k], 1) if base[k] else 0.0
    return out


def decompose(model: str, factor: float, j_exec: dict, j_orig: dict, base: dict) -> dict:
    """Économie = (1) choix du modèle à longueur égale + (2) Régime Minceur (longueur demandée -> Short)."""
    if j_orig["length"] == j_exec["length"] or model not in load()["catalogue"][j_orig["length"]].index:
        return {k: {"routing_pct": savings(impact(model, j_exec["length"], factor), base)[k + "_pct"],
                    "slim_pct": 0.0} for k in ("water", "carbon", "energy")}
    long_ = impact(model, j_orig["length"], factor)
    short = impact(model, j_exec["length"], factor)
    keys = {"water": "water_ml", "carbon": "carbon_g", "energy": "energy_wh"}
    return {k: {"routing_pct": round(100 * (base[c] - long_[c]) / base[c], 1),
                "slim_pct": round(100 * (long_[c] - short[c]) / base[c], 1)} for k, c in keys.items()}


def scale(saved_water_ml: float, saved_carbon_g: float, n_prompts: float, saved_energy_wh: float = 0.0) -> dict:
    """Simulateur : économies pour n_prompts, avec les facteurs d'équivalence du dataset."""
    water_kl = saved_water_ml * n_prompts / 1e6
    carbon_t = saved_carbon_g * n_prompts / 1e6
    return {
        "prompts": n_prompts,
        "water_saved_kl": round(water_kl, 3),
        "carbon_saved_tons": round(carbon_t, 3),
        "energy_saved_mwh": round(saved_energy_wh * n_prompts / 1e6, 3),
        "olympic_pools": round(water_kl / KL_PER_OLYMPIC_POOL, 4),
        "people_drinking_water_for_a_year": round(water_kl / KL_PER_PERSON_YEAR, 2),
        "atlantic_flights": round(carbon_t / TONS_CO2_PER_ATLANTIC_FLIGHT, 4),
        "households_for_a_year": round(saved_energy_wh * n_prompts / 1e9 * 913.24),
        "cars_for_a_year": round(saved_carbon_g * n_prompts / 1e9 * 217.39),
    }


if __name__ == "__main__":
    import json, sys
    from features import extract
    prompt = " ".join(sys.argv[1:]) or "Écris une fonction python qui trie une liste"
    j = extract(prompt)
    je = {**j, "length": "Short"}
    ch = choose(je, j)
    print(json.dumps({"features": j, **ch, "economies": savings(ch["impact"], ch["baseline"])},
                     indent=1, ensure_ascii=False, default=str))
