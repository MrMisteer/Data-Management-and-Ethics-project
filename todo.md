# TODO - Topic 7 : Governance Scorecard Dashboard

## Priorité 1 - Réunion initiale et conventions

- [x] Remplacer toutes les personnes `TBD` par les vrais noms dans `governance_scorecard/governance/kpi_definitions.yml`.
- [ ] Valider avec l'équipe les 14 KPI, leurs définitions, leurs formules et leurs cibles.
- [ ] Valider les règles d'escalade, les SLA et les responsables.
- [ ] Valider le contrat `governance.kpi_metrics` et les règles de drill-down.
- [x] Ajouter les vrais noms des propriétaires et stewards dans les métadonnées dbt.

## Owner & Lead

- [ ] Approuver la liste finale des KPI et leurs dimensions.
- [x] Vérifier les champs obligatoires de chaque KPI :
  - [x] définition ;
  - [x] formule ;
  - [x] numérateur ;
  - [x] dénominateur ;
  - [x] cible ;
  - [x] seuil warn ;
  - [x] propriétaire ;
  - [x] fréquence ;
  - [x] actions lorsqu'un KPI est rouge.
- [x] Vérifier les seuils avec une baseline réelle.
- [ ] Ajuster les cibles irréalistes via une pull request uniquement.
- [ ] Documenter chaque modification de cible lors de la revue mensuelle.
- [x] Maintenir le catalogue à jour avec `python -m governance.cli catalog`.
- [x] Construire le dashboard final Streamlit ou Metabase.
- [x] Ajouter sur le dashboard :
  - [x] les cartes de valeur des KPI ;
  - [x] le statut green, amber, red ou unknown ;
  - [x] la cible de chaque KPI ;
  - [ ] l'historique sur 30 à 60 jours ;
  - [x] les flèches de tendance via `trend()` ;
  - [x] le tableau « qui agit » via `who_acts()` ;
  - [x] les jours rouges consécutifs ;
  - [x] les échéances SLA ;
  - [x] les escalades ;
  - [x] le drill-down vers le modèle ou la colonne.
- [x] Répondre clairement à la question du CDO : *« Are we getting better at governance? »*
- [ ] Préparer une courte démonstration de bout en bout.
- [ ] Préparer une slide ou section finale résumant les tendances.
- [ ] Organiser la revue finale des KPI, du dashboard et des tests.

## Steward

- [x] Remplacer `TBD - Owner & Lead` dans les métadonnées dbt par les vrais responsables (Jérôme).
- [x] Remplacer `TBD - Steward` dans les métadonnées dbt par les vrais stewards (Sébastien).
- [x] Vérifier que chaque modèle dbt a une description non vide.
- [x] Vérifier que chaque modèle dbt contient `meta.owner`.
- [x] Vérifier que chaque modèle dbt contient `meta.steward`.
- [x] Compléter les descriptions de toutes les colonnes.
- [x] Ajouter `pii: true` aux colonnes contenant des données personnelles.
- [x] Ajouter `pii_category` aux colonnes PII.
- [ ] Décider et ajouter `masking` pour les colonnes PII exposées dans les marts (sans objet pour l'instant : aucun mart/analytics model n'existe, cf. `baseline_and_targets.md` - à reprendre si un mart est créé).
- [x] Vérifier les métadonnées dans `dbt/models/staging/_staging__models.yml`.
- [x] Corriger les modèles ou colonnes signalés par OWN_01 (100 % après remplacement des `TBD`, vérifié sur `dbt/target/manifest.json`).
- [x] Corriger les modèles ou colonnes signalés par OWN_02 (100 %, idem).
- [x] Corriger les descriptions signalées par DOC_01 (100 %).
- [x] Corriger les descriptions signalées par DOC_02 (100 %).
- [x] Corriger les classifications PII signalées par PII_01 (100 %).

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

> Mise à jour : les tests unitaires et les exécuteurs dbt/GX/Presidio sont implémentés.
> Les tests unitaires passent (45 tests). L'exécution dbt et les validations GX/Presidio
> sur la base staging restent à lancer dans un environnement avec ces dépendances installées.

### dbt tests

- [x] Ajouter des tests `unique` sur toutes les clés primaires.
- [x] Ajouter des tests `not_null` sur les clés primaires.
- [x] Ajouter les tests `relationships` existants ou complémentaires.
- [ ] Vérifier les tests uniques sur les données staging.
- [ ] Vérifier que les tests échouant apparaissent dans `run_results.json`.

### QUA_01 - dbt test pass rate

