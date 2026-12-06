"""Affiche les modèles accessibles avec votre clé Groq.  Usage : python list_models.py"""
from groq_client import live_models, candidates
from config import GROQ_MODELS_BY_SIZE

live = live_models(force=True)
print("Modèles visibles :", *sorted(live or []), sep="\n  ")
for size in GROQ_MODELS_BY_SIZE:
    c = candidates(size)
    print(f"{size:7s} -> {c[0] if c else 'AUCUN (ajoutez un id dans config.GROQ_MODELS_BY_SIZE)'}")
