"""Tous les réglages d'EcoMind au même endroit."""
from pathlib import Path

BASE = Path(__file__).parent
DATA_PATH = BASE / "data" / "dataset_clean.csv"        # sortie du notebook de nettoyage

# XGBoost du notebook, exporté au format NATIF (pas de pickle : portable entre versions/OS)
ROUTER_MODEL_PATH = BASE / "data" / "router_xgb.json"     # booster (Booster.save_model)
ROUTER_META_PATH = BASE / "data" / "router_meta.json"     # encodeurs, scaler, noms des classes

# ---------------------------------------------------------------------------
# 1) Exécution sur Groq.
#    Les modèles du dataset (GPT-5, Claude, Gemini…) ne sont PAS servis par Groq, et les
#    Llama 3.x / 4 ont été retirés par Groq en 2026 (d'où les 404 « model_not_found »).
#    => Le routeur ML choisit le modèle du DATASET (c'est lui qui donne l'impact),
#       puis on exécute la requête sur un modèle Groq de la MÊME GAMME (taille).
#    Au démarrage, on lit GET /openai/v1/models : seuls les modèles vivants sont utilisés.
#    Ordre = préférence. Ajoutez un id ici si Groq en publie un nouveau.
# ---------------------------------------------------------------------------
GROQ_MODELS_BY_SIZE = {
    "Nano":   ["openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"],
    "Micro":  ["openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"],
    "Small":  ["openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"],
    "Medium": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
    "Large":  ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
}
# Budget de tokens de RÉFLEXION ajouté aux 300 tokens de réponse (modèles gpt-oss)
REASONING_BUDGET = {"low": 1024, "medium": 4096, "high": 8192}

# ---------------------------------------------------------------------------
# 2) Data centers candidats (HYPOTHÈSE : le dataset donne l'hébergeur, pas la région).
# ---------------------------------------------------------------------------
DATACENTERS = {
    "AWS": [
        {"region": "us-east-1 (Virginie)", "lat": 38.95, "lon": -77.45},
        {"region": "us-west-2 (Oregon)", "lat": 45.60, "lon": -121.20},
        {"region": "eu-west-1 (Irlande)", "lat": 53.35, "lon": -6.26},
        {"region": "eu-north-1 (Stockholm)", "lat": 59.33, "lon": 18.07},
    ],
    "Azure": [
        {"region": "East US (Virginie)", "lat": 37.37, "lon": -79.82},
        {"region": "West Europe (Pays-Bas)", "lat": 52.37, "lon": 4.90},
    ],
    "Google": [
        {"region": "us-central1 (Iowa)", "lat": 41.26, "lon": -95.86},
        {"region": "europe-north1 (Finlande)", "lat": 60.57, "lon": 27.20},
    ],
    "xAI": [{"region": "Memphis (Tennessee)", "lat": 35.15, "lon": -90.05}],
    "DeepSeek": [{"region": "Chine (hypothèse : Pékin)", "lat": 39.90, "lon": 116.40}],
    "Anthropic": [{"region": "USA (hypothèse : Virginie)", "lat": 38.95, "lon": -77.45}],
}

# ---------------------------------------------------------------------------
# 3) Heuristique météo (HYPOTHÈSE, pas une mesure) :
#    l'eau de refroidissement "Site" augmente avec la température extérieure.
#    facteur = 1 + SLOPE * (T - T_REF), borné dans [MIN, MAX]
# ---------------------------------------------------------------------------
TEMP_REF_C = 20.0
TEMP_SLOPE = 0.04
TEMP_FACTOR_MIN = 0.7
TEMP_FACTOR_MAX = 2.0
DEFAULT_TEMP_C = 20.0          # si Open-Meteo est injoignable
WEATHER_CACHE_SECONDS = 600

# ---------------------------------------------------------------------------
# 4) Régime Minceur : on exécute en « Short » (300 tokens de réponse).
#    La baseline = modèle le plus performant du domaine, à la longueur DEMANDÉE, sans optimisation
#    (même définition que la fonction router() du notebook).
# ---------------------------------------------------------------------------
TARGET_LENGTH = "Short"
MAX_TOKENS = 300
LENGTHS = ["Short", "Medium", "Long", "Extra Long"]

# Conversions (identiques au dataset / notebook)
KL_PER_OLYMPIC_POOL = 2500.0
KL_PER_PERSON_YEAR = 1.2
TONS_CO2_PER_ATLANTIC_FLIGHT = 60.0

# ---------------------------------------------------------------------------
# 6) Filtre 1 (Cache RAG) et filtre 2 (Clarification)
# ---------------------------------------------------------------------------
CACHE_PATH = BASE / "data" / "rag_cache.json"
CACHE_THRESHOLD = 0.70          # similarité minimale pour réutiliser une réponse
CACHE_MAX_ENTRIES = 500
CLARIFY_MIN_WORDS = 3           # en dessous : question jugée trop vague