- [x] Vérifier que le calcul utilise uniquement les résultats `test`.
- [x] Compter les statuts `pass` et `warn` comme réussis.
- [x] Compter les statuts `error` et `fail` comme échoués.
- [x] Ajouter le drill-down vers les modèles contenant des tests échouants.

### QUA_02 - Great Expectations success rate

- [x] Initialiser ou finaliser le dossier Great Expectations.
- [x] Définir les expectations pour les données ShopFast.
- [ ] Exécuter les validations Great Expectations.
- [x] Stocker les résultats sous `great_expectations/uncommitted/validations`.
- [x] Vérifier que le collecteur lit les derniers résultats GX.
- [x] Ajouter le drill-down par table et colonne.

### QUA_03 - Duplicate primary-key rate

- [ ] Vérifier les doublons pour `stg_customers.customer_id`.
- [ ] Vérifier les doublons pour `stg_products.product_id`.
- [ ] Vérifier les doublons pour `stg_orders.order_id`.
- [ ] Vérifier les doublons pour `stg_order_items.order_item_id`.
- [ ] Vérifier les doublons pour `stg_payments.payment_id`.
- [ ] Vérifier les doublons pour `stg_support_tickets.ticket_id`.
- [ ] Dédupliquer les données à la source ou dans la couche staging.
- [x] Ajouter les tests `unique` correspondants.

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
- [x] Ajouter les normalisations dans les modèles staging.
- [x] Ajouter une expectation GX pour chaque règle importante.
- [x] Ajouter le drill-down `table.column`.

### PII_01 - PII columns classified

- [x] Identifier les colonnes PII avec les métadonnées dbt.
- [x] Identifier les colonnes PII avec un scan de noms ou Presidio.
- [ ] Vérifier que toute colonne PII détectée porte `meta.pii: true`.
- [x] Ajouter la catégorie PII pour chaque colonne concernée.
- [x] Produire la liste des colonnes PII non classifiées.

### PII_02 - Unprotected PII columns

- [x] Identifier tous les modèles marts ou modèles analytics.
- [x] Identifier les colonnes PII présentes dans ces modèles.
- [x] Identifier les colonnes sans valeur `masking`.
- [ ] Masker, hasher, retirer ou restreindre les données PII exposées.
- [ ] Vérifier que chaque colonne PII protégée possède une méthode explicite.

### PII_03 - PII in free text

- [x] Remplacer ou compléter la détection regex par Presidio Analyzer.
- [x] Analyser `stg_support_tickets.message`.
- [x] Analyser `stg_support_tickets.agent_notes`.
- [x] Détecter les noms, téléphones, emails et dates de naissance.
- [ ] Exécuter Presidio Anonymizer dans la couche curated.
- [ ] Restreindre l'accès aux données brutes contenant du PII.
- [x] Ajouter le nombre d'entités PII détectées par colonne.
- [x] Ajouter le drill-down vers les colonnes free-text concernées.

### Tests Quality & Privacy

- [x] Ajouter des tests unitaires pour les pourcentages.
- [x] Ajouter des tests unitaires pour les valeurs égales à zéro.
- [x] Ajouter des tests unitaires pour les dénominateurs nuls.
- [x] Ajouter des tests unitaires pour les clés dupliquées.
- [x] Ajouter des tests unitaires pour les clés étrangères orphelines.
- [x] Ajouter des tests unitaires pour les formats incorrects.
- [x] Ajouter des tests unitaires pour la détection PII.
- [x] Vérifier que tous les calculs utilisent les unités définies dans le registre.

## Dashboard

- [x] Lire les données depuis `governance.v_kpi_status`.
- [x] Ne pas recalculer les statuts dans le dashboard.
- [x] Lire les définitions depuis `kpi_registry.py`.
- [x] Afficher les informations suivantes pour chaque KPI :
  - [x] nom ;
  - [x] définition ;
  - [x] formule ;
  - [x] valeur ;
  - [x] unité ;
  - [x] cible ;
  - [x] seuil warn ;
  - [x] statut ;
  - [x] tendance ;
  - [x] propriétaire ;
  - [x] responsable quand rouge ;
  - [x] action corrective ;
  - [x] SLA ;
  - [x] escalade.
- [x] Ajouter une courbe d'évolution pour chaque KPI.
- [x] Permettre le filtrage par dimension.
- [x] Permettre le filtrage par période.
- [x] Permettre le filtrage par statut.
- [x] Permettre le drill-down depuis un KPI rouge.
- [x] Afficher les modèles ou colonnes concernés.
- [x] Afficher les valeurs historique, pas uniquement la valeur actuelle.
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
