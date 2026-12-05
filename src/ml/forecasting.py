"""Module Machine Learning — Prévision des ventes mensuelles (3 mois).

Utilise une régression Ridge (L2) avec variables temporelles (tendance + harmoniques
saisonnières de Fourier) entraînée sur l'historique DuckDB par filiale, avec
validation temporelle (backtest sur les 3 derniers mois) et simulation de scénarios.
"""

from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd


def _make_features(dates: pd.Series, start_date: pd.Timestamp) -> np.ndarray:
    t = ((dates.dt.year - start_date.year) * 12 + (dates.dt.month - start_date.month)).to_numpy(dtype=float)
    m = dates.dt.month.to_numpy(dtype=float)
    return np.column_stack([
        np.ones_like(t),
        t,
        np.sin(2 * np.pi * m / 12.0),
        np.cos(2 * np.pi * m / 12.0),
        np.sin(4 * np.pi * m / 12.0),
        np.cos(4 * np.pi * m / 12.0),
    ])


def _fit_ridge(X: np.ndarray, y: np.ndarray, alpha: float = 1.0) -> np.ndarray:
    """Régression Ridge analytique (pénalité L2 hors constante)."""
    reg = alpha * np.eye(X.shape[1])
    reg[0, 0] = 0.0
    return np.linalg.solve(X.T @ X + reg, X.T @ y)


def run_sales_forecast(
    db_path: str,
    country: str = "Tous les pays",
    horizon_months: int = 3,
    growth_shock_pct: float = 0.0,
) -> dict:
    """Entraîne le modèle sur l'historique et retourne les prévisions + métriques backtest."""
    con = duckdb.connect(db_path, read_only=True)
    if country == "Tous les pays":
        df = con.execute("""
            SELECT
                DATE_TRUNC('month', s.transaction_date) AS month_start,
                ROUND(SUM(s.revenue_eur), 2) AS revenue_eur,
                ROUND(SUM(s.margin_eur), 2) AS margin_eur
            FROM fact_sales s
            GROUP BY 1
            ORDER BY 1
        """).df()
    else:
        df = con.execute("""
            SELECT
                DATE_TRUNC('month', s.transaction_date) AS month_start,
                ROUND(SUM(s.revenue_eur), 2) AS revenue_eur,
                ROUND(SUM(s.margin_eur), 2) AS margin_eur
            FROM fact_sales s
            JOIN dim_store st ON s.store_id = st.store_id
            WHERE st.country = ?
            GROUP BY 1
            ORDER BY 1
        """, [country]).df()
    con.close()

    df["month_start"] = pd.to_datetime(df["month_start"])
    start_date = df["month_start"].min()
    X_all = _make_features(df["month_start"], start_date)
    y_all = df["revenue_eur"].to_numpy(dtype=float)

    # Backtest sur les 3 derniers mois
    split = max(6, len(df) - 3)
    w_bt = _fit_ridge(X_all[:split], y_all[:split], alpha=1.0)
    bt_pred = X_all[split:] @ w_bt
    y_true = y_all[split:]
    mae = float(np.mean(np.abs(y_true - bt_pred)))
    mape = float(np.mean(np.abs((y_true - bt_pred) / np.maximum(y_true, 1.0))) * 100.0)

    # Modèle final sur tout l'historique
    w_final = _fit_ridge(X_all, y_all, alpha=1.0)
    fitted = X_all @ w_final
    resid_std = float(np.std(y_all - fitted))

    # Horizon futur (3 mois)
    last_month = df["month_start"].max()
    future_dates = pd.Series(pd.date_range(last_month + pd.offsets.MonthBegin(1), periods=horizon_months, freq="MS"))
    X_fut = _make_features(future_dates, start_date)
    base_pred = X_fut @ w_final

    # Simulation de scénario commercial
    shock_factor = 1.0 + (growth_shock_pct / 100.0)
    adj_pred = base_pred * shock_factor

    forecast_df = pd.DataFrame({
        "month_start": future_dates,
        "forecast_eur": np.round(adj_pred, 2),
        "lower_ci_eur": np.round(np.maximum(0, adj_pred - 1.64 * resid_std), 2),
        "upper_ci_eur": np.round(adj_pred + 1.64 * resid_std, 2),
    })

    df["fitted_eur"] = np.round(fitted, 2)

    return {
        "history": df,
        "forecast": forecast_df,
        "mae_eur": round(mae, 2),
        "mape_pct": round(mape, 2),
        "total_forecast_eur": round(float(forecast_df["forecast_eur"].sum()), 2),
    }
