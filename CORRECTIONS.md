# EcoMind : corrections (6 déc. 2026)

## 1. Erreur Groq 404 « model_not_found »
Cause : Groq a **retiré** les 4 modèles Llama de `GROQ_MODEL_MAP` (Maverick mars 2026, Scout juillet 2026,
llama-3.3-70b et llama-3.1-8b le 16 août 2026, offres free/developer). Ce n'était pas la clé.
Correction (`groq_client.py`) : au démarrage, l'app lit `GET /openai/v1/models` et n'utilise que les modèles
vivants. Exécution par gamme de taille (`config.GROQ_MODELS_BY_SIZE`) :
Nano/Micro/Small → `openai/gpt-oss-20b`, Medium/Large → `openai/gpt-oss-120b` (repli : `qwen/qwen3.8-27b`).
« Think or not » : `reasoning_effort` (low/medium/high) vient des features.
Diagnostic : `python list_models.py` ou http://localhost:8000/api/groq/models

## 2. Branchement sur le dataset préparé + routeur ML
- `data/dataset_clean.csv` + le XGBoost du notebook remplacent `clean_dataset.csv`.
- v2 : le XGBoost n'est plus un pickle joblib (erreur « input stream corrupted » sous Windows / Python 3.14).
  Il est exporté au format natif : `data/router_xgb.json` (booster) + `data/router_meta.json` (encodeurs,
  scaler, classes). Probabilités identiques au pipeline d'origine (testé sur 400 combinaisons, écart 0).
  scikit-learn n'est plus nécessaire. Si le modèle ne se charge pas, l'app démarre quand même avec la
  règle oracle du notebook (`Routeur : règle (repli)` dans la console).
- Vérifier l'intégrité : `certutil -hashfile data\router_xgb.json SHA256` doit donner la valeur de `data/SHA256SUMS.txt`.
- `features.py` : extrait les 10 features (format JSON d'Eya) par règles. L'extracteur LLM d'Eya peut
  remplacer `extract()` ou envoyer son JSON : `POST /api/route {"prompt": "...", "features": {...}}`.
- `router.py` : XGBoost → top-3 des modèles du dataset (garde-fous contexte/image, dernier relevé),
  impact LU dans le dataset, eau Site corrigée par la météo, baseline = meilleur modèle du domaine
  à la longueur demandée sans optimisation (même règle que le notebook).
- Impact affiché = modèle du dataset ; réponse générée par le modèle Groq de même gamme (dit dans l'UI).

## Installation
    cd backend
    python -m venv venv && venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env   (mettre GROQ_API_KEY)
    uvicorn main:app --reload --port 8000

## v3 : réponse vide sur les questions « difficiles » (ex : démonstration)
Les modèles gpt-oss réfléchissent avant de répondre ; avec raisonnement « high », la réflexion pouvait
consommer tout le budget de tokens -> réponse vide. Correction : budget de réflexion plus grand
(low 1024 / medium 4096 / high 8192), relance automatique en effort « low » si la réponse est vide,
mention si la réponse est coupée. Chaque appel affiche dans le terminal :
`[Groq] <modèle> finish=<stop|length> tokens_sortie=… longueur_réponse=…`

## v4 : extension Chrome + clé Groq
- La clé est lue dans `backend/.env` (chemin absolu), quel que soit le dossier d'où on lance uvicorn.
  Au démarrage le terminal affiche `Clé Groq : trouvée (gsk_…xxxx)` ou explique ce qui manque.
  Pièges Windows : fichier nommé `.env.txt`, ou `.env` oublié en remplaçant le dossier.
- Mode démo (sans clé) : le modèle choisi et les chiffres restent réels (routeur + dataset), seule la
  réponse texte manque.
- Pourcentages affichés avec 1 décimale (99,5 % s'affichait « −100 % »).
- Extension 1.1.0 : affiche modèle du dataset, modèle Groq, routeur, énergie vs baseline (nommée),
  avertit si le backend est ancien ou si la clé manque, ignore les réponses mémorisées par l'ancienne version.
  Après remplacement du dossier : chrome://extensions -> bouton ⟳ « Recharger » sur EcoMind.
