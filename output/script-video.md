# Ovyra Studio · Script de démonstration

Durée visée de 4 minutes. Les indications en italique servent au tournage. Les chiffres de contenu proviennent de la préannotation assistée. Si la grille humaine a été complétée depuis, reporter les chiffres validés et adapter la formulation.

## 0 min 00 à 0 min 30 · La question de départ

*Afficher Accueil. Laisser le nombre de produits et le nombre de passages visibles.*

Bonjour. Nous vous présentons Ovyra Studio, notre projet d’IA générative consacré à la nutrition et au syndrome des ovaires polykystiques, ou SOPK.

Une question simple a guidé ce travail. Quand nous demandons à une IA de comparer deux aliments précis, comment vérifier qu’elle utilise les bonnes fiches et qu’elle calcule correctement les portions ? Nous avons testé quatre architectures en gardant le même modèle, GPT-6 Luna.

## 0 min 30 à 1 min 05 · Les données et l’application

*Dans Explorer, chercher P0000554004509, afficher la fiche et l’ajouter aux favoris. Montrer le comparateur et le composeur de repas.*

Le catalogue contient 8 875 produits d’Open Food Facts répartis en 16 catégories. Nous pouvons consulter les valeurs, comparer les aliments et calculer les apports d’une portion. Une donnée absente reste inconnue.

L’assistant dispose aussi de neuf synthèses issues de deux publications scientifiques. Il informe sans poser de diagnostic ni prescrire de traitement. Un produit moins sucré n’est pas automatiquement préférable pour toutes les personnes concernées.

## 1 min 05 à 2 min 05 · Quatre réponses à la même question

*Ouvrir Laboratoire IA, choisir la série stricte et descendre jusqu’à « Comparer les réponses enregistrées ». Choisir T29 et l’essai 1. Laisser le formulaire d’appels en direct intact.*

Voici une question du jeu figé. Pour 70 grammes de toasts et de naans, quelle est la quantité de sucres et quelle portion en contient le moins ?

Au niveau zéro, le modèle travaille seul. Il reconnaît qu’il lui manque les valeurs. Au niveau un, la recherche par embeddings apporte cinq passages, mais les bonnes fiches manquent toujours.

Au niveau deux, le modèle choisit ses outils. Au premier essai, il trouve la valeur des toasts seulement. Au niveau trois, un Cross-Encoder reclasse les vingt candidats avant de présenter cinq passages. Ici, l’agent trouve les deux références. On obtient 11,34 grammes de sucres pour les toasts et 3,22 grammes pour les naans.

*Montrer le détail des recherches en N3, puis passer aux essais 2 et 3.*

Le niveau trois réussit les trois essais sur ce cas. C’est la condition du Pass³. Deux réussites sur trois ne suffiraient pas.

## 2 min 05 à 3 min 05 · Les résultats

*Revenir au tableau. Activer « Voir les scores provisoires issus de la préannotation IA ». Afficher ensuite la troisième page du rapport.*

Nous avons conservé les mêmes quarante questions pour les quatre niveaux. Les deux premiers ont un essai par question, les agents en ont trois. Cela donne 320 essais, sans compter le pilote.

Nous avons séparé les mesures calculées directement à partir des traces, comme le temps de réponse, des jugements sur le contenu. Ces derniers reposent sur une première annotation assistée par IA et restent à valider par une personne.

L’exactitude passe de 35 % à 37,5 %, puis à 55 % et enfin à 56,7 %. Le gain entre le premier et le dernier niveau atteint 21,7 points. L’objectif de progression est atteint, mais le seuil de 85 % reste loin. Pour les questions sans réponse, les quinze essais du niveau trois donnent une abstention correcte selon cette lecture.

## 3 min 05 à 4 min 05 · Ce qui explique les écarts

*Montrer T16, essais 1 et 3, puis la dernière page du rapport.*

Le reclassement a un coût en temps. Entre les deux agents, la latence moyenne passe de 4,28 à 5,94 secondes. Le dernier niveau consomme pourtant un peu moins de tokens par essai. La série complète représente environ 29 centimes de dollar au tarif standard, sous réserve de la facturation réelle.

Sur T16, une recherche par nom seul retrouve la fiche. Répéter la même requête peut échouer. Et dans un test complémentaire à questions identiques, seules deux des quinze fiches individuelles attendues figuraient parmi les vingt candidats. Le reclassement ne peut pas faire apparaître une fiche absente.

Pour la suite, nous testerions d’abord une recherche exacte par identifiant. Nous élargirions aussi les tests à d’autres catégories, car toutes les questions sur les produits concernent des pains.

Le rapport précise comment nous avons utilisé les assistants IA. Les réponses et les traces sont conservées pour que chaque jugement puisse être vérifié. Merci.
