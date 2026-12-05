"""Pipeline ETL & Construction du Data Warehouse en Étoile (DuckDB + DDL BigQuery).

Orchestre :
1. Lecture des sources brutes (CRM, ERP, Finance Budget, Référentiels).
2. Exécution du moteur MDM (déduplication & Golden Record).
3. Nettoyage des anomalies ERP (transactions dupliquées, quantités négatives).
4. Chargement dans DuckDB en schéma en étoile :
   - dim_customer_golden
   - dim_store
   - dim_product
   - dim_date
   - fact_sales
   - fact_budget
   - mdm_crosswalk, mdm_merge_audit, mdm_quality_summary
5. Export d'un script DDL équivalent pour Google Cloud BigQuery.
"""

from __future__ import annotations

import json
from pathlib import Path
import duckdb
import pandas as pd

from src.mdm.mdm_engine import run_mdm_pipeline

BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"
WH_DIR = BASE_DIR / "data" / "warehouse"
DB_PATH = WH_DIR / "novaretail.duckdb"


BIGQUERY_DDL = """-- ============================================================================
-- NovaRetail 360 — DDL Cible Google Cloud BigQuery (Schéma en Étoile)
-- Équivalent production GCP du Data Warehouse local DuckDB
-- Partitionné par date et clusterisé par pays/catégorie pour optimiser les coûts
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS `novaretail_dwh`
OPTIONS(location = 'EU', description = 'Data Warehouse unifié MDM, BI et EPM NovaRetail 360');

CREATE TABLE IF NOT EXISTS `novaretail_dwh.dim_customer_golden` (
  golden_customer_id STRING NOT NULL,
  full_name STRING,
  email STRING,
  phone STRING,
  country STRING,
  segment STRING,
  sources_count INT64,
  sources_merged STRING,
  last_updated_at DATE
)
CLUSTER BY country, segment;

CREATE TABLE IF NOT EXISTS `novaretail_dwh.dim_store` (
  store_id STRING NOT NULL,
  store_name STRING,
  country STRING,
  country_code STRING,
  region STRING
);

CREATE TABLE IF NOT EXISTS `novaretail_dwh.dim_product` (
  product_id STRING NOT NULL,
  product_name STRING,
  category STRING,
  unit_price FLOAT64,
  unit_cost FLOAT64
);

CREATE TABLE IF NOT EXISTS `novaretail_dwh.fact_sales` (
  transaction_id STRING NOT NULL,
  transaction_date DATE NOT NULL,
  golden_customer_id STRING NOT NULL,
  store_id STRING NOT NULL,
  product_id STRING NOT NULL,
  quantity INT64,
  unit_price_net FLOAT64,
  discount_rate FLOAT64,
  revenue_eur FLOAT64,
  cost_eur FLOAT64,
  margin_eur FLOAT64
)
PARTITION BY DATE_TRUNC(transaction_date, MONTH)
CLUSTER BY store_id, product_id;

CREATE TABLE IF NOT EXISTS `novaretail_dwh.fact_budget` (
  budget_month DATE NOT NULL,
  country STRING NOT NULL,
  category STRING NOT NULL,
  budget_revenue_eur FLOAT64,
  budget_margin_eur FLOAT64
)
PARTITION BY budget_month
CLUSTER BY country, category;
"""


