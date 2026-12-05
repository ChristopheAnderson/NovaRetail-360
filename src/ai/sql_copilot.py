"""Copilot IA Dirigeant (Text-to-SQL sur le Data Warehouse DuckDB).

Fonctionne en deux modes :
1. Mode LLM (Google Gemini via GEMINI_API_KEY) pour traduire toute question libre en SQL DuckDB.
2. Mode Autonome (sans clé API) reposant sur un routeur sémantique couvrant les
   questions clés d'un DG / CFO / Directeur Commercial — garantissant une démo 100% fiable.
"""

from __future__ import annotations

import os
import re
import duckdb
import pandas as pd

SCHEMA_CONTEXT = """
Tables disponibles dans DuckDB (NovaRetail 360) :
- dim_customer_golden(golden_customer_id, full_name, email, phone, country, segment, sources_count, sources_merged, last_updated_at)
- dim_store(store_id, store_name, country, country_code, region)
- dim_product(product_id, product_name, category, unit_price, unit_cost)
- fact_sales(transaction_id, transaction_date, golden_customer_id, store_id, product_id, quantity, unit_price_net, discount_rate, revenue_eur, cost_eur, margin_eur)
- fact_budget(budget_month, country, category, budget_revenue_eur, budget_margin_eur)
- vw_epm_budget_vs_actual(month_start, country, category, actual_revenue_eur, budget_revenue_eur, revenue_variance_eur, revenue_variance_pct, actual_margin_eur, budget_margin_eur, margin_variance_eur, tx_count, active_customers)
- mdm_merge_audit(golden_customer_id, golden_name, country, merged_records, source_ids, raw_names, match_rule, confidence_score)
"""

SUGGESTED_QUESTIONS = [
    "Quelle filiale a le plus gros écart négatif par rapport au budget en 2026 ?",
    "Quel est le chiffre d'affaires et la marge par pays ?",
    "Quels sont les 5 magasins les plus performants ?",
    "Quels sont les 5 produits les plus rentables ?",
    "Combien de doublons clients ont été fusionnés par pays (MDM) ?",
    "Quelle est la répartition du chiffre d'affaires par segment client ?",
]


def _is_safe_select(sql: str) -> bool:
    cleaned = sql.strip().strip(";").upper()
    if not (cleaned.startswith("SELECT") or cleaned.startswith("WITH")):
        return False
    forbidden = ["DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ", "CREATE ", "ATTACH ", "COPY "]
    return not any(tok in cleaned for tok in forbidden)


