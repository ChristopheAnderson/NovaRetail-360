# NovaRetail 360 — Plateforme Unifiée MDM, Data Warehouse, EPM & Copilot IA

> **POC Avant-Vente Data & IA** conçu pour un groupe de distribution international (France, Maroc, Côte d'Ivoire, Bénin), aligné sur l'écosystème **Semarchy (xDI/xDM)**, **Google Cloud Platform (BigQuery/Vertex AI)**, **AWS** et **IBM (BI/EPM/watsonx)**.

## Problématique Métier
Un groupe multi-filiales fait face à trois défis classiques :
1. **Données clients silotées et dupliquées** (~18 % de doublons entre CRM, ERP et E-commerce).
2. **Pilotage financier (EPM) manuel** sous Excel, sans suivi temps réel des écarts *Budget vs Réel*.
3. **Manque d'anticipation commerciale** et dépendance à l'IT pour interroger les données.

## Solution Développée (Architecture End-to-End)
1. **Moteur MDM & Data Quality (`src/mdm/`) — Esprit Semarchy xDM** : standardisation, rapprochement exact & flou (`RapidFuzz`), règles de survivance, création du **Golden Record**, scores Qualité Avant/Après et journal d'audit complet.
2. **Pipeline ETL & Data Warehouse (`src/etl/` & `data/warehouse/`) — Esprit Semarchy xDI & GCP BigQuery** : nettoyage des anomalies ERP, chargement en **schéma en étoile** dans **DuckDB**, plus script **DDL BigQuery** prêt pour la production.
3. **Cockpit BI & Pilotage EPM (`app/main.py`) — Esprit IBM / Looker** : KPIs multi-pays, comparaison *Budget vs Réel* et alertes automatiques de dérive.
4. **Prévision des Ventes (`src/ml/`)** : modèle Scikit-learn (tendance + saisonnalité Fourier) validé par backtest temporel avec simulation de scénarios business.
5. **Copilot IA Dirigeant (`src/ai/`)** : interface *Talk to Your Data* traduisant les questions en français en requêtes SQL DuckDB (compatible **Google Gemini** + mode autonome intégré sans clé API).
6. **Module Avant-Vente & ROI (`docs/avant_vente/`)** : simulateur de ROI interactif pour CFO/DG et [Proposition Commerciale complète](docs/avant_vente/PROPOSITION_COMMERCIALE.md).

## Lancement Rapide en Local

```bash
python -m venv .venv
# Windows PowerShell :
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# (Optionnel : l'app génère automatiquement les données et le DWH au premier lancement)
python -m src.etl.generate_data
python -m src.etl.build_warehouse

streamlit run app/main.py
```

## Déploiement Gratuit (Streamlit Community Cloud)
1. Poussez ce dossier sur un dépôt GitHub.
2. Connectez le dépôt sur [share.streamlit.io](https://share.streamlit.io) avec le fichier principal `app/main.py`.
3. Au premier démarrage, l'application génère automatiquement les données synthétiques et le Data Warehouse DuckDB.

*Note de transparence : les données utilisées sont 100 % synthétiques et générées de manière reproductible à des fins de démonstration avant-vente.*
