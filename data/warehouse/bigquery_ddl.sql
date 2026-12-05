-- ============================================================================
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
