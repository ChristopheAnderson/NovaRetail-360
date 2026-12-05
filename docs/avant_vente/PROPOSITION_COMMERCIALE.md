# Proposition Commerciale & Note de Cadrage — NovaRetail 360
**Client :** NovaRetail Group (Direction Générale, Direction Financière & DSI — France, Maroc, Côte d'Ivoire, Bénin)  
**Objet :** Mise en place d'une Plateforme Unifiée MDM, Data Warehouse, Pilotage EPM & Copilot IA  
**Durée de déploiement cible :** 12 semaines (Méthodologie Agile / POC-to-Prod)

---

## 1. Synthèse Exécutive & Enjeux Client
NovaRetail Group connaît une forte croissance internationale (notamment en Afrique de l'Ouest), mais son pilotage est freiné par trois goulots d'étranglement :
1. **Fragmentation des données clients (~18 % de doublons)** entre CRM, ERP et E-commerce → campagnes marketing redondantes, vision 360° impossible.
2. **Consolidation budgétaire (EPM) manuelle sous Excel** → 10 jours de délai de clôture mensuelle et détection tardive des dérives budgétaires.
3. **Absence de prévisionnel automatisé** → surstocks ou ruptures sur les catégories à forte marge.

**Notre recommandation :** Déployer une plateforme Data & IA modulaire, gouvernée et évolutive s'appuyant sur **Semarchy (xDI/xDM)**, **Google Cloud Platform (BigQuery + Vertex AI)** et une couche **BI / EPM**.

---

## 2. Architecture Cible Recommandée

| Couche | Solution Recommandée (Production) | Implémentation dans le POC |
| :--- | :--- | :--- |
| **Intégration (ETL/ELT)** | **Semarchy xDI** (ou Cloud Dataflow) | Pipeline Python automatisé (contrôles d'anomalies ERP) |
| **Master Data Management** | **Semarchy xDM** (Golden Record & Data Quality) | Moteur MDM Python + RapidFuzz + règles de survivance + audit |
| **Data Warehouse Cloud** | **Google Cloud BigQuery** (partitionné & clusterisé) | **DuckDB** (schéma en étoile) + DDL BigQuery prêt à l'emploi |
| **BI & Pilotage EPM** | **Looker** + **IBM Planning Analytics** | Cockpit interactif multi-filiales (Budget vs Réel + alertes) |
| **Machine Learning & GenAI** | **Vertex AI / Gemini** (ou **IBM watsonx.ai**) | Modèle de prévision 3 mois + Copilot IA Text-to-SQL |

---

## 3. Planning de Déploiement (12 Semaines)

| Phase | Semaines | Livrables Clés |
| :--- | :---: | :--- |
| **Phase 1 — Cadrage & Gouvernance** | S1 – S2 | Dictionnaire de données, règles MDM, architecture validée |
| **Phase 2 — Socle ETL, MDM & DWH** | S3 – S6 | Flux Semarchy xDI, Golden Record xDM, Data Warehouse BigQuery |
| **Phase 3 — BI, EPM & Prévision ML** | S7 – S9 | Tableaux de bord Direction, suivi Budget vs Réel, modèle prévisionnel |
| **Phase 4 — Copilot IA & Recette** | S10 – S11 | Assistant Text-to-SQL sécurisé, tests utilisateurs (UAT) |
| **Phase 5 — Mise en Production & Formation** | S12 | Bascule production, formation métiers & transfert de compétences |

---

## 4. Macro-Chiffrage (Estimation Indicative)

| Profil | Charge (Jours/Homme) | TJM Indicatif (€) | Total (€) |
| :--- | :---: | :---: | :---: |
| Architecte Data / Cloud (GCP & Semarchy) | 18 JH | 850 € | 15 300 € |
| Consultant MDM / Data Quality | 25 JH | 700 € | 17 500 € |
| Data Engineer (ETL & BigQuery) | 30 JH | 650 € | 19 500 € |
| Consultant BI / EPM & Data Scientist | 25 JH | 700 € | 17 500 € |
| Ingénieur IA Générative (Copilot) | 12 JH | 750 € | 9 000 € |
| Chef de Projet / Accompagnement | 15 JH | 750 € | 11 250 € |
| **Total Prestation Build** | **125 JH** | — | **90 050 €** |
| Licences & Infrastructure Cloud (An 1 estimé) | — | — | **24 950 €** |
| **Budget Global Année 1** | — | — | **115 000 €** |

---

## 5. Estimation du Retour sur Investissement (ROI)
Pour une base de **100 000 clients** (18 % de doublons à 4 €/an) et **120 h/mois** de reporting Excel économisées (55 €/h) :
- **Économies MDM (suppression doublons & ciblage)** : **72 000 € / an**
- **Gains productivité Finance / BI (automatisation EPM)** : **79 200 € / an**
- **Gains bruts annuels totaux** : **151 200 € / an**
- **Coût Run annuel (Cloud + MCO)** : 24 000 € / an → **Gain net annuel : 127 200 €**
- **Délai de retour sur investissement (Payback) : ~10,8 mois**
- **ROI net sur 3 ans : +178 %**

*(Tous ces paramètres sont ajustables en direct devant le client dans l'onglet 5 de l'application NovaRetail 360.)*
