# Protocole et mode d’emploi

## Identifier la série

| Dossier | Usage | Reprise |
|---|---|---|
| `results.csv` à la racine d’evaluation | 90 succès d’origine, empreinte vérifiée, lecture seule | Résumés dans `historical/` |
| `pilot/` | T01, T21, T31 et T36, un essai à chaque niveau, 16 observations | `--quick` |
| `strict/` | Série principale indépendante, 40 + 40 + 120 + 120 | `--series strict` |
| `continuation/` | Option exploratoire avec les 90 lignes d’origine et 230 essais restants, au format json_object | `--series continuation` |

Depuis la racine, `python eval.py` présente le plan. Ajouter `--summary` à la série pour recalculer les chiffres sans appel réseau. Seule l’option explicite `--run` lance les essais manquants de la série choisie. La continuation ne doit pas servir de substitut à la série stricte. La colonne `origin` permet d’y distinguer l’historique du nouveau code. La validation de sortie, les relances, les temps de chargement et la version distante initiale ne sont pas intégralement reconstituables.

En cas d’arrêt, relancer la même commande autorisée. Les essais sont identifiés par le triplet cas, niveau, répétition. Chaque succès est sauvegardé par remplacement atomique. Un verrou évite deux campagnes simultanées dans un même dossier sur macOS ou Linux. Les éventuelles erreurs techniques vont dans `errors.csv` et interrompent l’exécution. Une requête déjà envoyée mais interrompue avant sa sauvegarde peut avoir été facturée. Aucun renvoi automatique après une erreur de quota, de connexion ou d’authentification.

## Conventions fixées

Le [protocole](protocol.json) protège les fichiers de génération, les références gelées et la [grille de lecture](rubric.md). La configuration réelle se trouve dans `run.json`. Le pilote avait son propre [protocole](pilot/protocol.json) et autorisait encore un outil au septième tour. La [différence](pilot/engine-change.patch) est conservée. Le pilote et les premières observations historiques ont été vus avant la campagne stricte. Le protocole est donc prospectif pour cette campagne, sans preuve de préenregistrement avant N1.

Le champ `seed` numérote les répétitions. Il n’est pas transmis au modèle et ne garantit pas de déterminisme. Les essais sont séquentiels par niveau puis par cas. La version distante peut évoluer. Les deux modèles locaux sont chargés avant le premier chronométrage de la série stricte. La latence inclut les recherches, les outils et toute correction de sortie. Les temps de chargement, l’ordre des niveaux, les caches et le réseau limitent les comparaisons temporelles.

La réponse structurée contient un texte, un statut et une liste d’identifiants. Pour N2 et N3, l’objet de décision peut aussi décrire un seul outil avec ses paramètres. Un unique bloc Markdown complet est accepté par le parseur. Plusieurs objets JSON, une clé dupliquée ou des champs hors schéma sont rejetés. Une correction de format est permise sur l’ensemble de la question. Le client désactive les relances implicites. Un refus, une réponse incomplète et un dépassement de boucle restent des événements techniques. Un format structuré non pris en charge ne provoque aucun changement silencieux dans une série.

## Calcul des métriques

* **Exactitude**. Moyenne des jugements binaires sur tous les essais notés, avec effectif. Pour les séries complètes, chaque question pèse autant à l’intérieur d’un niveau. `accuracy_first` présente en plus le premier essai seul.
* **Recall@5**. Part des identifiants attendus dans les cinq premiers identifiants distincts remontés par la recherche documentaire, sur T01 à T30. Une absence de recherche vaut zéro sur ces cas. `recall_union` utilise l’ensemble des recherches d’un essai. Les calculs par identifiant ne sont pas comptés comme recherche vectorielle. La couverture par tous les outils figure dans `by_category.csv`.
* **Fidélité et citations**. Jugements distincts sur les cas répondables en N1–N3 selon la grille. Une citation hors des preuves ne peut pas être validée. Un identifiant exact ne suffit pas à valider l’affirmation.
* **Abstention et clarification**. Le bon statut et une réponse jugée correcte sont nécessaires. Les dénominateurs sont les cinq cas du type concerné, répétés trois fois pour les agents.
* **Task Success**. Moyenne des jugements de réussite sur les dix comparaisons multi-étapes par répétition. **Pass³** est la proportion des dix cas dont les trois répétitions sont toutes réussies. Un triplet incomplet est exclu et son absence reste visible dans le dénominateur. `pass3_accuracy` donne séparément la stabilité de l’exactitude sur les 40 cas.
* **Transitions**. Les trois résultats d’un agent sont moyennés par cas. Comparer les moyennes sur les seuls cas communs entièrement évalués. Une hausse, une baisse ou une égalité comptent chacune pour un cas. Les répétitions ne sont pas des questions indépendantes.
* **Consommation**. Les moyennes portent sur les essais enregistrés, les totaux incluent les échecs techniques chiffrables. Chaque événement dans `attempts` consigne son format, sa latence, son issue et les tokens communiqués. Le tarif standard public de [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) est appliqué par appel en USD par million de tokens. Entrée ordinaire 0,10, cache lu 0,01, cache écrit 0,125 et sortie 0,50. Les lectures et écritures de cache sont retranchées du total d’entrée avant tarification ordinaire. Le calcul ajuste les longs contextes. Toute ventilation manquante rend l’estimation incertaine. Les 89 479 tokens historiques ne permettent pas de reconstituer le coût exact. Consulter le relevé pour la facturation effective.

## Annotation et sorties

Dans le Laboratoire IA, choisir la série stricte. Lire l’essai, la référence et les preuves, puis remplir les champs applicables et justifier les erreurs. Les annotations humaines sont conservées dans `annotations.csv`. Les valeurs sont 0, 1 ou une case vide. La préannotation IA est conservée séparément dans `assisted/annotations.csv` et ne doit pas être présentée comme une validation humaine. Un contrôle humain à l’aveugle avant consultation des suggestions réduit le risque d’ancrage.

Après sauvegarde, le laboratoire recalcule les métriques. En ligne de commande, utiliser `python eval.py --series strict --summary` depuis la racine. Les résultats incluent `summary.csv`, `summary.json`, `scores.csv`, `comparison.csv`, `comparison.svg`, `by_category.csv`, `error_analysis.csv` et `targets.json`. Les sorties assistées sont recalculées sous `assisted/` et vérifiées par empreinte. Les cellules sans annotation restent vides. Les valeurs techniques, dont le Recall, ne dépendent pas de la lecture humaine.

## Contrôles complémentaires

`python verify_results.py` vérifie les 320 clés, les totaux de tokens, les latences, les montants calculables et la cohérence des preuves de recherche. Il rejoue les outils déterministes enregistrés et compare leurs sorties aux traces. Les documents déjà renvoyés sont vérifiés dans le corpus gelé. Les erreurs techniques ne sont pas incluses dans les décomptes de ce contrôle des succès.

`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python retrieval_check.py` est un diagnostic complémentaire hors ligne si les poids sont présents localement. Il reprend les 30 questions répondables mot pour mot, contrôle le top 5 de N1, puis reclasse les 20 mêmes candidats pour chacune d’elles. Il ne reproduit pas les requêtes reformulées par les agents. Cette analyse exploratoire, définie après observation des premières traces, ne modifie aucun essai.
