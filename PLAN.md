# Plan de Développement — Projet 1 : NovaRetail 360
**Sous-titre :** Plateforme Unifiée MDM, Data Warehouse, Pilotage BI/EPM & Copilot IA pour un Groupe de Distribution International

---

## 1. Contexte Client & Problématique Métier
**Client fictif :** *NovaRetail Group* (filiales en France, Maroc, Côte d'Ivoire, Bénin).  
**Douleurs identifiées :**
1. **Données clients fragmentées et dupliquées** (~18 % de doublons entre CRM, ERP et e-commerce) → surcoûts marketing et mauvaise connaissance client.
2. **Reporting lent et manuel** (consolidation Excel mensuelle) → aucun suivi temps réel des écarts **Budget vs Réel (EPM)**.
3. **Décisions réactives** → absence de prévision des ventes et dépendance à l'IT pour la moindre question métier.

---

## 2. Architecture Cible & Alignement KPS

```text
[Sources Brutes: CRM + ERP + Budget]
          │
          ▼  (Esprit Semarchy xDI / xDM)
[ETL & Moteur MDM : Nettoyage, Règles Qualité, Fuzzy Matching -> Golden Record]
          │
          ▼  (Esprit GCP BigQuery / DuckDB)
[Data Warehouse en Étoile : fact_sales, fact_budget, dim_customer_golden, dim_store, dim_product, dim_date]
          │
          ├──► Cockpit BI & EPM (KPIs multi-pays + Budget vs Réel)
          ├──► Module ML (Prévision des ventes à 3 mois + scénarios)
          ├──► Copilot IA Dirigeant (Questions en français -> SQL -> Graphique + Insight)
          └──► Simulateur ROI & Architecture Cloud (GCP vs AWS + Semarchy)
```

---

## 3. Arborescence du Projet

```text
01_NovaRetail360_MDM_BI_EPM_IA/
├── data/
│   ├── raw/                 # CSV sources sales (crm_customers, erp_sales, finance_budget)
│   └── warehouse/           # Base DuckDB (novaretail.duckdb) + scripts DDL BigQuery
├── src/
│   ├── etl/                 # Génération données + pipeline ETL -> Star Schema
│   ├── mdm/                 # Règles qualité, déduplication (RapidFuzz), Golden Record
│   ├── ml/                  # Modèle Scikit-learn de prévision des ventes (3 mois)
│   └── ai/                  # Copilot Text-to-SQL (Gemini/OpenAI + mode démo autonome)
├── app/                     # Application Streamlit (5 onglets professionnels)
├── docs/
│   └── avant_vente/         # Proposition commerciale, chiffrage JH, architecture, ROI
├── requirements.txt
├── README.md
└── PLAN.md
```

---

## 4. Étapes de Développement

### Étape 1 — Génération des données réalistes (`src/etl/generate_data.py`)
- Générer 24 mois d'historique pour 4 pays (France, Maroc, Côte d'Ivoire, Bénin), 12 magasins, 30 produits, ~2 500 clients CRM volontairement « sales » (fautes d'orthographe, doublons inter-filiales, emails/téléphones manquants, formats de dates incohérents).
- Générer les ventes ERP et les budgets mensuels Finance (EPM).

### Étape 2 — Moteur MDM & Qualité de Données (`src/mdm/`)
- Calculer les métriques de **Data Quality** avant traitement : Complétude, Unicité, Validité, Score Global (/100).
- Implémenter le rapprochement flou (**RapidFuzz**) + règles de survivance (*survivorship rules*) pour construire le **Golden Record** (table `dim_customer_golden`) et un journal d'audit des fusions.
- Recalculer les métriques après MDM pour montrer le gain mesurable.

### Étape 3 — Pipeline ETL & Data Warehouse (`src/etl/` & `data/warehouse/`)
- Charger les tables propres en **schéma en étoile** dans **DuckDB**.
- Fournir un script SQL équivalent prêt pour **Google Cloud BigQuery** (pour illustrer le déploiement GCP).

### Étape 4 — Prévision ML (`src/ml/`) & Copilot IA (`src/ai/`)
- **ML :** Modèle de prévision des ventes sur 3 mois par filiale avec métriques (MAE, MAPE) et simulateur de scénarios.
- **Copilot IA :** Traduction de questions métier en français vers SQL sur DuckDB, exécution sécurisée (lecture seule), génération automatique d'un résumé exécutif. Fonctionne avec clé API LLM **et** avec un moteur intégré sans clé pour garantir une démo 100 % fiable.

### Étape 5 — Application Web Interactive (`app/main.py`)
5 onglets clairs, design soigné :
1. **MDM & Qualité de Données** (Avant/Après, inspecteur de doublons fusionnés, Golden Records).
2. **Cockpit BI & EPM** (CA, Marge, Écarts Budget vs Réel, filtres pays/période).
3. **Prévision des Ventes (ML)** (Courbes historiques + prévisions + simulation).
4. **Assistant IA Dirigeant** (Chat analytique + SQL transparent + graphiques).
5. **Avant-Vente : Simulateur ROI & Architecture** (Calculateur financier + comparaison GCP/AWS/Semarchy).

### Étape 6 — Dossier Avant-Vente & Déploiement (`docs/avant_vente/` & `README.md`)
- Rédiger la **Proposition Commerciale** (Problématique, Architecture, Planning 12 semaines, Chiffrage Jours/Homme, ROI).
- Préparer `requirements.txt` et déployer sur **Streamlit Community Cloud**.
