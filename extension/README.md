# Extension Chrome EcoMind

## Installation (mode développeur)
1. Lancer le backend :  `cd backend` puis `uvicorn main:app --port 8000`
2. Ouvrir `chrome://extensions` et activer **Mode développeur** (en haut à droite).
3. Cliquer **Charger l'extension non empaquetée** et choisir ce dossier `extension/`.
4. Épingler l'icône EcoMind dans la barre du navigateur.

## Utilisation
- **Popup** : clic sur l'icône → poser une question → réponse + économies + simulateur Tunisie / Monde.
- **Widget sur ChatGPT, Claude, Gemini** : un bouton feuille en bas à droite. Il reprend le texte tapé dans la page,
  l'envoie à EcoMind et affiche la réponse optimisée avec les économies.

## Architecture
```
extension/
├── manifest.json   permissions, popup, scripts injectés
├── background.js   SEUL fichier qui parle au backend (service worker)
├── shared.js       formatage + envoi des messages (popup et widget)
├── popup.*         interface du popup
└── content.js      widget injecté dans les sites de chat (Shadow DOM)
```
Une page https ne peut pas appeler `http://localhost` : tout passe par `background.js`.
Le plugin ne contient ni dataset ni clé Groq : l'analyse et le routage restent dans le backend.

## Changer l'adresse du backend (démo en ligne)
Popup → engrenage → saisir l'URL (ex. `https://ecomind.mon-site.com`) → Enregistrer.
Chrome demandera l'autorisation d'accéder à ce domaine.

## Limites connues
- Les sites de chat modifient souvent leur HTML : si le widget ne retrouve plus le champ de saisie,
  il suffit de coller la question dans son champ (ou d'ajouter un sélecteur dans `SELECTORS`, `content.js`).
- Le plugin n'oblige pas ChatGPT / Claude à changer de modèle : il envoie la question à EcoMind (Groq).
