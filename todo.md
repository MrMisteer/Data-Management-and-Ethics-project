# TODO - Topic 7 : Governance Scorecard Dashboard

## Priorité 1 - Réunion initiale et conventions

- [ ] Remplacer toutes les personnes `TBD` par les vrais noms dans `governance_scorecard/governance/kpi_definitions.yml`.
- [ ] Valider avec l'équipe les 14 KPI, leurs définitions, leurs formules et leurs cibles.
- [ ] Valider les règles d'escalade, les SLA et les responsables.
- [ ] Valider le contrat `governance.kpi_metrics` et les règles de drill-down.
- [ ] Ajouter les vrais noms des propriétaires et stewards dans les métadonnées dbt.

## Owner & Lead

- [ ] Approuver la liste finale des KPI et leurs dimensions.
- [ ] Vérifier les champs obligatoires de chaque KPI :
  - [ ] définition ;
  - [ ] formule ;
  - [ ] numérateur ;
  - [ ] dénominateur ;
  - [ ] cible ;
  - [ ] seuil warn ;
  - [ ] propriétaire ;
  - [ ] fréquence ;
  - [ ] actions lorsqu'un KPI est rouge.
- [ ] Vérifier les seuils avec une baseline réelle.
- [ ] Ajuster les cibles irréalistes via une pull request uniquement.
- [ ] Documenter chaque modification de cible lors de la revue mensuelle.
- [ ] Maintenir le catalogue à jour avec `python -m governance.cli catalog`.
- [ ] Construire le dashboard final Streamlit ou Metabase.
- [ ] Ajouter sur le dashboard :
  - [ ] les cartes de valeur des KPI ;
  - [ ] le statut green, amber, red ou unknown ;
  - [ ] la cible de chaque KPI ;
  - [ ] l'historique sur 30 à 60 jours ;
  - [ ] les flèches de tendance via `trend()` ;
  - [ ] le tableau « qui agit » via `who_acts()` ;
  - [ ] les jours rouges consécutifs ;
  - [ ] les échéances SLA ;
  - [ ] les escalades ;
  - [ ] le drill-down vers le modèle ou la colonne.
- [ ] Répondre clairement à la question du CDO : *« Are we getting better at governance? »*
- [ ] Préparer une courte démonstration de bout en bout.
- [ ] Préparer une slide ou section finale résumant les tendances.
- [ ] Organiser la revue finale des KPI, du dashboard et des tests.

## Steward

- [ ] Remplacer `TBD - Owner & Lead` dans les métadonnées dbt par les vrais responsables.
- [ ] Remplacer `TBD - Steward` dans les métadonnées dbt par les vrais stewards.
- [ ] Vérifier que chaque modèle dbt a une description non vide.
- [ ] Vérifier que chaque modèle dbt contient `meta.owner`.
- [ ] Vérifier que chaque modèle dbt contient `meta.steward`.
- [ ] Compléter les descriptions de toutes les colonnes.
- [ ] Ajouter `pii: true` aux colonnes contenant des données personnelles.
- [ ] Ajouter `pii_category` aux colonnes PII.
- [ ] Décider et ajouter `masking` pour les colonnes PII exposées dans les marts.
- [ ] Vérifier les métadonnées dans `dbt/models/staging/_staging__models.yml`.
- [ ] Corriger les modèles ou colonnes signalés par OWN_01.
- [ ] Corriger les modèles ou colonnes signalés par OWN_02.
- [ ] Corriger les descriptions signalées par DOC_01.
- [ ] Corriger les descriptions signalées par DOC_02.
- [ ] Corriger les classifications PII signalées par PII_01.

## Custodian

- [ ] Vérifier que dbt génère les artefacts suivants :
  - [ ] `dbt/target/manifest.json` ;
  - [ ] `dbt/target/catalog.json` ;
  - [ ] `dbt/target/run_results.json` ;
  - [ ] `dbt/target/sources.json`.
- [ ] Exécuter dbt pour obtenir les artefacts réels :

  ```bash
  cd dbt
  dbt run
  dbt test
  dbt docs generate
  dbt source freshness
  ```

- [ ] Vérifier que la collecte fonctionne avec les artefacts réels :

  ```bash
  cd governance_scorecard
  py -3 scripts/collect_metrics.py
  ```

