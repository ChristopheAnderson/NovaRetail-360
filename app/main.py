"""NovaRetail 360 — Application Web Interactive (5 Onglets).

Vitrine End-to-End pour candidature E-Ingénieur d'Affaires Data & IA (KPS Groupe Bénin) :
1. MDM & Qualité de Données (esprit Semarchy xDI/xDM)
2. Cockpit BI & Pilotage EPM (Budget vs Réel, esprit IBM / GCP)
3. Prévision des Ventes (Machine Learning + simulation de scénarios)
4. Assistant IA Dirigeant (Text-to-SQL sur DuckDB)
5. Avant-Vente : Simulateur ROI & Architecture Cloud (GCP / AWS / Semarchy / IBM)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.etl import generate_data
from src.etl.build_warehouse import DB_PATH, WH_DIR, build_warehouse
from src.ml.forecasting import run_sales_forecast
from src.ai.sql_copilot import SUGGESTED_QUESTIONS, ask_copilot

st.set_page_config(
    page_title="NovaRetail 360 | Plateforme Data, MDM, EPM & IA",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom subtle executive styling
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .hero-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 60%, #7c5228 100%);
        color: white;
        padding: 1.4rem 1.8rem;
        border-radius: 12px;
        margin-bottom: 1.2rem;
    }
    .hero-banner h1 { margin: 0; font-size: 1.75rem; color: white; }
    .hero-banner p { margin: 0.35rem 0 0 0; opacity: 0.92; font-size: 0.96rem; }
    .badge {
        display: inline-block;
        background: rgba(255,255,255,0.16);
        border: 1px solid rgba(255,255,255,0.28);
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.78rem;
        margin-right: 0.4rem;
        margin-top: 0.55rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Initialisation du pipeline ETL, MDM et Data Warehouse...")
def ensure_warehouse_ready() -> str:
    if not DB_PATH.exists():
        generate_data.main()
        build_warehouse()
    return str(DB_PATH)


@st.cache_data(show_spinner=False)
def load_query(db_path: str, query: str) -> pd.DataFrame:
    con = duckdb.connect(db_path, read_only=True)
    try:
        return con.execute(query).df()
    finally:
        con.close()


def format_eur(val: float) -> str:
    return f"{val:,.0f} €".replace(",", " ")


db_path = ensure_warehouse_ready()
etl_summary_path = WH_DIR / "etl_summary.json"
etl_summary = json.loads(etl_summary_path.read_text(encoding="utf-8")) if etl_summary_path.exists() else {}

# Sidebar
with st.sidebar:
    st.markdown("### NovaRetail 360")
    st.caption("POC Avant-Vente Data & IA • Multi-filiales")
    st.divider()

    countries_all = ["France", "Maroc", "Côte d'Ivoire", "Bénin"]
    selected_countries = st.multiselect("Filiales / Pays", countries_all, default=countries_all)
    if not selected_countries:
        selected_countries = countries_all

    selected_years = st.multiselect("Années", [2025, 2026], default=[2025, 2026])
    if not selected_years:
        selected_years = [2025, 2026]

    st.divider()
    st.markdown("**Copilot IA (optionnel)**")
    gemini_key = st.text_input("Clé API Gemini", type="password", placeholder="Laisser vide = mode autonome")
    st.caption("Sans clé API, le moteur sémantique intégré reste 100 % fonctionnel.")

    st.divider()
    st.markdown("**Écosystème démontré**")
    st.caption("• Semarchy xDI / xDM (ETL & MDM)\n• GCP BigQuery / DuckDB (DWH)\n• IBM BI & EPM (Budget vs Réel)\n• ML & IA Générative (Copilot)")

# Hero Header
st.markdown(
    """
    <div class="hero-banner">
      <h1>NovaRetail 360 — Plateforme Unifiée MDM, Data Warehouse, EPM & IA</h1>
      <p>Démonstrateur avant-vente pour un groupe de distribution international (France, Maroc, Côte d'Ivoire, Bénin)</p>
      <span class="badge">Semarchy xDI / xDM</span>
      <span class="badge">GCP BigQuery / AWS</span>
      <span class="badge">IBM EPM & BI</span>
      <span class="badge">Machine Learning</span>
      <span class="badge">Copilot IA & ROI</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1. MDM & Qualité (Semarchy)",
    "2. Cockpit BI & EPM",
    "3. Prévision ML (3 mois)",
    "4. Copilot IA Dirigeant",
    "5. Avant-Vente : ROI & Cloud",
])

