"""Copilot IA Dirigeant Multi-LLM (Text-to-SQL + Synthèse Exécutive sur DuckDB).

Chaîne de routage automatique (lit .env automatiquement) :
1. Groq (openai/gpt-oss-120b / openai/gpt-oss-20b)
2. NVIDIA NIM (nvidia/nemotron-3.5-lightning-30b-a3b)
3. OpenRouter
4. Google Gemini (optionnel)
5. Mode Autonome (routeur sémantique intégré) — garantit une démo 100 % fiable.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]

SCHEMA_CONTEXT = """
Tables disponibles dans DuckDB (NovaRetail 360) :
- dim_customer_golden(golden_customer_id, full_name, email, phone, country, segment, sources_count, sources_merged, last_updated_at)
- dim_store(store_id, store_name, country, country_code, region)
- dim_product(product_id, product_name, category, unit_price, unit_cost)
- fact_sales(transaction_id, transaction_date, golden_customer_id, store_id, product_id, quantity, unit_price_net, discount_rate, revenue_eur, cost_eur, margin_eur)
- fact_budget(budget_month, country, category, budget_revenue_eur, budget_margin_eur)
- vw_epm_budget_vs_actual(month_start, country, category, actual_revenue_eur, budget_revenue_eur, revenue_variance_eur, revenue_variance_pct, actual_margin_eur, budget_margin_eur, margin_variance_eur, tx_count, active_customers)
- mdm_merge_audit(golden_customer_id, golden_name, country, merged_records, source_ids, raw_names, match_rule, confidence_score)
Pays exacts dans la base : 'France', 'Maroc', 'Côte d''Ivoire', 'Bénin'. Années : 2025 et 2026.
"""

SUGGESTED_QUESTIONS = [
    "Quelle filiale a le plus gros écart négatif par rapport au budget en 2026 ?",
    "Quel est le chiffre d'affaires et la marge par pays ?",
    "Quels sont les 5 magasins les plus performants ?",
    "Quels sont les 5 produits les plus rentables ?",
    "Combien de doublons clients ont été fusionnés par pays (MDM) ?",
    "Quelle est la répartition du chiffre d'affaires par segment client ?",
]


def _load_env_file() -> dict[str, str]:
    env_vals = dict(os.environ)
    try:
        import streamlit as st
        for k, v in st.secrets.items():
            if isinstance(v, str):
                env_vals.setdefault(str(k), v)
    except Exception:
        pass
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_vals.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env_vals


def _call_openai_compat(url: str, api_key: str, model: str, system: str, user: str, max_tokens: int = 500) -> str | None:
    if not api_key:
        return None
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.1,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "NovaRetail360/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=18) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        msg = body["choices"][0]["message"]
        return (msg.get("content") or "").strip() or None


def _call_multi_llm(system: str, user: str, api_key_override: str | None = None, max_tokens: int = 450) -> tuple[str | None, str]:
    """Essaie les fournisseurs LLM disponibles par ordre de rapidité et fiabilité."""
    env = _load_env_file()
    providers = [
        ("Groq (gpt-oss-120b)", "https://api.groq.com/openai/v1/chat/completions", env.get("GROQ_API_KEY", ""), "openai/gpt-oss-120b"),
        ("Groq (gpt-oss-20b)", "https://api.groq.com/openai/v1/chat/completions", env.get("GROQ_API_KEY", ""), "openai/gpt-oss-20b"),
        ("NVIDIA NIM", "https://integrate.api.nvidia.com/v1/chat/completions", env.get("NVIDIA_API_KEY", ""), env.get("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")),
        ("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", env.get("OPENROUTER_API_KEY", ""), "openai/gpt-oss-20b:free"),
    ]
    for label, url, key, model in providers:
        if not key:
            continue
        try:
            txt = _call_openai_compat(url, key, model, system, user, max_tokens=max_tokens)
            if txt:
                return txt, label
        except Exception:
            continue

    # Optional Gemini fallback
    g_key = (api_key_override or env.get("GEMINI_API_KEY", "")).strip()
    if g_key:
        try:
            from google import genai
            client = genai.Client(api_key=g_key)
            resp = client.models.generate_content(model="gemini-2.0-flash", contents=f"{system}\n\n{user}")
            txt = (resp.text or "").strip()
            if txt:
                return txt, "Google Gemini"
        except Exception:
            pass

    return None, "Autonome (Moteur Sémantique Intégré)"


def _is_safe_select(sql: str) -> bool:
    cleaned = sql.strip().strip(";").upper()
    if not (cleaned.startswith("SELECT") or cleaned.startswith("WITH")):
        return False
    forbidden = ["DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ", "CREATE ", "ATTACH ", "COPY "]
    return not any(tok in cleaned for tok in forbidden)


def _clean_sql(raw: str) -> str:
    txt = raw.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", txt, flags=re.IGNORECASE | re.DOTALL)
    if m:
        txt = m.group(1).strip()
    return txt.strip().rstrip(";")


def _fallback_nl_to_sql(question: str) -> tuple[str, str]:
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


def ask_copilot(db_path: str, question: str, api_key: str | None = None) -> dict:
    """Traduit la question en SQL via Multi-LLM, exécute sur DuckDB et génère un insight métier."""
    sql_system = (
        "Tu es un expert SQL DuckDB pour le Data Warehouse NovaRetail 360. "
        "Retourne UNIQUEMENT une requête SQL SELECT DuckDB valide (sans explication, sans texte autour). "
        "Utilise des alias clairs en français sans accents ni espaces (ex: CA_EUR, Pays, Ecart_EUR). "
        "Limite à 15 lignes maximum.\n" + SCHEMA_CONTEXT
    )

    raw_sql, mode = _call_multi_llm(sql_system, f"Question métier : {question}", api_key_override=api_key, max_tokens=800)
    sql = _clean_sql(raw_sql) if raw_sql else ""
    insight = ""

    if not sql or not _is_safe_select(sql):
        sql, insight = _fallback_nl_to_sql(question)
        mode = "Autonome (Moteur Sémantique Intégré)"

    con = duckdb.connect(db_path, read_only=True)
    try:
        df = con.execute(sql).df()
        if df.empty:
            raise ValueError("Résultat vide")
    except Exception:
        sql, insight = _fallback_nl_to_sql(question)
        mode = "Autonome (Fallback sécurisé)"
        df = con.execute(sql).df()
    finally:
        con.close()

    # Generate executive commentary via Multi-LLM
    preview_csv = df.head(8).to_csv(index=False)
    insight_prompt = (
        f"Question du dirigeant : {question}\n"
        f"Données obtenues du Data Warehouse :\n{preview_csv}\n"
        "Rédige en 2 phrases concises en français : (1) le constat chiffré clé, (2) une recommandation business actionnable."
    )
    ai_insight, insight_mode = _call_multi_llm(
        "Tu es un Directeur Conseil Data & IA (style KPS Groupe) qui parle à un DG/CFO.",
        insight_prompt,
        api_key_override=api_key,
        max_tokens=500,
    )
    if ai_insight:
        insight = ai_insight
        if "Autonome" in mode:
            mode = f"SQL Autonome + Synthèse {insight_mode}"
    elif not insight and not df.empty:
        first_row = df.iloc[0].to_dict()
        insight = f"Résultat principal ({len(df)} lignes) : " + ", ".join(f"{k}={v}" for k, v in list(first_row.items())[:4])

    return {
        "mode": mode,
        "sql": sql,
        "data": df,
        "insight": insight,
    }
