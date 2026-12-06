"""Filtre 1 : Cache RAG local.

Si une question similaire (>= CACHE_THRESHOLD) a déjà été posée, on renvoie la réponse
enregistrée : aucun appel LLM, donc 0 mL d'eau. Tout est local (aucune dépendance en plus).

Similarité = cosinus entre des vecteurs de mots + trigrammes de caractères
(robuste aux accents, pluriels et petites fautes).
Garde-fou : deux questions qui ne contiennent pas les mêmes nombres ne sont JAMAIS
considérées comme similaires (« 2x+6=14 » ≠ « 2x+6=15 »).
"""
import json
import math
import re
import threading
import time
import unicodedata
from collections import Counter

from config import CACHE_PATH, CACHE_THRESHOLD, CACHE_MAX_ENTRIES

_lock = threading.Lock()
_entries: list[dict] | None = None

_STOP = {
    # français
    "le", "la", "les", "l", "un", "une", "des", "du", "de", "d", "et", "ou", "en", "au", "aux",
    "je", "tu", "il", "elle", "on", "nous", "vous", "me", "moi", "te", "toi", "se", "ce", "ca",
    "est", "sont", "que", "qui", "quoi", "qu", "quel", "quelle", "quels", "quelles", "pour",
    "dans", "sur", "avec", "par", "svp", "stp", "merci", "peux", "peut", "pouvez", "pourrais",
    "pourriez", "veux", "voudrais", "s", "t", "j", "m", "n", "c", "a", "as",
    # anglais
    "the", "a", "an", "of", "to", "in", "is", "are", "and", "or", "for", "with", "on", "me",
    "please", "can", "could", "you", "i", "what", "how", "do", "does",
}


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _numbers(text: str) -> frozenset:
    return frozenset(re.findall(r"\d+(?:[.,]\d+)?", text))


def _features(text: str) -> Counter:
    words = [w for w in re.findall(r"[a-z0-9]+", _norm(text)) if w not in _STOP]
    feats: Counter = Counter(words)
    joined = " ".join(words)
    for i in range(len(joined) - 2):
        feats["#" + joined[i:i + 3]] += 0.5
    return feats


def _cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def similarity(p1: str, p2: str) -> float:
    if _numbers(p1) != _numbers(p2):
        return 0.0
    return _cosine(_features(p1), _features(p2))


# ---------------------------------------------------------------- stockage
def _load() -> list[dict]:
    global _entries
    if _entries is None:
        try:
            _entries = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            _entries = []
    return _entries


def _save() -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(_entries, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(CACHE_PATH)


def lookup(prompt: str) -> dict | None:
    """Retourne {'score': 0.xx, 'entry': {...}} si une question assez proche existe."""
    with _lock:
        best, best_score = None, 0.0
        for e in _load():
            s = similarity(prompt, e["prompt"])
            if s > best_score:
                best, best_score = e, s
        if best is None or best_score < CACHE_THRESHOLD:
            return None
        best["hits"] = best.get("hits", 0) + 1
        _save()
        return {"score": round(best_score, 3), "entry": dict(best)}


def store(prompt: str, answer: str, meta: dict) -> None:
    """Enregistre une nouvelle réponse (remplace une entrée identique)."""
    with _lock:
        entries = _load()
        key = _norm(prompt).strip()
        entries[:] = [e for e in entries if _norm(e["prompt"]).strip() != key]
        entries.append({"prompt": prompt, "answer": answer, "ts": int(time.time()),
                        "hits": 0, **meta})
        del entries[:-CACHE_MAX_ENTRIES]
        _save()


def stats() -> dict:
    with _lock:
        es = _load()
        return {"entries": len(es), "hits": sum(e.get("hits", 0) for e in es),
                "threshold": CACHE_THRESHOLD}


def clear() -> None:
    with _lock:
        _load().clear()
        _save()
