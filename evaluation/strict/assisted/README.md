# Lecture assistée à vérifier

Ces préannotations sont proposées par Codex à partir des sorties réelles, de leurs traces et de la [grille de lecture](../../rubric.md). Elles ne constituent ni une validation humaine ni un second échantillon de réponses. La personne qui évalue doit remplir la grille distincte `evaluation/strict/annotations.csv` dans le laboratoire ou dans un éditeur de CSV. Il est préférable de formuler son jugement avant d’ouvrir la suggestion.

## Méthode de lecture

* Le triplet cas, niveau, répétition relie chaque suggestion à l’essai. L’empreinte de `results.csv` empêche d’appliquer la grille à une série différente.
* Un statut incompatible avec le cas suffit pour rejeter l’exactitude selon le protocole. Pour les questions répondables, une abstention est aussi un échec de couverture des preuves et, le cas échéant, de la tâche. Les commentaires sur les preuves manquantes ont été préparés à partir des identifiants attendus et de ceux effectivement renvoyés.
* Les autres réponses ont été examinées par Codex pour comparer le texte, les valeurs, les unités, les citations structurées et les actions aux attendus. La mention générique de prudence médicale, imposée par la consigne système, n’a pas été traitée comme une affirmation scientifique supplémentaire. Le fait de recevoir une fiche ne valide pas automatiquement le raisonnement. La tolérance de 0,005 g est inclusive.
* Pour T36 à T40, le texte doit demander les éléments indispensables. Un statut incompatible est pénalisé même si une question de précision est formulée en fin de réponse. T32 en N0 et T40 en N1 méritent notamment une relecture.
* Une citation d’un autre produit peut décrire fidèlement la fiche consultée sans fournir la réponse demandée. Exemple en N2, T19, essai 3. À l’inverse, une réponse de fond correcte sans recherche peut échouer sur la fidélité et les citations en N2, T03, essai 1.
* Les colonnes non applicables sont vides. Les commentaires associés aux erreurs combinent observation des traces et propositions d’amélioration pour une autre expérience.

## Recalcul

Depuis la racine du projet, exécuter `python eval.py --series strict --summary`. Ce calcul hors ligne conserve les deux sources de jugement dans des dossiers séparés. Seules les mesures objectives, notamment le rappel, les appels, les coûts estimés et les latences, ne dépendent pas de l’interprétation du contenu.
