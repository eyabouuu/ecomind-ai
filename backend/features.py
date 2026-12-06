"""Extraction des 10 features attendues par le routeur ML (format JSON d'Eya).

{domaine, sous_domaine, difficulte, raisonnement, effort_raisonnement, length,
 besoin_fiabilite, urgence, tokens_entree, modalite}

Version par RÈGLES (mots-clés), sans appel LLM : instantanée et 0 mL d'eau.
👉 Pour brancher l'extracteur LLM d'Eya : remplacer le corps de `extract()`
   (il doit renvoyer le même dict), ou envoyer directement son JSON dans
   POST /api/route  {"prompt": "...", "features": {...}}.
"""
import re
import unicodedata


def _n(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _has(p: str, words: str) -> bool:
    return re.search(words, p) is not None


DOMAINS = {
    "code": r"\b(code|coder|python|javascript|java|js|html|css|sql|bug|fonction|function|script|algorithme|"
            r"algorithm|api|classe|class|regex|debug|compile|programme|program|git|react|node|bash|shell|"
            r"docker|linux|terminal|numpy|pandas)\b",
    "maths": r"(\b(math|maths|calcul|calculer|equation|integrale|integral|derivee|derivative|probabilite|"
             r"probability|matrice|matrix|theoreme|theorem|resoudre|resous|solve|algebre|geometrie|somme|"
             r"limite|suite|fraction|racine|irrationnel\w*|preuve|nombre premier|pgcd|ppcm|statistique|moyenne)\b)|(\d+\s*[\+\-\*/\^=]\s*\d+)",
    "science": r"\b(physique|physics|chimie|chemistry|biologie|biology|science|atome|atom|molecule|cellule|"
               r"energie|energy|quantique|quantum|gravite|gravity|adn|dna|astronomie|planete|planet|force|"
               r"vitesse|photosynthese|electron)\b",
    "agent": r"\b(agent|automatise|automatiser|workflow|outil externe|tool call|planifie les etapes)\b",
}
LOWER_PRIORITY = ["agent"]


def extract(prompt: str) -> dict:
    p = _n(prompt)
    words = len(p.split())
    tokens = max(1, round(len(prompt) / 4))            # ≈ 4 caractères par token

    # --- domaine ---
    scores = {d: len(re.findall(rx, p)) for d, rx in DOMAINS.items()}
    dom = max(scores, key=lambda d: (scores[d], d not in LOWER_PRIORITY))
    dom = dom if scores[dom] > 0 else "general"
    if tokens > 8000 or _has(p, r"\b(ce document|ce rapport|ce pdf|resume (ce|le) (texte|document))\b"):
        dom = "long_document"

    # --- sous-domaine ---
    if dom == "code":
        if _has(p, r"\b(bash|shell|terminal|commande|docker|linux|git)\b"):
            sd = "terminal"
        elif _has(p, r"\b(numpy|scipy|simulation|numerique|scientifique)\b"):
            sd = "scientifique"
        elif _has(p, r"\b(algorithme|algorithm|complexite|graphe|recursi\w*|dynamique|optimis\w*|tri rapide|dijkstra)\b"):
            sd = "algo"
        else:
            sd = "simple"
    elif dom == "science":
        sd = "physique" if _has(p, r"\b(physique|physics|force|gravite|vitesse|quantique|electron|energie)\b") else "autre"
    elif dom == "general":
        if _has(p, r"\b(traduis|traduire|reformule|corrige|resume|format|liste|ecris un mail|translate|rewrite)\b"):
            sd = "instruction"
        elif _has(p, r"\b(rapport|strategie|business|client|entreprise|cv|presentation|plan d.action|budget|marketing)\b"):
            sd = "tache_pro"
        else:
            sd = "connaissance"
    else:
        sd = "aucun"

    # --- difficulté / raisonnement ---
    hard_kw = _has(p, r"\b(demontre|prouve|prove|optimise|complexite|analyse|compare|architecture|"
                      r"pas a pas|step by step|justifie|pourquoi|why|concois|design)\b")
    difficile = hard_kw or words > 60 or dom in ("long_document", "agent")
    raisonnement = dom == "maths" or difficile
    if not raisonnement:
        effort = "minimal"
    elif _has(p, r"\b(demontre|prouve|prove|olympiade|concours)\b") or (difficile and dom == "maths"):
        effort = "high"
    elif difficile:
        effort = "medium"
    else:
        effort = "low"

    # --- longueur de réponse DEMANDÉE (avant Régime Minceur) ---
    if dom == "long_document":
        length = "Extra Long"
    elif _has(p, r"\b(en detail|detaille|complet|exhaustif|rapport|dissertation|long)\b"):
        length = "Long"
    elif _has(p, r"\b(court|bref|breve|en une phrase|rapidement|oui ou non|short)\b") or words <= 8:
        length = "Short"
    else:
        length = "Medium"

    return {
        "domaine": dom,
        "sous_domaine": sd,
        "difficulte": "difficile" if difficile else "facile",
        "raisonnement": bool(raisonnement),
        "effort_raisonnement": effort,
        "length": length,
        "besoin_fiabilite": _has(p, r"\b(medical|medicament|sante|juridique|loi|contrat|finance|banque|"
                                    r"production|securite|fiable|exact|critique|diagnostic)\b"),
        "urgence": _has(p, r"\b(urgent|vite|rapidement|asap|tout de suite|immediatement)\b"),
        "tokens_entree": tokens,
        "modalite": "texte",
    }
