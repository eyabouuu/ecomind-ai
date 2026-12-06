# 🌱 EcoMind — Think smarter. Consume less.

EcoMind est un **système intelligent de routage et d'optimisation des requêtes IA**. Son but : réduire fortement la consommation d'**eau, d'énergie et de carbone** des LLMs, en limitant la perte de qualité.

Quand un utilisateur écrit un prompt, EcoMind :
- évite l'appel à l'IA quand c'est possible (cache),
- compresse le prompt pour obtenir une réponse courte,
- choisit le modèle et le data center les moins gourmands (dataset + météo en direct),
- affiche l'économie réalisée par rapport à une requête standard.

---

## Notre architecture : deux niveaux d'usage

| | **Niveau développeur / entreprise** | **Niveau grand public (web)** |
|---|---|---|
| **Outil** | Proxy API / MCP Skill | Plugin navigateur (Chrome) |
| **Fonctionnement** | Le routage vers le data center et le modèle le plus « frais » est **100 % automatique et transparent** : l'application appelle EcoMind au lieu d'appeler directement un LLM. | Le plugin agit comme un **GPS écologique** : il compresse le prompt et envoie la question à EcoMind en un clic, qui répond avec l'option la moins gourmande en eau. |
| **État dans ce projet** | Le backend (`POST /api/route`) est la base de ce proxy. L'emballage MCP Skill reste à développer. | Disponible dans le dossier `extension/` (popup + widget sur ChatGPT, Claude, Gemini). |

Dans les deux cas, **toute l'intelligence est dans le backend**. Le plugin ne contient ni dataset ni clé Groq.

```
 Utilisateur web ──► Plugin Chrome ──┐
                                      ├──►  Backend EcoMind (FastAPI)  ──►  API Groq
 App / entreprise ─► Proxy API / MCP ─┘      (pipeline en 4 étapes)
```

---

## Comment ça marche : le pipeline en 4 étapes

1. **Cache RAG** : l'application vérifie d'abord si une question similaire (similarité ≥ 70 %) existe déjà dans l'historique local. Si oui, elle renvoie la réponse tout de suite, **sans appeler aucun LLM (0 mL d'eau)**.
   Garde-fou : deux questions avec des nombres différents ne sont jamais considérées comme similaires (`2x+6=14` ≠ `2x+6=15`).

2. **Clarification** : si la question est nouvelle mais trop vague, l'application propose des reformulations précises pour éviter les allers-retours inutiles. Elle fonctionne avec des règles, sans appel IA, car un appel IA consommerait justement ce qu'on veut économiser.

3. **Régime minceur (optimisation du prompt)** : elle ajoute une consigne pour obtenir une réponse concise, et cible la catégorie **Short (300 tokens)** au lieu de **Long (1 500 tokens)**.

4. **Routage intelligent (dataset + météo en direct)** :
   - détecte le **domaine** de la question : Code, Maths, Science ou Général ;
   - filtre le dataset (`master_environmental_dataset.csv`) pour ne garder que les modèles performants dans ce domaine (au moins la médiane de qualité) ;
   - croise avec la **météo en temps réel** des data centers (API Open-Meteo) pour éviter ceux qui surchauffent ;
   - sélectionne le couple **Modèle + Host** au plus faible impact, selon :
     - `Mean Combined Water (Site & Source, mL)`
     - `Mean Combined Carbon (gCO2e)`
     - `Mean Combined Energy (Wh)`
   - exécute la réponse via l'**API gratuite Groq** ;
   - enregistre la nouvelle réponse dans le **cache RAG** ;
   - affiche la **comparaison chiffrée** avec une **Baseline** (gros modèle Large, prompt Long, sans optimisation).

Un **simulateur d'impact à grande échelle (Tunisie et Monde)** utilise les équivalences du dataset : **piscines olympiques**, **eau potable annuelle par habitant**, **vols transatlantiques**.

---

## Structure du projet

```
ecomind/
├── master_environmental_dataset.csv   # dataset officiel brut
├── web/                               # le site (HTML, CSS, JS)
├── extension/                         # plugin Chrome (niveau grand public)
└── backend/                           # serveur FastAPI (le cœur)
    ├── main.py            # API + pipeline
    ├── config.py          # réglages : modèles Groq, data centers, seuils
    ├── router.py          # choix du modèle + calcul d'impact + baseline
    ├── cache.py           # étape 1 : cache RAG
    ├── clarifier.py       # étape 2 : clarification
    ├── optimizer.py       # étape 3 : prompt court + détection du domaine
    ├── weather.py         # météo en direct (Open-Meteo)
    ├── groq_client.py     # appel à l'API Groq
    ├── prepare_data.py    # nettoie le dataset brut
    ├── data/clean_dataset.csv   # dataset nettoyé lu par l'app
    ├── requirements.txt
    └── .env               # ta clé Groq (à ne jamais partager)
```

