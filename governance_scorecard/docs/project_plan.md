# Plan de projet - Topic 7 : Governance Scorecard Dashboard

Question du CDO : *"Are we getting better at governance?"* -> réponse = KPI avec cibles + **tendances** + drill-down.

## Vue d'ensemble : qui livre quoi

| Rôle | Livrable | Dépend de |
|---|---|---|
| **Owner & Lead (toi)** | Définitions KPI, cibles, qui agit quand rouge + contrat de données + intégration finale | rien (démarre en premier) |
| Steward | Metadata dbt sur les modèles ShopFast (owner, steward, descriptions, tags pii) | liste des champs à mesurer (toi) |
| Custodian | Pipeline quotidien : artefacts dbt/GX -> table `governance.kpi_metrics` | contrat de table (toi) + metadata (Steward) |
| Quality & Privacy | KPI qualité + PII + tests unitaires des calculs | registre KPI (toi) + données |

## Étapes de TA partie (Owner & Lead)

### Phase 0 - Démarrage (jour 1) - à faire en premier, tout le monde attend ça
1. Créer le dépôt / dossier `governance_scorecard/` avec le contenu de ce livrable et le pousser sur le repo du groupe.
2. `pip install -r requirements-governance.txt`, puis `python -m governance.cli validate` et `pytest`.
3. Réunion de 30 min avec les 3 autres : valider **la liste des KPI**, le **contrat de la table** (`sql/metrics_contract.sql`)
   et la convention de metadata dbt (voir README, section "Convention de metadata").
4. Remplacer `person: "TBD"` par les vrais noms dans `kpi_definitions.yml`.

### Phase 1 - Définir les KPI (jours 1-2)
5. Relire `governance/kpi_definitions.yml` : pour chaque KPI -> **définition, formule, cible, owner** (critère de réussite n°1).
6. Ajuster les cibles / seuils d'alerte après avoir vu les premières vraies valeurs (baseline) : une cible à 100 % qui est rouge
   le jour 1 est normale, mais une cible irréaliste n'aide pas le CDO.
7. Lancer `python -m governance.cli catalog` -> génère `docs/kpi_catalog.md` (le document à montrer au CDO).

### Phase 2 - Qui agit quand c'est rouge (jours 2-3)
8. Valider avec chaque rôle les champs `acts_when_red` (responsable, délai SLA, escalade) et `docs/raci_escalation.md`.
9. Faire intégrer `who_acts()` / `needs_escalation()` dans le dashboard (le Lead s'en charge, voir phase 4).

### Phase 3 - Débloquer l'équipe (jours 2-4)
10. `python scripts/seed_demo_metrics.py` génère 60 jours de **fausses** données pour que le dashboard soit développé
    avant que le pipeline du Custodian soit prêt. Remplacer par les vraies données dès que possible.
11. Vérifier que le Custodian écrit bien dans `governance.kpi_metrics` (1 ligne `global` par KPI et par jour + lignes `model` pour le drill-down).

### Phase 4 - Intégration dashboard (jours 4-7)
12. Construire / valider le dashboard Streamlit (ou Metabase) avec : tuiles KPI (valeur, statut, cible, flèche de tendance),
    courbes de tendance 30-60 jours, tableau "qui agit" (via `who_acts`), drill-down KPI rouge -> modèle/colonne à corriger.
13. Vérifier chaque critère "You succeed if" (checklist ci-dessous).

### Phase 5 - Livraison (jour 7+)
14. Revue finale : tous les tests passent (`pytest`), catalog à jour, dashboard démontrable de bout en bout, courte démo + slide
    "Are we getting better?" avec les tendances.

## Checklist "You succeed if"

- [ ] Chaque KPI : définition, formule, cible, owner (`kpi_catalog.md`, validé par `validate`)
- [ ] Tendances et pas seulement des valeurs ponctuelles (historique quotidien dans `kpi_metrics`, flèche `trend()`)
- [ ] Drill-down d'un KPI rouge jusqu'à la table à corriger (lignes `scope_type = model/column`)
- [ ] Pipeline quotidien du Custodian (pas un one-shot)
- [ ] Tests unitaires des calculs de KPI (Quality & Privacy) + tests du registre (`tests/`)

## Ordre de dépendance (pour ne pas bloquer les autres)

`Lead: KPI + contrat` -> `Steward: metadata` + `Custodian: pipeline` -> `Quality & Privacy: KPI qualité/PII` -> `Lead: dashboard + revue`
