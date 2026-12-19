# Sources et périmètre de réutilisation

## Produits alimentaires

© Contributeurs d’[Open Food Facts](https://world.openfoodfacts.org/). L’extrait alimentaire et ses versions CSV, JSON et Parquet dérivent du [Parquet publié sur Hugging Face](https://huggingface.co/datasets/openfoodfacts/product-database). La base alimentaire dérivée est mise à disposition sous [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Conserver le crédit et la licence lors de sa redistribution. Consulter les [conditions d’Open Food Facts](https://world.openfoodfacts.org/terms-of-use) pour les contenus individuels. Aucune image n’est redistribuée. Cette licence de base de données ne couvre pas les articles scientifiques.

Le manifeste local indique le 16 décembre 2026 et une URL pointant sur la branche principale, sans révision distante. Le JSON local gelé fait référence. Le code de préparation sélectionne les produits marqués France, écarte les fiches obsolètes et exige notamment une valeur de sucres. Les étiquettes de pays ne sont pas conservées dans l’extrait, ce qui empêche de reconfirmer indépendamment chaque lieu de vente. L’échantillon par quotas ne représente ni les ventes ni la fréquence de consommation.

Les unités de référence sont déduites de la catégorie. Les boissons et boissons végétales sont rangées en 100 ml, les autres en 100 g, y compris les huiles. La présence de poudres, concentrés ou produits liquides dans d’autres catégories peut rendre cette hypothèse inexacte. Une vérification sur l’étiquette reste nécessaire. Les macronutriments et le sel sont en grammes et l’énergie en kcal. Aucune densité n’est imputée. Les sucres manquants ont été exclus à l’import, ce qui introduit un biais de sélection.

## Neuf synthèses en français, deux publications

**G1 à G8.** Teede H. J. et coll. (2023), [Recommendations from the 2023 International Evidence-based Guideline for the Assessment and Management of Polycystic Ovary Syndrome](https://doi.org/10.1093/humrep/dead156), *Human Reproduction*, 38(9), 1655–1679. [Notice PubMed et lien PMC](https://pubmed.ncbi.nlm.nih.gov/37580037/). L’article est sous [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Le [PDF de l’éditeur](https://academic.oup.com/humrep/advance-article-pdf/doi/10.1093/humrep/dead156/51107775/dead156.pdf) exclut explicitement le contenu du tableau des recommandations et les figures de cette licence. Ne pas redistribuer ces tableaux ou figures en invoquant la licence générale. Le corpus contient des résumés courts en français et des renvois, sans reproduction intégrale des tableaux. Les droits d'une diffusion plus large restent à vérifier.

| Passage | Repère vérifié | Observation |
|---|---|---|
| G1 | 3.3.1 | L’absence de supériorité démontrée est une limite des preuves. |
| G2 | 3.3.2 | Durabilité et préférences individuelles. |
| G3 | 3.3.3 | Éviter les restrictions excessives et les déséquilibres. |
| G4 | 3.1.1 | Activité seule ou intervention multicomposante et santé métabolique. |
| G5 | 3.1.2 | Santé générale et qualité de vie. |
| G6 | 3.2.1 et 3.2.2 | Objectifs, suivi et résolution de problèmes. |
| G7 | 3.1.10 | Limite de l’utilité des dosages courants d’insuline. |
| G8 | 3.1.4 et 3.1.5, à rapprocher de 3.1.9 | Le repère gelé 3.1.8–3.1.9 ne suffit pas pour l’individualisation et les bénéfices sans perte de poids. Garder la correction bibliographique ici pour conserver le gel. |

**G9.** Forslund M. et coll., [International evidence-based guideline on assessment and management of PCOS — A Nordic perspective](https://doi.org/10.1111/aogs.14725), *Acta Obstetricia et Gynecologica Scandinavica*, publication en ligne en 2023. [Texte et licence](https://pmc.ncbi.nlm.nih.gov/articles/PMC10755126/pdf/), section 4, gestion du mode de vie. L’article indique [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). Cette licence ne donne pas l’autorisation de diffuser une traduction ou une adaptation. G9 est une brève synthèse des thèmes de santé métabolique et de stigmatisation liée au poids. La licence de l’article n’est pas attribuée au projet. La publication éventuelle des synthèses et des traces d’outils mérite un contrôle des droits distinct.

Ces deux publications sont liées au même guide. Les neuf passages ne constituent ni neuf études indépendantes ni une revue systématique de la littérature par l’équipe du projet. Les cinq questions scientifiques sont directement dérivées des cinq premiers résumés. L’assistant est éducatif et ne remplace pas un suivi de santé.

## Logiciel et tarification

* [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) et [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs). Le coût est une estimation au tarif public standard à partir des usages remontés, hors taxes, traitement régional et contrat spécifique. Le relevé du compte fait foi.
* [MiniLM multilingue](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) et [Cross-Encoder mMARCO](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1). Les révisions utilisées figurent dans `evaluation/protocol.json`. Les poids ne sont pas distribués avec le projet.
* [Guide de migration urllib3](https://urllib3.readthedocs.io/en/stable/v2-migration-guide.html). urllib3 2 ne prend plus en charge LibreSSL. L’avertissement persiste avec les modèles locaux sur le Python 3.9.6 du Mac. Aucun contrôle TLS n’a été désactivé.

## Identité visuelle

Les pictogrammes et le logo sont des dessins vectoriels intégrés au projet. L’illustration d’accueil `assets/ovyra.webp` a été créée pour Ovyra Studio avec ImageGen. Les ressources graphiques sont locales et ne nécessitent aucune requête externe.
