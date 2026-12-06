"""Filtre 2 : Clarification.

Détecte les questions trop vagues et propose des reformulations précises.
Aucun appel LLM (il consommerait justement ce qu'on veut économiser) : règles + modèles de phrases.
"""
import re

from config import CLARIFY_MIN_WORDS

# Mots qui ne portent pas de sujet : si la question n'a rien d'autre, elle est vague.
_FILLER = {
    "le", "la", "les", "l", "un", "une", "des", "du", "de", "d", "et", "ou", "en", "au", "aux",
    "je", "tu", "il", "elle", "on", "nous", "vous", "me", "moi", "te", "toi", "ce", "ca", "ça",
    "est", "sont", "que", "qui", "quoi", "qu", "pour", "dans", "sur", "avec", "par", "svp", "stp",
    "merci", "peux", "peut", "pouvez", "veux", "voudrais", "j", "m", "s", "t", "c", "n",
    "aide", "aider", "aidez", "explique", "expliquer", "expliquez", "dis", "dire", "donne",
    "donner", "parle", "parler", "montre", "montrer", "dit", "info", "infos", "information",
    "informations", "question", "truc", "chose", "choses", "quelque", "quelqu", "salut",
    "bonjour", "hello", "hi", "hey", "the", "a", "an", "of", "to", "help", "explain", "tell",
    "about", "please", "can", "you", "i", "something", "me",
}
_EN_HINT = {"the", "what", "how", "why", "explain", "tell", "about", "please", "help", "write"}

_TEMPLATES = {
    "fr": {
        "code": ["Écris un exemple de code commenté sur : {t}",
                 "Explique en 5 lignes comment fonctionne {t} avec un court exemple",
                 "Quelle est l'erreur typique avec {t} et comment la corriger ?"],
        "maths": ["Résous pas à pas un exercice type sur : {t}",
                  "Rappelle la formule ou le théorème essentiel sur : {t}",
                  "Donne un exemple chiffré simple sur : {t}"],
        "science": ["Explique {t} en 5 points clés",
                    "Donne une définition courte de {t} avec un exemple concret",
                    "Quelle est la différence entre {t} et un concept proche ?"],
        "general": ["Donne une définition courte de {t}",
                    "Explique {t} en 5 points clés",
                    "Donne 3 exemples concrets de {t}"],
        "nosubject": ["Explique-moi [sujet] en 5 points clés",
                      "Écris un exemple de code [langage] qui fait [objectif]",
                      "Résous pas à pas : [exercice avec ses nombres]"],
        "reason_short": "Ta question est très courte : une reformulation plus précise évite des allers-retours inutiles (donc des appels IA en plus).",
        "reason_nosubject": "Je ne vois pas de sujet précis dans ta question. Complète l'un de ces modèles :",
    },
    "en": {
        "code": ["Write a commented code example about: {t}",
                 "Explain in 5 lines how {t} works with a short example",
                 "What is the typical mistake with {t} and how do I fix it?"],
        "maths": ["Solve a typical exercise step by step about: {t}",
                  "State the key formula or theorem about: {t}",
                  "Give a simple numeric example about: {t}"],
        "science": ["Explain {t} in 5 key points",
                    "Give a short definition of {t} with a concrete example",
                    "What is the difference between {t} and a related concept?"],
        "general": ["Give a short definition of {t}",
                    "Explain {t} in 5 key points",
                    "Give 3 concrete examples of {t}"],
        "nosubject": ["Explain [topic] in 5 key points",
                      "Write [language] code that does [goal]",
                      "Solve step by step: [exercise with its numbers]"],
        "reason_short": "Your question is very short: a more precise wording avoids useless back-and-forth (and extra AI calls).",
        "reason_nosubject": "I can't see a specific subject in your question. Fill in one of these templates:",
    },
}


def analyze(prompt: str, domain: str) -> dict | None:
    """None si la question est assez précise, sinon {'raison': ..., 'suggestions': [...]}."""
    words = re.findall(r"[\w'’]+", prompt, flags=re.UNICODE)
    lowered = [w.lower() for w in words]
    lang = "en" if any(w in _EN_HINT for w in lowered) else "fr"
    tpl = _TEMPLATES[lang]

    # Une question contenant des chiffres / opérateurs (ex : « 2x+6=14 ») est déjà précise.
    if re.search(r"\d", prompt):
        return None

    topic_words = [w for w in words
                   if re.split(r"['’]", w.lower())[-1] not in _FILLER and w.lower() not in _FILLER]

    if not topic_words:                                   # « aide-moi », « explique »…
        return {"raison": tpl["reason_nosubject"], "suggestions": tpl["nosubject"]}
    if len(words) < CLARIFY_MIN_WORDS:                    # « python », « la photosynthèse »…
        topic = " ".join(topic_words)
        return {"raison": tpl["reason_short"],
                "suggestions": [t.format(t=topic) for t in tpl[domain]]}
    return None
