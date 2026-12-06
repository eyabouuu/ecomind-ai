"""Appel à l'API Groq (compatible OpenAI) + choix automatique d'un modèle Groq VIVANT."""
import os
import time

import httpx
from dotenv import load_dotenv

from config import BASE, GROQ_MODELS_BY_SIZE, MAX_TOKENS, REASONING_BUDGET

# La clé est lue dans backend/.env (à côté de ce fichier), PAS dans le dossier d'où on lance uvicorn.
# On accepte aussi un .env à la racine du projet (ecomind/.env).
ENV_FILES = [BASE / ".env", BASE.parent / ".env"]
for _f in ENV_FILES:
    if _f.exists():
        load_dotenv(_f, override=False)
API = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
DEMO_PREFIX = "[MODE DÉMO"

_live: set[str] | None = None       # ids renvoyés par GET /models
_live_at = 0.0
DEAD: dict[str, str] = {}            # id -> erreur Groq (404 pendant la session)


def _key() -> str | None:
    k = (os.getenv("GROQ_API_KEY") or "").strip().strip('"').strip("'")
    return k if k.startswith("gsk_") else None


def key_status() -> str:
    """Message lisible pour le terminal et /api/health (sans jamais afficher la clé)."""
    k = _key()
    if k:
        return f"trouvée (gsk_…{k[-4:]})"
    found = [str(f) for f in ENV_FILES if f.exists()]
    if not found:
        return f"ABSENTE : créez le fichier {ENV_FILES[0]} avec la ligne GROQ_API_KEY=gsk_..."
    return (f"ABSENTE ou invalide dans {found[0]} : la ligne doit être exactement "
            "GROQ_API_KEY=gsk_... (sans espace, et le fichier doit s'appeler .env, pas .env.txt)")


def live_models(force: bool = False) -> set[str] | None:
    """Liste des modèles accessibles avec CETTE clé (cache 1 h). None si l'appel échoue."""
    global _live, _live_at
    if not _key():
        return None
    if _live is not None and not force and time.time() - _live_at < 3600:
        return _live
    try:
        r = httpx.get(f"{API}/models", headers={"Authorization": f"Bearer {_key()}"}, timeout=10)
        r.raise_for_status()
        _live = {m["id"] for m in r.json()["data"]}
        _live_at = time.time()
    except httpx.HTTPStatusError as e:
        # 401 = clé invalide : inutile d'aller plus loin
        raise RuntimeError(f"Groq /models -> {e.response.status_code} {e.response.text[:200]}") from e
    except Exception:
        _live = None                 # réseau KO : on essaiera les ids dans l'ordre
    return _live


def candidates(size: str) -> list[str]:
    """Modèles Groq à essayer pour une gamme de taille du dataset, du préféré au moins préféré."""
    prefs = GROQ_MODELS_BY_SIZE.get(size, GROQ_MODELS_BY_SIZE["Medium"])
    live = live_models()
    out = [m for m in prefs if m not in DEAD and (live is None or m in live)]
    if not out and live:             # aucun préféré vivant : n'importe quel modèle de chat
        out = sorted(m for m in live if m not in DEAD and not any(
            x in m for x in ("whisper", "guard", "orpheus", "tts", "safeguard")))
    return out


def _payload(model: str, prompt: str, effort: str | None) -> dict:
    p = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.3}
    if model.startswith("openai/gpt-oss"):
        # « Think or not » : effort de raisonnement issu des features. Les tokens de réflexion
        # comptent dans max_completion_tokens, d'où le budget en plus des 300 de réponse.
        e = effort if effort in REASONING_BUDGET else "low"
        p.update(reasoning_effort=e, include_reasoning=False,
                 max_completion_tokens=MAX_TOKENS + REASONING_BUDGET[e])
    else:
        p["max_tokens"] = MAX_TOKENS
    return p


async def _call(client, model: str, prompt: str, effort: str | None):
    r = await client.post(f"{API}/chat/completions",
                          headers={"Authorization": f"Bearer {_key()}"},
                          json=_payload(model, prompt, effort))
    return r


def _extract(r) -> tuple[str, str]:
    """(texte de la réponse, finish_reason). Log console pour comprendre une réponse vide."""
    data = r.json()
    ch = data["choices"][0]
    msg = ch.get("message") or {}
    content = (msg.get("content") or "").strip()
    usage = data.get("usage") or {}
    print(f"[Groq] {data.get('model')} finish={ch.get('finish_reason')} "
          f"tokens_sortie={usage.get('completion_tokens')} longueur_réponse={len(content)}")
    return content, ch.get("finish_reason") or ""


async def ask_groq(size: str, prompt: str, effort: str | None = None) -> tuple[str, str]:
    """Renvoie (réponse, id Groq utilisé). Essaie les modèles de la gamme jusqu'à ce qu'un marche."""
    if not _key():
        return (DEMO_PREFIX + f" : clé Groq {key_status()}. Aucune réponse générée ; "
                "le choix du modèle et les chiffres d'impact ci-dessous sont, eux, réels (dataset).]", "non appelé")
    tried = []
    async with httpx.AsyncClient(timeout=90.0) as client:
        for model in candidates(size):
            r = await _call(client, model, prompt, effort)
            if r.status_code == 404 or "model_decommissioned" in r.text or "model_not_found" in r.text:
                DEAD[model] = f"{r.status_code} {r.text[:150]}"
                tried.append(f"{model} -> {DEAD[model]}")
                continue
            r.raise_for_status()
            content, finish = _extract(r)
            # Modèle « reasoning » : si toute la place est partie dans la réflexion, la réponse est vide.
            # On relance une fois avec un effort de réflexion plus faible.
            if not content and effort != "low":
                r = await _call(client, model, prompt, "low")
                r.raise_for_status()
                content, finish = _extract(r)
            if not content:
                content = ("(Le modèle n'a pas produit de réponse : toute la place a servi à la réflexion. "
                           "Reformulez plus simplement ou réessayez.)")
            elif finish == "length":
                content += "\n\n[… réponse coupée : limite de longueur atteinte (Régime Minceur)]"
            return content, model
    live = live_models() or set()
    raise RuntimeError("Aucun modèle Groq utilisable. Essayés : " + (" | ".join(tried) or "aucun")
                       + f". Modèles visibles avec votre clé : {sorted(live) or 'aucun'}")