---

## Installation

### 1. Environnement Python

```bash
cd ecomind/backend
python -m venv venv

# Windows
venv\Scripts\activate
# Mac / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Clé Groq

Crée un fichier `.env` dans `ecomind/backend/` :

```
GROQ_API_KEY=ta_cle_ici
```

Clé gratuite sur https://console.groq.com. Sans clé, l'app tourne en **mode démo** (réponse factice).

> ⚠️ Ne partage jamais ton `.env` (ni dans un zip, ni sur GitHub). Si ta clé a fuité, régénère-la.

### 3. Préparer le dataset (une seule fois)

```bash
python prepare_data.py ../dataset_clean.csv
```

Ça crée `data/clean_dataset.csv`. Si ce fichier existe déjà, tu peux passer cette étape.

### 4. Lancer

```bash
uvicorn main:app --reload --port 8000
```

Ouvre **http://localhost:8000**.

---

## Le site web

- **Accueil** : statistiques de la dernière réponse (eau, énergie, carbone, tokens).
- **EcoChat** : poser une question, voir la réponse, le modèle, le data center et le tableau d'économies.
- **Analytics** : comparaison avec la Baseline.
- **Impact Global** : simulateur Tunisie / Monde avec les équivalences.

---

## Plugin Chrome (grand public)

1. Lance le backend (`uvicorn main:app --port 8000`).
2. Ouvre `chrome://extensions` et active le **mode développeur**.
3. Clique sur **Charger l'extension non empaquetée** et choisis le dossier `extension/`.
4. Épingle l'icône EcoMind.

Utilisation :
- **Popup** : poser une question, voir la réponse, les économies et le simulateur.
- **Widget sur ChatGPT, Claude, Gemini** : un bouton feuille en bas à droite reprend le texte tapé, l'envoie à EcoMind et affiche la réponse optimisée avec les économies.

Pour utiliser un backend en ligne : popup → engrenage → saisir l'URL du serveur.

---

## Modèles Groq utilisés

Groq a retiré les modèles Llama en 2026. L'app utilise maintenant :

| Modèle Groq appelé | Modèle du dataset utilisé pour estimer l'impact |
|---|---|
| `openai/gpt-oss-120b` | `o4-mini (high)` |
| `openai/gpt-oss-20b` | `o3-mini (high)` |

Les modèles gpt-oss ne sont pas dans le dataset : l'impact est donc **estimé** avec un modèle équivalent, pas mesuré directement. Pour changer de modèle, modifie `GROQ_MODEL_MAP` dans `config.py` (liste officielle : https://console.groq.com/docs/models). Le serveur vérifie aussi seul quels modèles existent encore.

---

## API

| Route | Rôle |
|---|---|
| `POST /api/route` | Pose une question (`{"prompt": "...", "skip_clarify": false}`) |
| `GET /api/simulate` | Simulateur d'impact à grande échelle |
| `GET /api/cache` | Statistiques du cache |
| `DELETE /api/cache` | Vide le cache |
| `POST /api/models/reset` | Réessaie les modèles mis de côté |
| `GET /api/health` | Vérifie que le serveur tourne |

---

## Problèmes fréquents

- **« Groq a refusé tous les modèles »** : les modèles de `GROQ_MODEL_MAP` n'existent plus. Vérifie la console Groq et mets à jour `config.py`.
- **Réponse « MODE DÉMO »** : la clé `GROQ_API_KEY` manque dans `.env`.
- **« Hors ligne » sur le site** : le serveur n'est pas lancé.
- **Vieille réponse qui revient** : supprime `backend/data/rag_cache.json` ou appelle `DELETE /api/cache`.
- **Le widget n'apparaît pas sur un site de chat** : ces sites changent souvent leur HTML (voir `SELECTORS` dans `extension/content.js`).

---

## Limites à connaître

- L'impact est **estimé** d'après le dataset, pas mesuré en direct.
- Le facteur météo est une **heuristique** (plus il fait chaud, plus l'eau de refroidissement augmente).
- Les régions des data centers sont des **hypothèses** (le dataset donne l'hébergeur, pas la région).
- Le modèle choisi est moins puissant qu'un très gros modèle : à réserver aux questions qui n'ont pas besoin d'un gros modèle.
- Le plugin ne force pas ChatGPT ou Claude à changer de modèle : il envoie la question à EcoMind (Groq).
