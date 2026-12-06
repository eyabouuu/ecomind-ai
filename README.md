# 🌱 EcoMind — Think smarter. Consume less.

> Projet réalisé pour le hackathon **MindShift 3.0** (GDSC ENET'Com, 5–6 décembre 2026).
> Thème : rendre l'usage des grands modèles de langage (LLM) plus durable.

## 1. Le problème

Chaque requête envoyée à un LLM consomme de l'**énergie**, de l'**eau** (refroidissement des data centers)
et émet du **CO₂**. Aujourd'hui, la plupart des utilisateurs envoient toutes leurs questions au plus gros
modèle, avec le mode « raisonnement » activé et des réponses longues, même pour une question simple.

**EcoMind** se place entre l'utilisateur et le LLM : il choisit, pour chaque question, le modèle
**juste suffisant**, et affiche les économies réalisées par rapport à une baseline sans optimisation.

## 2. Comment ça marche (pipeline)

```
Question de l'utilisateur
   ▼
① Cache sémantique (RAG)       → question déjà posée ? on réutilise la réponse (0 appel LLM)
② Clarification                → question trop vague ? on demande une précision
③ Régime Minceur               → prompt raccourci, réponse limitée à « Short » (300 tokens)
④ Extraction de features       → domaine, difficulté, raisonnement, longueur… (10 features)
⑤ Routeur ML (XGBoost)         → modèle du dataset le moins coûteux qui garde la qualité
⑥ Météo en direct (Open-Meteo) → corrige l'eau de refroidissement selon la température
⑦ Exécution via l'API Groq     → modèle Groq de la même gamme de taille
   ▼
Réponse + économies (énergie, eau, CO₂) vs baseline + simulateur Tunisie / Monde
```

**Baseline** = le modèle le plus performant du domaine, à la longueur demandée, sans optimisation.

## 3. Structure du dépôt

```
ecomind-ai/
├── backend/          API FastAPI (sert aussi le site web)
│   ├── main.py       routes /api/route, /api/simulate, /api/health…
│   ├── features.py   extraction des 10 features
│   ├── router.py     routeur XGBoost + impact lu dans le dataset
│   ├── cache.py      cache sémantique
│   ├── clarifier.py  questions trop vagues
│   ├── optimizer.py  raccourcissement du prompt
│   ├── weather.py    température en direct (Open-Meteo)
│   ├── groq_client.py appel API Groq
│   ├── config.py     réglages et hypothèses
│   ├── data/         dataset nettoyé + modèle XGBoost
│   └── .env.example  modèle du fichier de clé
├── web/              interface web
├── extension/        extension Chrome
├── notebook/         nettoyage + entraînement du routeur
├── requirements.txt
└── LICENSE           MIT
```

## 4. Installation et lancement

Prérequis : Python 3.10+ et une clé Groq gratuite (https://console.groq.com/keys).

```bash
git clone https://github.com/eyabouuu/ecomind-ai.git
cd ecomind-ai/backend
python -m venv venv
venv\Scripts\activate          # Windows  (source venv/bin/activate sous Linux/macOS)
pip install -r requirements.txt
copy .env.example .env         # puis mettre GROQ_API_KEY=gsk_...
uvicorn main:app --reload --port 8000
```

Ouvrir **http://localhost:8000**. Le terminal affiche `Clé Groq : trouvée` et `Routeur : XGBoost`.
Sans clé : mode démo (routage et chiffres réels, pas de réponse texte).

**Extension Chrome :** `chrome://extensions` → Mode développeur → Charger l'extension non empaquetée → dossier `extension/`.

## 5. Tester

| Vérification | URL / commande |
|---|---|
| Backend | http://localhost:8000/api/health |
| Modèles Groq | http://localhost:8000/api/groq/models |
| Routage | http://localhost:8000/docs → `POST /api/route` |

## 6. Données (Data disclosure)

| Source | Usage |
|---|---|
| `master_environmental_dataset.csv` (hackathon, 59 926 × 109) | énergie, eau, CO₂, benchmarks |
| Open-Meteo (externe) | température près des data centers |
| API Groq (externe) | génération de la réponse (gpt-oss-20b / 120b) |

Reproduire : exécuter `notebook/EcoMind_nettoyage_modelisation.ipynb` (nettoyage, imputation, entraînement XGBoost).

## 7. Résultats

- Routeur XGBoost : accuracy 0,998, F1 macro 0,997, top-3 accuracy 1,000.
- Gain moyen vs baseline : **énergie −41,9 %**, **eau −32,0 %**, **CO₂ −39,6 %**, pour −7,7 points de score.

## 8. Limites

- Le routeur apprend une **règle** (le modèle le plus sobre qui atteint le seuil de qualité) : sa précision montre qu'il reproduit la règle, pas la qualité réelle des réponses.
- L'impact affiché est celui du modèle du dataset ; la réponse vient d'un modèle Groq de même gamme.
- Les régions des data centers et l'effet météo sont des **hypothèses**.
- Cache : seuil de similarité 0,70.

## 🎬 Démonstration & Présentation

* **Vidéo de démonstration :** [Voir la démo vidéo] https://drive.google.com/file/d/1opJl2PzYMTWwY0f_bQwKYGBVempw6Q2c/view?usp=sharing
* presneation canva : https://www.canva.com/design/DAHc7XaYOmY/Gs53ftTxaVVZXpmT0UE0og/edit


## 9. Équipe
MindShift 3.0 — GDSC ENET'Com. *(ajoutez vos noms)*

## 10. Licence
MIT — voir [LICENSE](LICENSE).