def build_warehouse() -> dict:
    WH_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load raw CSVs
    crm_raw = pd.read_csv(RAW_DIR / "crm_customers_raw.csv")
    erp_raw = pd.read_csv(RAW_DIR / "erp_sales_raw.csv")
    budget_raw = pd.read_csv(RAW_DIR / "finance_budget_raw.csv")
    dim_store = pd.read_csv(RAW_DIR / "ref_stores.csv")
    dim_product = pd.read_csv(RAW_DIR / "ref_products.csv")

    # 2. Run MDM Pipeline (Semarchy xDM mindset)
    mdm_res = run_mdm_pipeline(crm_raw, fuzzy_threshold=86)
    dim_customer_golden = mdm_res["golden_customers"]
    mdm_crosswalk = mdm_res["crosswalk"]
    mdm_merge_audit = mdm_res["merge_audit"]

    # 3. Clean ERP Sales (Semarchy xDI / ETL mindset)
    raw_tx_count = len(erp_raw)
    erp_clean = erp_raw.drop_duplicates(subset=["transaction_id"]).copy()
    dup_tx_removed = raw_tx_count - len(erp_clean)

    neg_qty_mask = erp_clean["quantity"] <= 0
    neg_qty_removed = int(neg_qty_mask.sum())
    erp_clean = erp_clean.loc[~neg_qty_mask].copy()

    # Map source_customer_id -> golden_customer_id
    erp_clean = erp_clean.merge(
        mdm_crosswalk[["source_customer_id", "golden_customer_id"]],
        on="source_customer_id",
        how="left",
    )
    erp_clean["transaction_date"] = pd.to_datetime(erp_clean["transaction_date"]).dt.date
    erp_clean["margin_eur"] = (erp_clean["revenue_eur"] - erp_clean["cost_eur"]).round(2)

    fact_sales = erp_clean[[
        "transaction_id", "transaction_date", "golden_customer_id",
        "store_id", "product_id", "quantity", "unit_price_net",
        "discount_rate", "revenue_eur", "cost_eur", "margin_eur",
    ]].copy()

    # 4. Prepare dim_date & fact_budget
    dates = pd.date_range("2025-01-01", "2026-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date_key": dates.date,
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_num": dates.month,
        "year_month": dates.strftime("%Y-%m"),
        "month_start": dates.to_period("M").to_timestamp().date,
    })

    fact_budget = budget_raw.copy()
    fact_budget["budget_month"] = pd.to_datetime(fact_budget["budget_month"]).dt.date

    mdm_quality_summary = pd.DataFrame([
        {"stage": "Avant MDM (Brut)", **mdm_res["metrics_before"]},
        {"stage": "Après MDM (Golden Record)", **mdm_res["metrics_after"]},
    ])

    # 5. Write Star Schema to DuckDB
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = duckdb.connect(str(DB_PATH))
    con.register("v_dim_customer", dim_customer_golden)
    con.register("v_dim_store", dim_store)
    con.register("v_dim_product", dim_product)
    con.register("v_dim_date", dim_date)
    con.register("v_fact_sales", fact_sales)
    con.register("v_fact_budget", fact_budget)
    con.register("v_crosswalk", mdm_crosswalk)
    con.register("v_audit", mdm_merge_audit)
    con.register("v_quality", mdm_quality_summary)
    con.register("v_crm_raw", crm_raw)

    con.execute("CREATE TABLE dim_customer_golden AS SELECT * FROM v_dim_customer")
    con.execute("CREATE TABLE dim_store AS SELECT * FROM v_dim_store")
    con.execute("CREATE TABLE dim_product AS SELECT * FROM v_dim_product")
    con.execute("CREATE TABLE dim_date AS SELECT * FROM v_dim_date")
    con.execute("CREATE TABLE fact_sales AS SELECT * FROM v_fact_sales")
    con.execute("CREATE TABLE fact_budget AS SELECT * FROM v_fact_budget")
    con.execute("CREATE TABLE mdm_crosswalk AS SELECT * FROM v_crosswalk")
    con.execute("CREATE TABLE mdm_merge_audit AS SELECT * FROM v_audit")
    con.execute("CREATE TABLE mdm_quality_summary AS SELECT * FROM v_quality")
    con.execute("CREATE TABLE staging_crm_raw AS SELECT * FROM v_crm_raw")

    # Helpful BI/EPM analytical view
    con.execute("""
        CREATE VIEW vw_epm_budget_vs_actual AS
        WITH actuals AS (
            SELECT
                CAST(DATE_TRUNC('month', s.transaction_date) AS DATE) AS month_start,
                st.country,
                p.category,
                ROUND(SUM(s.revenue_eur), 2) AS actual_revenue_eur,
                ROUND(SUM(s.margin_eur), 2) AS actual_margin_eur,
                COUNT(DISTINCT s.transaction_id) AS tx_count,
                COUNT(DISTINCT s.golden_customer_id) AS active_customers
            FROM fact_sales s
            JOIN dim_store st ON s.store_id = st.store_id
            JOIN dim_product p ON s.product_id = p.product_id
            GROUP BY 1, 2, 3
        )
        SELECT
            b.budget_month AS month_start,
            b.country,
            b.category,
            COALESCE(a.actual_revenue_eur, 0) AS actual_revenue_eur,
            b.budget_revenue_eur,
            ROUND(COALESCE(a.actual_revenue_eur, 0) - b.budget_revenue_eur, 2) AS revenue_variance_eur,
            ROUND((COALESCE(a.actual_revenue_eur, 0) - b.budget_revenue_eur) / NULLIF(b.budget_revenue_eur, 0) * 100, 2) AS revenue_variance_pct,
            COALESCE(a.actual_margin_eur, 0) AS actual_margin_eur,
            b.budget_margin_eur,
            ROUND(COALESCE(a.actual_margin_eur, 0) - b.budget_margin_eur, 2) AS margin_variance_eur,
            COALESCE(a.tx_count, 0) AS tx_count,
            COALESCE(a.active_customers, 0) AS active_customers
        FROM fact_budget b
        LEFT JOIN actuals a
          ON b.budget_month = a.month_start
         AND b.country = a.country
         AND b.category = a.category
    """)
    con.close()

    # Export BigQuery DDL & ETL metadata
    (WH_DIR / "bigquery_ddl.sql").write_text(BIGQUERY_DDL, encoding="utf-8")

    summary = {
        "crm_raw_records": len(crm_raw),
        "golden_records": len(dim_customer_golden),
        "duplicates_resolved": mdm_res["duplicates_resolved"],
        "quality_before": mdm_res["metrics_before"],
        "quality_after": mdm_res["metrics_after"],
        "erp_raw_tx": raw_tx_count,
        "erp_clean_tx": len(fact_sales),
        "dup_tx_removed": dup_tx_removed,
        "neg_qty_removed": neg_qty_removed,
    }
    (WH_DIR / "etl_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_warehouse()
    print("=== Data Warehouse NovaRetail 360 construit avec succès ===")
    print(json.dumps(res, indent=2, ensure_ascii=False))
