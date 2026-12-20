# Extracteur de documents

Programme en ligne de commande qui **extrait des informations précises de PDF et d'images**
(factures, reçus, formulaires...) et les range dans un **tableur Excel structuré**, grâce à l'API
[Groq](https://console.groq.com).

Vous indiquez les éléments à extraire (ex. `Numéro de facture, Date, Montant total`) : chacun devient
une colonne du fichier Excel.

## Fonctionnalités

- Menu au clavier : flèches haut/bas + Entrée (Lancer l'extraction, Continuer l'extraction, Quitter).
- Dossiers `documents/`, `resultats/` et `session/` **créés automatiquement** au lancement.
- Installation automatique des dépendances au premier lancement.
- Images (PNG, JPG, WEBP, BMP, TIF, GIF) et PDF, textuels ou scannés (les sous-dossiers sont acceptés).
- Excel structuré : fichier source (lien cliquable), **page(s)** pour les PDF, une colonne par
  élément demandé, statut. Une infobulle sur chaque cellule indique la page exacte de la valeur.
- Gestion des limites Groq : par minute (attente automatique avec compte à rebours) et par jour
  (arrêt propre avec sauvegarde).
- **Reprise** : après un Ctrl+C, une coupure internet ou une limite atteinte, « Continuer l'extraction »
  reprend exactement où le programme s'était arrêté.
- Création d'un `.exe` Windows en un double-clic (`build_exe.bat`).

## Installation

Prérequis : Python 3.9 ou plus récent (3.10 à 3.12 recommandé) et une
[clé API Groq](https://console.groq.com/keys).

```bash
git clone https://github.com/<votre-compte>/extracteur-documents.git
cd extracteur-documents
python main.py
```

Au premier lancement, les dépendances manquantes s'installent seules. Pour le faire à la main :
`pip install -r requirements.txt`.

## Utilisation

1. Lancez `python main.py` (ou `python -m extracteur`).
2. Déposez vos PDF et images dans le dossier `documents/` (créé automatiquement).
3. Menu **Lancer l'extraction** : collez votre clé API Groq, puis listez les éléments à extraire,
   séparés par des virgules.
4. Récupérez `resultats/extraction.xlsx` (mis à jour après chaque document).

Ctrl+C interrompt à tout moment ; la progression est sauvegardée après chaque document.

### Fichier Excel

| Colonne | Contenu |
|---|---|
| Fichier | Nom du document source (lien cliquable) |
| Page(s) | PDF : pages où les informations ont été trouvées ; image : « Image » |
| *vos éléments* | Une colonne par élément demandé (infobulle = page exacte de la valeur) |
| Statut | `OK` (+ remarques) ou `ERREUR : raison` |

Les liens vers les documents sont relatifs : gardez `resultats/` et `documents/` côte à côte.

## Gestion des erreurs

| Situation | Comportement |
|---|---|
| Limite de requêtes ou de tokens **par minute** | Message explicite, compte à rebours, reprise automatique |
| Limite **par jour**, ou attente > 15 min | Arrêt propre, progression sauvegardée, durée d'attente indiquée |
| Requête trop grosse pour votre forfait | Réduction automatique (moins de pages, images plus petites) |
| Coupure internet / serveur Groq indisponible | 5 nouvelles tentatives espacées, puis arrêt avec sauvegarde |
| Clé invalide / modèle retiré | Message clair ; proposition d'un autre modèle disponible |
| PDF/image illisible, PDF protégé | Document marqué `ERREUR`, les suivants continuent (réessayé à la reprise) |
| Fichier Excel ouvert dans Excel | Mise à jour à la fin ; proposition de réessayer ou d'enregistrer sous un autre nom |

## Structure du projet

```
extracteur-documents/
├── main.py                  Point d'entrée
├── extracteur/
│   ├── cli.py               Lancement (terminal, dépendances, application)
│   ├── bootstrap.py         Installation automatique des dépendances
│   ├── config.py            Réglages et chemins des dossiers
│   ├── ui.py                Menu à flèches, saisie, compte à rebours
│   ├── storage.py           Dossiers, réglages, état de progression (reprise)
│   ├── documents.py         Lecture des images et PDF (texte ou scan)
│   ├── groq_client.py       Appels à l'API, erreurs et limites de débit
│   ├── extraction.py        Prompt, analyse de la réponse, traitement d'un document
│   ├── excel.py             Export Excel
│   ├── app.py               Menu principal, boucle d'extraction
│   └── errors.py            Exceptions internes
├── tests/                   Tests automatiques (pytest, sans appel réseau)
├── build_exe.bat            Création de Extracteur.exe (PyInstaller)
├── requirements.txt         Dépendances d'exécution
├── requirements-dev.txt     + pytest, pyflakes, pyinstaller
└── .github/workflows/ci.yml Tests automatiques sur GitHub
```

Dossiers créés au lancement (ignorés par Git) :

```
documents/   vos fichiers à analyser
resultats/   extraction.xlsx
session/     etat.json (progression) et config.json (clé API si mémorisée)
```

## Réglages

Dans `extracteur/config.py` : modèle par défaut (`MODELE_PAR_DEFAUT`), nombre de pages PDF analysées
(`MAX_PAGES_PDF`), nombre d'images par requête, délais et tentatives. La variable d'environnement
`EXTRACTEUR_HOME` permet de choisir un autre dossier de travail. Si le dossier du programme n'est pas
modifiable, les dossiers sont créés dans `Extracteur_documents` de votre dossier personnel.

> Le modèle par défaut est un modèle vision de Groq. Les modèles du catalogue Groq évoluent : s'il
> n'est plus disponible avec votre clé, le programme vous propose d'en choisir un autre.

## Sécurité

- Si vous choisissez de mémoriser votre clé API, elle est stockée **en clair** dans
  `session/config.json`. Ce dossier est exclu de Git par `.gitignore` : ne le publiez jamais.
- Les documents sont envoyés à l'API Groq pour analyse : n'y mettez que des documents que vous avez
  le droit de traiter ainsi.

## Développement

```bash
pip install -r requirements-dev.txt
python -m pytest            # tests (aucun appel réseau, aucune clé nécessaire)
python -m pyflakes extracteur main.py
```

Créer l'exécutable Windows : double-cliquez sur `build_exe.bat` → `dist\Extracteur.exe`
(les dossiers de travail sont créés à côté de l'exécutable). Certains antivirus signalent à tort
les `.exe` PyInstaller.

## Licence

À définir par l'auteur (par exemple MIT : ajoutez un fichier `LICENSE` via l'interface GitHub).
