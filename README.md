# Ovyra Studio

Ovyra Studio est un assistant nutritionnel consacré au syndrome des ovaires polykystiques (SOPK). L’application permet de consulter des recommandations, de rechercher un aliment et de comparer des portions. Les résultats restent descriptifs et ne constituent pas une prescription.

**Question de recherche.** À modèle constant, dans quelle mesure la recherche documentaire, les outils de calcul et le reclassement des passages améliorent-ils l’exactitude des réponses ?

[Rapport de quatre pages](output/pdf/Ovyra-Studio-etude.pdf) · [Version Word](output/Ovyra-Studio-etude.docx) · [Script de démonstration](output/script-video.md) · [Sources et licences](SOURCES.md)

## Lancement local

Depuis la racine du projet, sur macOS ou Linux avec Python 3.11, créer et activer un environnement virtuel. Si un environnement existe déjà, commencer à la ligne d’activation.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-experiment.txt
python -m pip check
python -m streamlit run app.py
```

Le catalogue, les favoris, le composeur et les résultats enregistrés fonctionnent sans clé. Le lancement de l’application ne déclenche aucun appel de génération. Le dossier `assets/` contient toutes les illustrations et le thème.

### Assistant en direct

Pour interroger le modèle, créer le fichier local de configuration s’il n’existe pas et y renseigner `OPENAI_API_KEY` dans un éditeur.

```bash
test -e .env || cp .env.example .env
```

Une question, un clic sur une suggestion ou une demande d’analyse en ligne peuvent utiliser le quota API. Les modèles de recherche sont téléchargés au premier usage si les poids ne sont pas déjà en cache. Les questions restent indépendantes. L’historique sert à l’affichage et les favoris et repas restent en session. Ne pas saisir de données médicales personnelles.

## Évaluation

Les quatre versions utilisent GPT et la même consigne système. Le [jeu de test](evaluation/test_cases.json) compte 20 demandes documentaires, 10 comparaisons en plusieurs étapes, 5 questions sans réponse et 5 formulations ambiguës.

| Niveau | Dispositif | Essais | Exactitude provisoire | Temps moyen |
| --- | --- | ---: | ---: | ---: |
| N0 | Modèle seul | 40 | 35,0 % | 1,49 s |
| N1 | Cinq passages sélectionnés par similarité cosinus | 40 | 37,5 % | 1,66 s |
| N2 | Agent avec cinq outils, dont la recherche de N1 | 120 | 55,0 % | 4,28 s |
| N3 | Agent de N2 avec reclassement des vingt premiers passages | 120 | 56,7 % | 5,94 s |

Les scores de contenu proviennent d’une [préannotation assistée](evaluation/strict/assisted/README.md) qui reste à valider. La latence, les tokens et le rappel documentaire sont calculés à partir des traces. Le gain de 21,7 points entre N0 et N3 dépasse le seuil de 20 points fixé au départ. L’exactitude de N3 reste inférieure à l’objectif de 85 %. Sur les comparaisons de portions, N2 réussit 11 essais sur 30 et N3 en réussit 8.

Les [320 essais de référence](evaluation/strict/results.csv) sont séparés du [pilote de 16 essais](evaluation/pilot/results.csv) et des [90 essais historiques](evaluation/results.csv). Les 2 519 740 tokens connus de la série stricte représentent un coût estimé de 0,2945 USD au tarif standard. Le [relevé de consommation](evaluation/strict/usage.json) inclut les appels chiffrables avant une interruption. Un appel reste sans décompte.

### Reproduire les résultats sans solliciter l’API

```bash
python -m unittest discover -s tests -v
python audit.py
python verify_results.py
python eval.py
python eval.py --series strict --summary
```

La commande sans argument affiche l’avancement. La synthèse recalcule les métriques et les graphiques à partir des réponses archivées. Les [indicateurs](evaluation/strict/assisted/summary.csv), la [comparaison par question](evaluation/strict/assisted/comparison.csv) et les [résultats par catégorie](evaluation/strict/assisted/by_category.csv) permettent de vérifier les tableaux du rapport. L’[analyse des erreurs](evaluation/analyse_erreurs.md) commente cinq observations par niveau.

Les synthèses de l’historique et du pilote sont facultatives. Pour les recréer localement à partir des essais enregistrés, sans appel à l’API, exécuter les commandes suivantes.

```bash
python eval.py --series historical --summary
python eval.py --series pilot --summary
```

Le contrôle complémentaire du reclassement utilise les [30 requêtes documentées](evaluation/strict/retrieval_check.csv) sans reformulation. Si les deux modèles sont disponibles localement, on peut le reproduire avec la commande suivante.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python retrieval_check.py
```

Dans **Laboratoire IA**, choisir la série stricte et ouvrir les réponses enregistrées pour comparer les niveaux sans génération. Pour vérifier les réponses, appliquer la [grille de lecture](evaluation/rubric.md) avant de consulter les suggestions. Les [annotations humaines](evaluation/strict/annotations.csv) restent séparées des scores provisoires.

La génération des essais manquants requiert l’option explicite `--run`. Les commandes `python eval.py --quick --run` et `python eval.py --series strict --run` ciblent respectivement le pilote et la série principale. Les essais déjà enregistrés sont conservés. Une reprise exige des versions et des empreintes compatibles avec le [protocole](evaluation/protocol.json). Les conventions de calcul et de reprise figurent dans [evaluation/README.md](evaluation/README.md).

## Données et limites

L’extrait local d’Open Food Facts contient 8 875 références réparties en 16 catégories. Les neuf synthèses scientifiques s’appuient sur deux publications liées. Les données JSON et les questions sont conservées avec leurs [empreintes de contrôle](evaluation/freeze.json). L’application fonctionne à partir de ces fichiers. Aucun nouvel import n’est nécessaire.

Les 25 questions sur les produits portent sur des pains. Les trois essais par agent mesurent leur régularité sur ces mêmes questions. L’historique disponible ne permet pas de confirmer que la rédaction du jeu a précédé le développement de N1. La grille de lecture a été précisée après le pilote et avant la série stricte.

## Organisation du code

| Fichiers | Fonction |
| --- | --- |
| `app.py`, `ui.py`, `assets/`, `lab.py` | Interface Streamlit et laboratoire de comparaison |
| `engine.py`, `catalog.py`, `responses.py` | Recherche, outils, boucle de l’agent et validation des sorties |
| `eval.py`, `metrics.py` | Exécution, reprise, notation et agrégation |
| `audit.py`, `verify_results.py`, `retrieval_check.py` | Contrôles du corpus, des traces et de la recherche |
| `prepare.py`, `freeze_tests.py` | Préparation initiale, protégée contre l’écrasement du jeu de référence |
| `tests/` | Tests locaux sans appels de génération |

Consulter les [conditions de diffusion](SOURCES.md) avant toute publication externe.
