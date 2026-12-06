"""Filtre 3 : Régime Minceur + détection du domaine."""
import re
from config import MAX_TOKENS

_DOMAINS = {
    "code": r"\b(code|coder|python|javascript|java|js|html|css|sql|bug|fonction|function|script|"
            r"algorithme|algorithm|api|class|classe|regex|debug|compile|erreur|error|programme|"
            r"program|git|react|node)\b",
    "maths": r"(?:\b(?:math|maths|calcul|calculer|équation|equation|intégrale|integral|dérivée|"
             r"derivative|probabilité|probability|matrice|matrix|théorème|theorem|résoudre|solve|"
             r"algèbre|géométrie|geometry|somme)\b)|(?:\d+\s*[\+\-\*/\^]\s*\d+)",
    "science": r"\b(physique|physics|chimie|chemistry|biologie|biology|science|atome|atom|molécule|"
               r"molecule|cellule|cell|énergie|energy|quantique|quantum|gravité|gravity|adn|dna|"
               r"astronomie|planète|planet)\b",
}


def detect_domain(prompt: str) -> str:
    p = prompt.lower()
    scores = {d: len(re.findall(rx, p)) for d, rx in _DOMAINS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


def slim_prompt(prompt: str) -> str:
    """Nettoie le prompt et force une réponse concise."""
    clean = re.sub(r"\s+", " ", prompt).strip()
    instruction = ("Réponds dans la langue de la question, de façon concise et directe "
                   f"(environ 150 mots maximum, {MAX_TOKENS} tokens au plus), "
                   "sans introduction ni conclusion inutile.")
    return f"{clean}\n\n{instruction}"