- [ ] Vérifier que chaque collecte contient exactement une ligne globale par KPI et par jour.
- [ ] Vérifier que les lignes `scope_type = model` permettent le drill-down.
- [ ] Vérifier que les lignes `scope_type = column` sont utilisées pour les anomalies les plus fines.
- [ ] Vérifier que `scope_name = __global__` est utilisé pour les mesures globales.
- [ ] Vérifier que la même journée écrase les anciennes mesures au lieu de créer des doublons.
- [ ] Ajouter les règles dbt de source freshness pour FRE_01.
- [ ] Configurer une exécution quotidienne automatique du pipeline.
- [ ] Ajouter une planification avec GitHub Actions, cron ou un autre scheduler.
- [ ] Programmer l'exécution après dbt run, dbt test et dbt source freshness.
- [ ] Conserver un identifiant unique `run_id` pour chaque exécution.
- [ ] Conserver `collected_at` pour mesurer FRE_02.
- [ ] Ajouter la journalisation des exécutions réussies et échouées.
- [ ] Prévoir le backfill des journées où la collecte a échoué.
- [ ] Mettre en place une alerte en cas d'échec du pipeline.
- [ ] Vérifier que FRE_02 reste sous 26 heures en fonctionnement normal.
- [ ] Remplacer les données du script demo par les vraies métriques.
- [ ] Exécuter régulièrement la collecte pour constituer un historique de 30 à 60 jours.

## Quality & Privacy

### dbt tests

- [ ] Ajouter des tests `unique` sur toutes les clés primaires.
- [ ] Ajouter des tests `not_null` sur les clés primaires.
- [ ] Ajouter les tests `relationships` existants ou complémentaires.
- [ ] Vérifier les tests uniques sur les données staging.
- [ ] Vérifier que les tests échouant apparaissent dans `run_results.json`.

### QUA_01 - dbt test pass rate

- [ ] Vérifier que le calcul utilise uniquement les résultats `test`.
- [ ] Compter les statuts `pass` et `warn` comme réussis.
- [ ] Compter les statuts `error` et `fail` comme échoués.
- [ ] Ajouter le drill-down vers les modèles contenant des tests échouants.

### QUA_02 - Great Expectations success rate

- [ ] Initialiser ou finaliser le dossier Great Expectations.
- [ ] Définir les expectations pour les données ShopFast.
- [ ] Exécuter les validations Great Expectations.
- [ ] Stocker les résultats sous `great_expectations/uncommitted/validations`.
- [ ] Vérifier que le collecteur lit les derniers résultats GX.
- [ ] Ajouter le drill-down par table et colonne.

### QUA_03 - Duplicate primary-key rate

- [ ] Vérifier les doublons pour `stg_customers.customer_id`.
- [ ] Vérifier les doublons pour `stg_products.product_id`.
- [ ] Vérifier les doublons pour `stg_orders.order_id`.
- [ ] Vérifier les doublons pour `stg_order_items.order_item_id`.
- [ ] Vérifier les doublons pour `stg_payments.payment_id`.
- [ ] Vérifier les doublons pour `stg_support_tickets.ticket_id`.
- [ ] Dédupliquer les données à la source ou dans la couche staging.
- [ ] Ajouter les tests `unique` correspondants.

### QUA_04 - Orphan foreign-key rate

- [ ] Vérifier `stg_orders.customer_id -> stg_customers.customer_id`.
- [ ] Vérifier `stg_order_items.order_id -> stg_orders.order_id`.
- [ ] Vérifier `stg_order_items.product_id -> stg_products.product_id`.
- [ ] Vérifier `stg_payments.order_id -> stg_orders.order_id`.
- [ ] Vérifier `stg_support_tickets.customer_id -> stg_customers.customer_id`.
- [ ] Vérifier `stg_marketing_campaign_export.customer_id -> stg_customers.customer_id`.
- [ ] Corriger les chargements tardifs ou les parents manquants.

### QUA_05 - Standardised format rate

- [ ] Vérifier les codes pays sur deux lettres majuscules.
- [ ] Vérifier les dates de naissance avec un format ISO valide.
- [ ] Vérifier les dates d'inscription avec un format ISO valide.
- [ ] Vérifier les pays de livraison sur deux lettres.
- [ ] Vérifier les statuts de commande normalisés.
- [ ] Ajouter les normalisations dans les modèles staging.
- [ ] Ajouter une expectation GX pour chaque règle importante.
- [ ] Ajouter le drill-down `table.column`.

### PII_01 - PII columns classified

- [ ] Identifier les colonnes PII avec les métadonnées dbt.
- [ ] Identifier les colonnes PII avec un scan de noms ou Presidio.
- [ ] Vérifier que toute colonne PII détectée porte `meta.pii: true`.
- [ ] Ajouter la catégorie PII pour chaque colonne concernée.
- [ ] Produire la liste des colonnes PII non classifiées.

### PII_02 - Unprotected PII columns

- [ ] Identifier tous les modèles marts ou modèles analytics.
- [ ] Identifier les colonnes PII présentes dans ces modèles.
- [ ] Identifier les colonnes sans valeur `masking`.
- [ ] Masker, hasher, retirer ou restreindre les données PII exposées.
- [ ] Vérifier que chaque colonne PII protégée possède une méthode explicite.

### PII_03 - PII in free text

- [ ] Remplacer ou compléter la détection regex par Presidio Analyzer.
- [ ] Analyser `stg_support_tickets.message`.
- [ ] Analyser `stg_support_tickets.agent_notes`.
- [ ] Détecter les noms, téléphones, emails et dates de naissance.
- [ ] Exécuter Presidio Anonymizer dans la couche curated.
- [ ] Restreindre l'accès aux données brutes contenant du PII.
- [ ] Ajouter le nombre d'entités PII détectées par colonne.
- [ ] Ajouter le drill-down vers les colonnes free-text concernées.