def _fallback_nl_to_sql(question: str) -> tuple[str, str]:
    """Routeur sémantique autonome pour fonctionner sans clé API."""
    q = question.lower()

    if any(k in q for k in ["doublon", "mdm", "fusion", "golden", "qualité"]):
        sql = """
SELECT
    country AS Pays,
    COUNT(*) AS Groupes_Fusionnes,
    SUM(merged_records - 1) AS Doublons_Supprimes,
    ROUND(AVG(confidence_score), 1) AS Score_Confiance_Moyen
FROM mdm_merge_audit
GROUP BY 1
ORDER BY Doublons_Supprimes DESC
"""
        return sql.strip(), "Analyse MDM : répartition des doublons clients résolus par filiale."

    if any(k in q for k in ["écart", "ecart", "budget", "epm", "dérive", "derive", "objectif"]):
        year_filter = "WHERE EXTRACT(YEAR FROM month_start) = 2026" if "2026" in q else ""
        sql = f"""
SELECT
    country AS Pays,
    ROUND(SUM(actual_revenue_eur), 0) AS CA_Reel_EUR,
    ROUND(SUM(budget_revenue_eur), 0) AS Budget_EUR,
    ROUND(SUM(revenue_variance_eur), 0) AS Ecart_EUR,
    ROUND(SUM(revenue_variance_eur) / NULLIF(SUM(budget_revenue_eur), 0) * 100, 2) AS Ecart_Pct
FROM vw_epm_budget_vs_actual
{year_filter}
GROUP BY 1
ORDER BY Ecart_EUR ASC
"""
        return sql.strip(), "Pilotage EPM : comparaison du Chiffre d'Affaires Réel vs Budget par filiale."

    if any(k in q for k in ["magasin", "agence", "boutique", "store", "cotonou", "paris"]):
        sql = """
SELECT
    st.store_name AS Magasin,
    st.country AS Pays,
    COUNT(DISTINCT s.transaction_id) AS Nb_Ventes,
    ROUND(SUM(s.revenue_eur), 0) AS CA_EUR,
    ROUND(SUM(s.margin_eur), 0) AS Marge_EUR,
    ROUND(SUM(s.margin_eur) / NULLIF(SUM(s.revenue_eur), 0) * 100, 1) AS Taux_Marge_Pct
FROM fact_sales s
JOIN dim_store st ON s.store_id = st.store_id
GROUP BY 1, 2
ORDER BY CA_EUR DESC
LIMIT 5
"""
        return sql.strip(), "Top 5 des magasins par chiffre d'affaires et rentabilité."

    if any(k in q for k in ["produit", "rentable", "catégorie", "categorie", "article"]):
        sql = """
SELECT
    p.product_name AS Produit,
    p.category AS Categorie,
    SUM(s.quantity) AS Quantite_Vendue,
    ROUND(SUM(s.revenue_eur), 0) AS CA_EUR,
    ROUND(SUM(s.margin_eur), 0) AS Marge_EUR
FROM fact_sales s
JOIN dim_product p ON s.product_id = p.product_id
GROUP BY 1, 2
ORDER BY Marge_EUR DESC
LIMIT 5
"""
        return sql.strip(), "Top 5 des produits générant le plus de marge brute."

    if any(k in q for k in ["segment", "b2b", "b2c", "client"]):
        sql = """
SELECT
    c.segment AS Segment_Client,
    COUNT(DISTINCT c.golden_customer_id) AS Clients_Uniques,
    ROUND(SUM(s.revenue_eur), 0) AS CA_EUR,
    ROUND(SUM(s.revenue_eur) / NULLIF(COUNT(DISTINCT c.golden_customer_id), 0), 0) AS CA_Moyen_Par_Client
FROM fact_sales s
JOIN dim_customer_golden c ON s.golden_customer_id = c.golden_customer_id
GROUP BY 1
ORDER BY CA_EUR DESC
"""
        return sql.strip(), "Performance commerciale par segment client (basée sur les Golden Records MDM)."

    # Default: CA & Marge par pays
    sql = """
SELECT
    st.country AS Pays,
    COUNT(DISTINCT s.golden_customer_id) AS Clients_Actifs,
    ROUND(SUM(s.revenue_eur), 0) AS CA_EUR,
    ROUND(SUM(s.margin_eur), 0) AS Marge_EUR,
    ROUND(SUM(s.margin_eur) / NULLIF(SUM(s.revenue_eur), 0) * 100, 1) AS Taux_Marge_Pct
FROM fact_sales s
JOIN dim_store st ON s.store_id = st.store_id
GROUP BY 1
ORDER BY CA_EUR DESC
"""
    return sql.strip(), "Synthèse globale du chiffre d'affaires et de la marge par pays."


def _try_gemini_sql(question: str, api_key: str) -> str | None:
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        prompt = (
            "Tu es un expert SQL DuckDB pour NovaRetail 360. "
            "Retourne UNIQUEMENT une requête SQL SELECT valide (sans markdown, sans explication) "
            f"répondant à la question suivante.\n{SCHEMA_CONTEXT}\nQuestion : {question}"
        )
        resp = client.models.generate_content(model="gemini-2.0-flash", contents=prompt)
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```sql\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
        if _is_safe_select(raw):
            return raw
    except Exception:
        return None
    return None


def ask_copilot(db_path: str, question: str, api_key: str | None = None) -> dict:
    """Exécute la question en langage naturel sur DuckDB et retourne SQL + DataFrame + insight."""
    key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
    mode = "Autonome (Moteur Sémantique Intégré)"
    sql = None
    insight = ""

    if key:
        llm_sql = _try_gemini_sql(question, key)
        if llm_sql:
            sql = llm_sql
            mode = "Google Gemini (Text-to-SQL)"

    if not sql:
        sql, insight = _fallback_nl_to_sql(question)

    con = duckdb.connect(db_path, read_only=True)
    try:
        df = con.execute(sql).df()
    except Exception:
        sql, insight = _fallback_nl_to_sql(question)
        mode = "Autonome (Fallback sécurisé)"
        df = con.execute(sql).df()
    finally:
        con.close()

    if not insight and not df.empty:
        first_row = df.iloc[0].to_dict()
        insight = f"Résultat principal ({len(df)} lignes) : " + ", ".join(f"{k}={v}" for k, v in list(first_row.items())[:4])

    return {
        "mode": mode,
        "sql": sql,
        "data": df,
        "insight": insight,
    }