# ==============================================================================
# TAB 1: MDM & DATA QUALITY (SEMARCHY MINDSET)
# ==============================================================================
with tab1:
    st.subheader("Master Data Management (Golden Record) & Qualité de Données")
    st.caption(
        "Consolidation des référentiels clients issus de 3 systèmes (CRM Salesforce, ERP SAP, E-Commerce) "
        "par règles de standardisation, rapprochement flou (RapidFuzz) et règles de survivance."
    )

    q_df = load_query(db_path, "SELECT * FROM mdm_quality_summary")
    audit_df = load_query(db_path, "SELECT * FROM mdm_merge_audit ORDER BY confidence_score DESC")
    golden_df = load_query(db_path, "SELECT * FROM dim_customer_golden")

    before = q_df.iloc[0]
    after = q_df.iloc[1]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Enregistrements bruts", f"{int(before['records']):,}".replace(",", " "))
    c2.metric("Golden Records uniques", f"{int(after['records']):,}".replace(",", " "), f"-{int(before['records'] - after['records'])} doublons")
    c3.metric("Score Qualité Global", f"{after['overall_score']:.1f}/100", f"+{after['overall_score'] - before['overall_score']:.1f} pts")
    c4.metric("Validité (Email/Pays)", f"{after['validity']:.1f} %", f"+{after['validity'] - before['validity']:.1f} %")
    c5.metric("Anomalies ERP nettoyées", f"{etl_summary.get('dup_tx_removed', 0) + etl_summary.get('neg_qty_removed', 0)}", "ETL xDI")

    col_left, col_right = st.columns([1.15, 1])

    with col_left:
        melt_q = q_df.melt(
            id_vars=["stage"],
            value_vars=["completeness", "validity", "uniqueness", "overall_score"],
            var_name="Dimension",
            value_name="Score (%)",
        )
        dim_labels = {
            "completeness": "Complétude",
            "validity": "Validité",
            "uniqueness": "Unicité",
            "overall_score": "Score Global",
        }
        melt_q["Dimension"] = melt_q["Dimension"].map(dim_labels)
        fig_q = px.bar(
            melt_q,
            x="Dimension",
            y="Score (%)",
            color="stage",
            barmode="group",
            text_auto=".1f",
            title="Impact du MDM sur la Qualité des Données (Avant vs Après)",
            color_discrete_map={"Avant MDM (Brut)": "#94a3b8", "Après MDM (Golden Record)": "#1d4ed8"},
        )
        fig_q.update_layout(yaxis_range=[0, 108], legend_title_text="")
        st.plotly_chart(fig_q, use_container_width=True)

    with col_right:
        rule_counts = audit_df.groupby("match_rule", as_index=False)["merged_records"].count()
        rule_counts.columns = ["Règle de Rapprochement", "Groupes Fusionnés"]
        fig_rules = px.pie(
            rule_counts,
            names="Règle de Rapprochement",
            values="Groupes Fusionnés",
            hole=0.45,
            title="Répartition des Fusions MDM par Règle",
            color_discrete_sequence=["#1e3a8a", "#0f766e", "#b45309"],
        )
        st.plotly_chart(fig_rules, use_container_width=True)

    st.markdown("#### Journal d'Audit des Fusions (Traçabilité Gouvernance)")
    f_country = st.selectbox("Filtrer l'audit par pays", ["Tous"] + countries_all, key="mdm_country")
    audit_view = audit_df if f_country == "Tous" else audit_df[audit_df["country"] == f_country]
    st.dataframe(audit_view.head(50), use_container_width=True, hide_index=True)

    with st.expander("Explorer le Référentiel Client Unique (dim_customer_golden — extrait)"):
        st.dataframe(golden_df.head(40), use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 2: COCKPIT BI & EPM (BUDGET VS ACTUAL)
# ==============================================================================
with tab2:
    st.subheader("Cockpit Décisionnel BI & Pilotage Financier EPM (Budget vs Réel)")

    country_sql = ", ".join(f"'{c.replace(chr(39), chr(39)*2)}'" for c in selected_countries)
    year_sql = ", ".join(str(y) for y in selected_years)

    epm_df = load_query(
        db_path,
        f"""
        SELECT *
        FROM vw_epm_budget_vs_actual
        WHERE country IN ({country_sql})
          AND EXTRACT(YEAR FROM month_start) IN ({year_sql})
        ORDER BY month_start
        """,
    )

    total_rev = float(epm_df["actual_revenue_eur"].sum())
    total_bud = float(epm_df["budget_revenue_eur"].sum())
    var_rev = total_rev - total_bud
    var_pct = (var_rev / total_bud * 100.0) if total_bud else 0.0
    total_margin = float(epm_df["actual_margin_eur"].sum())
    margin_rate = (total_margin / total_rev * 100.0) if total_rev else 0.0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Chiffre d'Affaires Réel", format_eur(total_rev))
    k2.metric("Budget EPM", format_eur(total_bud))
    k3.metric("Écart Budget (Variance)", format_eur(var_rev), f"{var_pct:+.2f} %")
    k4.metric("Marge Brute", format_eur(total_margin), f"{margin_rate:.1f} % du CA")

    monthly_df = epm_df.groupby("month_start", as_index=False)[["actual_revenue_eur", "budget_revenue_eur", "actual_margin_eur"]].sum()

    fig_epm = go.Figure()
    fig_epm.add_trace(go.Bar(
        x=monthly_df["month_start"], y=monthly_df["actual_revenue_eur"],
        name="CA Réel (€)", marker_color="#1d4ed8",
    ))
    fig_epm.add_trace(go.Scatter(
        x=monthly_df["month_start"], y=monthly_df["budget_revenue_eur"],
        name="Budget EPM (€)", mode="lines+markers", line=dict(color="#b45309", width=3),
    ))
    fig_epm.update_layout(title="Suivi Mensuel : Chiffre d'Affaires Réel vs Budget EPM", hovermode="x unified")
    st.plotly_chart(fig_epm, use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        by_country = epm_df.groupby("country", as_index=False)[["actual_revenue_eur", "budget_revenue_eur", "revenue_variance_eur"]].sum()
        by_country["variance_pct"] = (by_country["revenue_variance_eur"] / by_country["budget_revenue_eur"] * 100).round(2)
        fig_c = px.bar(
            by_country.sort_values("actual_revenue_eur", ascending=False),
            x="country",
            y=["actual_revenue_eur", "budget_revenue_eur"],
            barmode="group",
            title="Performance par Filiale (Réel vs Budget)",
            labels={"value": "Montant (€)", "country": "Filiale", "variable": "Indicateur"},
            color_discrete_map={"actual_revenue_eur": "#0f766e", "budget_revenue_eur": "#cbd5e1"},
        )
        st.plotly_chart(fig_c, use_container_width=True)

    with col_b:
        by_cat = epm_df.groupby("category", as_index=False)[["actual_revenue_eur", "actual_margin_eur", "revenue_variance_eur"]].sum()
        fig_var = px.bar(
            by_cat.sort_values("revenue_variance_eur"),
            x="revenue_variance_eur",
            y="category",
            orientation="h",
            title="Écart Budgétaire par Catégorie Produit (€)",
            color="revenue_variance_eur",
            color_continuous_scale=["#dc2626", "#f59e0b", "#16a34a"],
            labels={"revenue_variance_eur": "Écart Réel - Budget (€)", "category": "Catégorie"},
        )
        st.plotly_chart(fig_var, use_container_width=True)

    # Automatic EPM alerts
    underperf = by_country[by_country["variance_pct"] < -1.0]
    if not underperf.empty:
        alerts = ", ".join(f"**{r['country']}** ({r['variance_pct']:+.2f} %)" for _, r in underperf.iterrows())
        st.warning(f"Alerte EPM — Filiales en retard par rapport au budget sur la période sélectionnée : {alerts}.")
    else:
        st.success("Pilotage EPM sain : toutes les filiales sélectionnées tiennent leurs objectifs budgétaires.")

# ==============================================================================
# TAB 3: MACHINE LEARNING FORECASTING
# ==============================================================================
with tab3:
    st.subheader("Prévision des Ventes à 3 Mois (Machine Learning) & Simulation de Scénarios")

    fc1, fc2 = st.columns([1, 1.5])
    with fc1:
        ml_country = st.selectbox("Périmètre de prévision", ["Tous les pays"] + countries_all)
    with fc2:
        shock_pct = st.slider(
            "Scénario commercial (choc de croissance sur les 3 prochains mois)",
            min_value=-15, max_value=25, value=0, step=1, format="%+d %%",
        )

    ml_res = run_sales_forecast(db_path, country=ml_country, horizon_months=3, growth_shock_pct=float(shock_pct))
    hist_df = ml_res["history"]
    fut_df = ml_res["forecast"]

    m1, m2, m3 = st.columns(3)
    m1.metric("CA Prévu (3 prochains mois)", format_eur(ml_res["total_forecast_eur"]), f"Scénario {shock_pct:+d} %")
    m2.metric("Précision Backtest (MAPE)", f"{ml_res['mape_pct']:.2f} %", "Validation temporelle")
    m3.metric("Erreur Moyenne (MAE)", format_eur(ml_res["mae_eur"]))

    fig_ml = go.Figure()
    fig_ml.add_trace(go.Scatter(
        x=hist_df["month_start"], y=hist_df["revenue_eur"],
        name="Historique Réel (€)", mode="lines+markers", line=dict(color="#1e3a8a", width=2.5),
    ))
    fig_ml.add_trace(go.Scatter(
        x=fut_df["month_start"], y=fut_df["upper_ci_eur"],
        mode="lines", line=dict(width=0), showlegend=False,
    ))
    fig_ml.add_trace(go.Scatter(
        x=fut_df["month_start"], y=fut_df["lower_ci_eur"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(180, 83, 9, 0.18)", name="Intervalle de confiance (90 %)",
    ))
    fig_ml.add_trace(go.Scatter(
        x=fut_df["month_start"], y=fut_df["forecast_eur"],
        name="Prévision ML (€)", mode="lines+markers", line=dict(color="#b45309", width=3, dash="dash"),
    ))
    fig_ml.update_layout(title=f"Projection du Chiffre d'Affaires — {ml_country}", hovermode="x unified")
    st.plotly_chart(fig_ml, use_container_width=True)

    st.markdown("#### Détail des Prévisions Mensuelles")
    fut_display = fut_df.copy()
    fut_display["month_start"] = fut_display["month_start"].dt.strftime("%Y-%m")
    fut_display.columns = ["Mois", "CA Prévu (€)", "Borne Basse 90% (€)", "Borne Haute 90% (€)"]
    st.dataframe(fut_display, use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 4: AI EXECUTIVE COPILOT (TALK TO YOUR DATA)
# ==============================================================================
with tab4:
    st.subheader("Copilot IA Dirigeant — Interrogez votre Data Warehouse en Langage Naturel")
    st.caption("Posez une question métier en français : le Copilot génère la requête SQL sur DuckDB, l'exécute et restitue les résultats.")

    st.markdown("**Questions rapides de démonstration :**")
    btn_cols = st.columns(3)
    selected_prompt = None
    for idx, q_text in enumerate(SUGGESTED_QUESTIONS):
        if btn_cols[idx % 3].button(q_text, key=f"sq_{idx}", use_container_width=True):
            selected_prompt = q_text

    user_q = st.text_input(
        "Ou saisissez votre propre question :",
        value=selected_prompt or SUGGESTED_QUESTIONS[0],
        placeholder="Ex : Quels sont les 5 magasins les plus performants ?",
    )

    if user_q:
        res_ai = ask_copilot(db_path, user_q, api_key=gemini_key)
        st.info(f"**Synthèse Copilot ({res_ai['mode']}) :** {res_ai['insight']}")

        df_out = res_ai["data"]
        col_tbl, col_viz = st.columns([1.1, 1])
        with col_tbl:
            st.dataframe(df_out, use_container_width=True, hide_index=True)
        with col_viz:
            num_cols = df_out.select_dtypes(include=[np.number]).columns.tolist()
            cat_cols = [c for c in df_out.columns if c not in num_cols]
            if cat_cols and num_cols and len(df_out) <= 15:
                fig_ai = px.bar(
                    df_out,
                    x=cat_cols[0],
                    y=num_cols[0],
                    title=f"{num_cols[0]} par {cat_cols[0]}",
                    color_discrete_sequence=["#1d4ed8"],
                )
                st.plotly_chart(fig_ai, use_container_width=True)

        with st.expander("Voir la requête SQL générée et exécutée sur le Data Warehouse"):
            st.code(res_ai["sql"], language="sql")

# ==============================================================================
# TAB 5: PRE-SALES ROI SIMULATOR & CLOUD ARCHITECTURE
# ==============================================================================
with tab5:
    st.subheader("Espace E-Ingénieur d'Affaires : Simulateur de ROI & Architecture Cible")
    st.caption("Outil de soutenance avant-vente pour démontrer la rentabilité financière d'un projet Data, MDM & IA à un CFO / DG.")

    s1, s2 = st.columns([1, 1.3])
    with s1:
        st.markdown("#### Hypothèses Client")
        n_clients = st.slider("Nombre de fiches clients en base", 10_000, 500_000, 100_000, step=10_000)
        dup_rate = st.slider("Taux estimé de doublons (%)", 5, 30, 18, step=1)
        cost_per_dup = st.slider("Coût annuel moyen d'un doublon (€)", 1, 15, 4, step=1)
        excel_hours = st.slider("Heures/mois économisées sur le reporting manuel", 20, 400, 120, step=10)
        hourly_cost = st.slider("Coût horaire chargé équipe Finance/BI (€)", 30, 120, 55, step=5)
        project_cost = st.slider("Investissement Projet (Build + Licences An 1, €)", 40_000, 350_000, 115_000, step=5_000)
        annual_run = st.slider("Coût Run & Cloud annuel (€)", 10_000, 80_000, 24_000, step=2_000)

    annual_mdm_savings = n_clients * (dup_rate / 100.0) * cost_per_dup
    annual_bi_savings = excel_hours * 12 * hourly_cost
    total_annual_gain = annual_mdm_savings + annual_bi_savings
    net_annual_after_run = total_annual_gain - annual_run
    payback_months = (project_cost / (net_annual_after_run / 12.0)) if net_annual_after_run > 0 else 999.0
    total_cost_3y = project_cost + 2 * annual_run
    total_gain_3y = 3 * total_annual_gain
    roi_3y_pct = ((total_gain_3y - total_cost_3y) / total_cost_3y * 100.0) if total_cost_3y else 0.0

    with s2:
        r1, r2, r3 = st.columns(3)
        r1.metric("Économies Brutes / An", format_eur(total_annual_gain))
        r2.metric("ROI sur 3 ans", f"{roi_3y_pct:.0f} %", format_eur(total_gain_3y - total_cost_3y) + " net")
        r3.metric("Payback (Rentabilité)", f"{payback_months:.1f} mois" if payback_months < 120 else "> 10 ans")

        months_axis = np.arange(0, 37)
        cum_net = -project_cost + (months_axis * (total_annual_gain - annual_run) / 12.0)
        cum_net[0] = -project_cost

        fig_roi = go.Figure()
        fig_roi.add_trace(go.Scatter(
            x=months_axis, y=cum_net, mode="lines", fill="tozeroy",
            name="Cash-Flow Cumulé Net (€)", line=dict(color="#0f766e", width=3),
        ))
        fig_roi.add_hline(y=0, line_dash="dash", line_color="#dc2626", annotation_text="Seuil de rentabilité")
        fig_roi.update_layout(
            title="Courbe de Retour sur Investissement (36 mois)",
            xaxis_title="Mois après démarrage",
            yaxis_title="Gain Cumulé Net (€)",
        )
        st.plotly_chart(fig_roi, use_container_width=True)

    st.markdown("#### Matrice d'Architecture Cible (Partenaires KPS Groupe)")
    arch_df = pd.DataFrame([
        {
            "Couche": "Intégration & MDM",
            "Recommandation GCP + Semarchy": "Semarchy xDI + Semarchy xDM",
            "Alternative AWS": "AWS Glue + Semarchy xDM",
            "Alternative IBM": "IBM DataStage + InfoSphere MDM",
        },
        {
            "Couche": "Data Warehouse",
            "Recommandation GCP + Semarchy": "Google BigQuery (Partitionné / Clusterisé)",
            "Alternative AWS": "Amazon Redshift + S3",
            "Alternative IBM": "IBM Db2 Warehouse",
        },
        {
            "Couche": "BI & EPM",
            "Recommandation GCP + Semarchy": "Looker + IBM Planning Analytics (EPM)",
            "Alternative AWS": "Amazon QuickSight + EPM",
            "Alternative IBM": "IBM Cognos Analytics + Planning Analytics",
        },
        {
            "Couche": "IA & Copilot Dirigeant",
            "Recommandation GCP + Semarchy": "Vertex AI / Gemini",
            "Alternative AWS": "Amazon Bedrock",
            "Alternative IBM": "IBM watsonx.ai",
        },
    ])
    st.dataframe(arch_df, use_container_width=True, hide_index=True)

    bq_sql_path = WH_DIR / "bigquery_ddl.sql"
    if bq_sql_path.exists():
        with st.expander("Voir le script DDL Google Cloud BigQuery prêt pour la production"):
            st.code(bq_sql_path.read_text(encoding="utf-8"), language="sql")