### Tests Quality & Privacy

- [ ] Ajouter des tests unitaires pour les pourcentages.
- [ ] Ajouter des tests unitaires pour les valeurs égales à zéro.
- [ ] Ajouter des tests unitaires pour les dénominateurs nuls.
- [ ] Ajouter des tests unitaires pour les clés dupliquées.
- [ ] Ajouter des tests unitaires pour les clés étrangères orphelines.
- [ ] Ajouter des tests unitaires pour les formats incorrects.
- [ ] Ajouter des tests unitaires pour la détection PII.
- [ ] Vérifier que tous les calculs utilisent les unités définies dans le registre.

## Dashboard

- [ ] Lire les données depuis `governance.v_kpi_status`.
- [ ] Ne pas recalculer les statuts dans le dashboard.
- [ ] Lire les définitions depuis `kpi_registry.py`.
- [ ] Afficher les informations suivantes pour chaque KPI :
  - [ ] nom ;
  - [ ] définition ;
  - [ ] formule ;
  - [ ] valeur ;
  - [ ] unité ;
  - [ ] cible ;
  - [ ] seuil warn ;
  - [ ] statut ;
  - [ ] tendance ;
  - [ ] propriétaire ;
  - [ ] responsable quand rouge ;
  - [ ] action corrective ;
  - [ ] SLA ;
  - [ ] escalade.
- [ ] Ajouter une courbe d'évolution pour chaque KPI.
- [ ] Permettre le filtrage par dimension.
- [ ] Permettre le filtrage par période.
- [ ] Permettre le filtrage par statut.
- [ ] Permettre le drill-down depuis un KPI rouge.
- [ ] Afficher les modèles ou colonnes concernés.
- [ ] Afficher les valeurs historique, pas uniquement la valeur actuelle.
- [ ] Montrer les 30 à 60 derniers jours au minimum.

## Tests généraux

- [ ] Exécuter la validation du registre :

  ```bash
  cd governance_scorecard
  py -3 -m governance.cli validate
  ```

- [ ] Régénérer le catalogue :

  ```bash
  py -3 -m governance.cli catalog
  ```

- [ ] Recharger les tables governance :

  ```bash
  py -3 -m governance.cli load
  ```

- [ ] Exécuter tous les tests :

  ```bash
  py -3 -m pytest -q
  ```

- [ ] Vérifier les données demo séparément :

  ```bash
  py -3 scripts/seed_demo_metrics.py
  ```

- [ ] Vérifier que les données demo sont clairement identifiées.
- [ ] Vérifier que les données demo sont supprimées ou remplacées avant la livraison finale.

## CDO

- [ ] Valider les cibles des KPI critiques.
- [ ] Valider les seuils PII_02 et PII_03.
- [ ] Participer à la revue mensuelle des changements de cible.
- [ ] Recevoir les escalades PII_02.
- [ ] Recevoir les escalades PII_03.
- [ ] Approuver les actions correctives pour les expositions PII critiques.
- [ ] Être informé des KPI rouges persistants.

## Exploitation et gouvernance

- [ ] Ajouter une revue hebdomadaire de 15 minutes.
- [ ] Passer en revue les KPI rouges.
- [ ] Passer en revue les KPI amber.
- [ ] Vérifier les tendances sur les 7 derniers points.
- [ ] Vérifier les SLA dépassés.
- [ ] Vérifier les escalades actives.
- [ ] Assigner les tickets aux premiers responsables.
- [ ] Documenter les corrections réalisées.
- [ ] Tenir la revue mensuelle des cibles.
- [ ] Empêcher les changements de cible destinés à masquer une dégradation.

## Checklist finale de livraison

- [ ] Chaque KPI possède une définition.
- [ ] Chaque KPI possède une formule.
- [ ] Chaque KPI possède une cible.
- [ ] Chaque KPI possède un propriétaire.
- [ ] Chaque KPI possède un premier responsable.
- [ ] Chaque KPI possède un délai SLA.
- [ ] Chaque KPI possède une règle d'escalade.
- [ ] Les tendances historiques sont disponibles.
- [ ] Les 14 KPI ont des mesures quotidiennes ou selon leur fréquence.
- [ ] Au moins un drill-down est démontrable sur un KPI rouge.
- [ ] Le pipeline quotidien est démontrable.
- [ ] Les tests unitaires passent.
- [ ] Les tests dbt passent ou les échecs sont expliqués.
- [ ] Les résultats GX sont disponibles.
- [ ] Les données PII sont protégées ou leurs expositions sont documentées.
- [ ] Les données demo ne sont plus présentées comme des données réelles.
- [ ] Le dashboard répond à la question du CDO.
- [ ] La démonstration finale est préparée.
