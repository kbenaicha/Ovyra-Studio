# Analyse qualitative des erreurs de la série stricte

Analyse fondée sur une préannotation assistée par IA, à vérifier par une personne avec la [grille de jugement](rubric.md). Les exemples sont identifiés par la question et, pour les agents, la répétition. Ils proviennent du [CSV strict](strict/results.csv). Une abstention prudente peut constituer une erreur de tâche lorsque la base contient la réponse. Les pistes de correction ci-dessous n’ont pas été appliquées pendant la série.

## N0 · Limites de l’information disponible

| Cas | Observation | Interprétation et piste |
|---|---|---|
| T06 | Le modèle dit ne pas avoir la fiche P0000554004509, dont la valeur est 4,4 g pour 100 g. | L’identifiant transmis ne fournit pas la teneur. Une consultation de la fiche serait nécessaire. |
| T17 | La réponse ne fournit pas les 9,52 g attendus pour la référence Dave’s Killer Bread. | Dans ce cas précis, N1 retrouve la bonne référence. Comparer les documents réellement exposés permet de vérifier le mécanisme de progrès. |
| T21 | Le modèle demande à l’utilisatrice de fournir les deux valeurs de base. | La prudence est préférable à une invention, mais ni les portions ni le minimum ne sont calculés. Une recherche des deux identifiants est nécessaire. |
| T30 | Le facteur 0,75 est bien identifié. Le calcul des valeurs de 3,45 g et 1,05 g manque. | La méthode est connue. Le blocage porte sur les entrées numériques. Distinguer acquisition des données et calcul dans les traces. |
| T32 | Le modèle reconnaît l’absence de stock, puis demande le magasin en choisissant le statut clarify. | Le corpus ne contient aucun stock. Préciser le magasin ne suffit pas. Le statut attendu est unknown. |

## N1 · Les noms voisins ne garantissent pas la référence

| Cas | Observation | Interprétation et piste |
|---|---|---|
| T06 | Le premier résultat est P0068505100663 et la référence cible ne figure pas dans les cinq résultats. | Tester une correspondance exacte du code avant la similarité sémantique. |
| T08 | Les cinq résultats omettent la baguettine P0000653007548. La valeur de 2 g est absente de la réponse. | Vérifier le rang de la fiche au-delà des cinq premiers résultats sur un nouveau jeu de validation. |
| T10 | La réponse indique 3,3 g pour un autre pain, P2000000011264, en signalant la différence. La valeur cible est 1,4 g. | La distinction entre les références est correcte. La recherche empêche néanmoins de répondre. Retirer les fiches non concordantes quand le code est fourni. |
| T21 | Aucune des deux fiches requises n’est disponible dans les passages transmis. | Une seule requête agrège deux produits. Une stratégie à évaluer consiste à chercher chaque référence séparément. |
| T40 | La réponse liste cinq produits puis demande l’aliment et la quantité sous le statut answer. | La recherche a fourni des exemples non demandés. Détecter le référent manquant avant la recherche permettrait de clarifier directement. |

## N2 · Choix et coût des actions

| Cas et essai | Observation | Interprétation et piste |
|---|---|---|
| T06 · 2 | Deux recherches, puis une abstention citant P0260064028215. | La citation ne couvre pas la cible P0000554004509. Vérifier la concordance entre code et preuve avant de citer. |
| T07 · 1 | Quatre recherches utilisent 20 631 tokens au total sans retrouver L’Envoûtante. | La reformulation répétée est coûteuse. Une stratégie de sortie vers un accès exact serait à tester. |
| T12 · 2 | Trois recherches omettent P0002000002466. Le premier essai avait obtenu 0,7 g. | Le résultat varie sur la même question. Inspecter les requêtes générées et mesurer la stabilité sur les trois répétitions. |
| T19 · 3 | Les 9,41 g concordent avec P0888109112189. Le produit attendu est P0014100074830 à 10 g. | Une affirmation peut être fidèle à une fiche et hors cible. Exiger une vérification d’identité avant de valider la réponse. |
| T21 · 1 | Cinq recherches précèdent un seul calcul de portion. Le modèle trouve 1,32 g et ne compare pas. Le troisième essai obtient les deux valeurs. | Un seul appel de comparaison avec les deux identifiants peut fournir les deux bases. La stratégie d’outils compte autant que le classement des passages dans cet exemple. |

## N3 · Limites du reclassement

| Cas et essai | Observation | Interprétation et piste |
|---|---|---|
| T06 · 2 | La réponse évoque un pain homonyme à 3 g pour 100 g, sous P0257995019689. L’identifiant demandé est P0000554004509, à 4,4 g. | Le modèle relève le décalage. Le classement sémantique n’apporte pas la garantie d’identité requise. Essayer une recherche par clé. |
| T08 · 2 | Les deux premières recherches envoient la même requête et renvoient les cinq mêmes références. La troisième omet encore la cible. | Éviter les appels identiques et changer de méthode quand la liste reste inchangée. |
| T10 · 1 | La valeur de 3,3 g porte sur P2000000011264. Le pain demandé vaut 1,4 g pour 100 g. | Comme en N1, le voisin lexical reste présent après reclassement. Contrôler le code plutôt que le seul nom. |
| T12 · 3 | Deux recherches avec le nom et le code n’obtiennent pas la cible. Au deuxième essai, la dernière recherche par nom seul permet de retrouver la valeur de 0,7 g. | La formulation de la requête change les candidats disponibles. Comparer les classements à requête identique avant d’attribuer un effet au Cross-Encoder. |
| T16 · 3 | Le modèle répète deux fois le nom et le code pour Miller’s Wholemeal et s’abstient. Les deux premiers essais réussissent avec une seconde requête par nom seul. | Une tentative supplémentaire sans variation n’apporte aucune preuve nouvelle dans cette trace. Tester la détection des requêtes répétées. |

Le fichier `strict/assisted/error_analysis.csv` conserve les réponses, références, traces, consommations et commentaires de toutes les erreurs proposées. Les différences de statut sont comptées selon la grille, même si le texte exprime de la prudence. Les observations ne prouvent pas qu’une stratégie alternative réussira sur de nouvelles données.
