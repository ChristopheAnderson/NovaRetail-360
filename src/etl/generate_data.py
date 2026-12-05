"""Générateur de données synthétiques multi-filiales pour NovaRetail 360.

Crée des jeux de données bruts volontairement imparfaits (doublons clients,
champs manquants, formats hétérogènes) afin de démontrer un pipeline complet
ETL + MDM (esprit Semarchy xDI/xDM) + Data Warehouse + EPM + ML.
"""

from __future__ import annotations

import random
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"


STORES = [
    ("ST_FR_01", "Paris Haussmann", "France", "FR", "Europe"),
    ("ST_FR_02", "Lyon Part-Dieu", "France", "FR", "Europe"),
    ("ST_FR_03", "Marseille Prado", "France", "FR", "Europe"),
    ("ST_MA_01", "Casablanca Anfa", "Maroc", "MA", "Afrique du Nord"),
    ("ST_MA_02", "Rabat Agdal", "Maroc", "MA", "Afrique du Nord"),
    ("ST_MA_03", "Tanger City", "Maroc", "MA", "Afrique du Nord"),
    ("ST_CI_01", "Abidjan Plateau", "Côte d'Ivoire", "CI", "Afrique de l'Ouest"),
    ("ST_CI_02", "Abidjan Marcory", "Côte d'Ivoire", "CI", "Afrique de l'Ouest"),
    ("ST_CI_03", "Yamoussoukro Centre", "Côte d'Ivoire", "CI", "Afrique de l'Ouest"),
    ("ST_BJ_01", "Cotonou Haie Vive", "Bénin", "BJ", "Afrique de l'Ouest"),
    ("ST_BJ_02", "Cotonou Ganhi", "Bénin", "BJ", "Afrique de l'Ouest"),
    ("ST_BJ_03", "Porto-Novo Capitale", "Bénin", "BJ", "Afrique de l'Ouest"),
]

PRODUCTS = [
    ("PRD_01", "Laptop Pro 15\"", "Informatique & IA", 1250.0, 820.0),
    ("PRD_02", "Workstation Data X1", "Informatique & IA", 2100.0, 1400.0),
    ("PRD_03", "Tablette Business 11\"", "Informatique & IA", 620.0, 410.0),
    ("PRD_04", "Écran 4K UltraWide", "Informatique & IA", 540.0, 340.0),
    ("PRD_05", "Serveur Edge Compact", "Informatique & IA", 3200.0, 2150.0),
    ("PRD_06", "Station Accueil USB-C", "Informatique & IA", 180.0, 95.0),
    ("PRD_07", "Smartphone Flagship 5G", "Électronique", 950.0, 640.0),
    ("PRD_08", "Casque ANC Studio", "Électronique", 290.0, 165.0),
    ("PRD_09", "Montre Connectée Pro", "Électronique", 340.0, 200.0),
    ("PRD_10", "Vidéoprojecteur Laser", "Électronique", 1150.0, 760.0),
    ("PRD_11", "Système Visio Conférence", "Électronique", 890.0, 560.0),
    ("PRD_12", "Enceinte Smart Pro", "Électronique", 220.0, 125.0),
    ("PRD_13", "Climatiseur Inverter Eco", "Électroménager", 780.0, 510.0),
    ("PRD_14", "Réfrigérateur Smart Twin", "Électroménager", 1120.0, 740.0),
    ("PRD_15", "Machine Expresso Pro", "Électroménager", 690.0, 420.0),
    ("PRD_16", "Purificateur d'Air HEPA", "Électroménager", 310.0, 185.0),
    ("PRD_17", "Onduleur Solaire 3kVA", "Électroménager", 960.0, 650.0),
    ("PRD_18", "Lave-Linge Eco 9kg", "Électroménager", 590.0, 390.0),
    ("PRD_19", "Pack Sécurité Réseau", "Accessoires Pro", 450.0, 210.0),
    ("PRD_20", "Clavier Mécanique Sans Fil", "Accessoires Pro", 130.0, 68.0),
    ("PRD_21", "Souris Ergonomique Pro", "Accessoires Pro", 95.0, 45.0),
    ("PRD_22", "SSD Externe NVMe 2To", "Accessoires Pro", 210.0, 125.0),
    ("PRD_23", "Webcam 4K IA Auto-Frame", "Accessoires Pro", 175.0, 92.0),
    ("PRD_24", "Routeur Wi-Fi 6E Mesh", "Accessoires Pro", 320.0, 190.0),
]

FIRST_NAMES = [
    "Jean", "Sophie", "Marc", "Claire", "Youssef", "Fatima", "Amine", "Salma",
    "Kouadio", "Awa", "Mamadou", "Aminata", "Christophe", "Nadège", "Romaric",
    "Sènan", "Hervé", "Prisca", "Olivier", "Inès", "Karim", "Nadia", "Tanguy", "Mireille",
]

LAST_NAMES = [
    "Martin", "Bernard", "Dubois", "Moreau", "Benali", "El Amrani", "Bennani", "Tazi",
    "Koné", "Diallo", "Traoré", "Ouattara", "Dossou", "Houngbédji", "Agossou", "Soglo",
    "Mensah", "Kouassi", "Ndiaye", "Zinsou", "Laurent", "Chakir", "Koffi", "Gbaguidi",
]

DOMAINS = ["gmail.com", "outlook.com", "entreprise.com", "novacorp.fr", "afrikmail.com", "group-pro.org"]

COUNTRY_VARIANTS = {
    "France": ["France", "FRANCE", "FR", "france "],
    "Maroc": ["Maroc", "MAROC", "MA", "Morocco"],
    "Côte d'Ivoire": ["Côte d'Ivoire", "Cote d'Ivoire", "CI", "COTE D'IVOIRE"],
    "Bénin": ["Bénin", "Benin", "BJ", "BENIN"],
}

PHONE_PREFIX = {
    "France": "+33",
    "Maroc": "+212",
    "Côte d'Ivoire": "+225",
    "Bénin": "+229",
}


def _introduce_typo(text: str, rng: random.Random) -> str:
    if len(text) < 4:
        return text
    idx = rng.randint(1, len(text) - 2)
    op = rng.choice(["drop", "swap", "double"])
    if op == "drop":
        return text[:idx] + text[idx + 1:]
    if op == "swap":
        return text[:idx] + text[idx + 1] + text[idx] + text[idx + 2:]
    return text[:idx] + text[idx] + text[idx:]


def generate_customers(n_unique: int = 1600, dup_ratio: float = 0.22) -> pd.DataFrame:
    rng = random.Random(SEED)
    countries = ["France", "Maroc", "Côte d'Ivoire", "Bénin"]
    country_weights = [0.34, 0.24, 0.22, 0.20]
    segments = ["B2B Enterprise", "B2B PME", "B2C Premium", "B2C Standard"]
    seg_weights = [0.15, 0.30, 0.20, 0.35]
    sources = ["CRM_Salesforce", "ERP_SAP", "ECOM_Web"]

    records = []
    base_customers = []

    for i in range(1, n_unique + 1):
        fname = rng.choice(FIRST_NAMES)
        lname = rng.choice(LAST_NAMES)
        country = rng.choices(countries, weights=country_weights, k=1)[0]
        segment = rng.choices(segments, weights=seg_weights, k=1)[0]
        clean_email = f"{fname.lower()}.{lname.lower()}{i}@{rng.choice(DOMAINS)}".replace(" ", "").replace("é", "e").replace("è", "e").replace("'", "")
        phone_digits = "".join(str(rng.randint(0, 9)) for _ in range(8))
        clean_phone = f"{PHONE_PREFIX[country]} {phone_digits[:2]} {phone_digits[2:4]} {phone_digits[4:6]} {phone_digits[6:]}"
        src = rng.choices(sources, weights=[0.45, 0.30, 0.25], k=1)[0]
        updated = pd.Timestamp("2025-01-01") + pd.Timedelta(days=rng.randint(0, 680))

        # Inject controlled data quality defects
        email = clean_email
        r_email = rng.random()
        if r_email < 0.11:
            email = ""
        elif r_email < 0.15:
            email = clean_email.replace("@", "_at_")  # invalid format

        phone = clean_phone if rng.random() > 0.09 else ""
        dirty_country = rng.choice(COUNTRY_VARIANTS[country]) if rng.random() < 0.35 else country

        rec = {
            "source_customer_id": f"{src[:3]}_{i:05d}",
            "source_system": src,
            "full_name": f"{fname} {lname}",
            "email": email,
            "phone": phone,
            "country_raw": dirty_country,
            "segment": segment,
            "updated_at": updated.strftime("%Y-%m-%d"),
            "_true_entity_id": i,
            "_true_country": country,
        }
        records.append(rec)
        base_customers.append((i, fname, lname, clean_email, clean_phone, country, segment, src, updated))

    # Inject realistic cross-system duplicates
    n_dups = int(n_unique * dup_ratio)
    sampled = rng.sample(base_customers, n_dups)
    dup_counter = n_unique + 1

    for (eid, fname, lname, clean_email, clean_phone, country, segment, orig_src, orig_date) in sampled:
        other_src = rng.choice([s for s in sources if s != orig_src])
        mode = rng.choice(["typo_name", "swap_name", "same_email_diff_phone", "missing_email_same_phone"])

        if mode == "typo_name":
            name = f"{fname} {_introduce_typo(lname, rng)}"
            email = clean_email if rng.random() > 0.2 else ""
            phone = clean_phone.replace(" ", "")
        elif mode == "swap_name":
            name = f"{lname.upper()} {fname}"
            email = clean_email
            phone = clean_phone if rng.random() > 0.3 else ""
        elif mode == "same_email_diff_phone":
            name = f"{fname} {lname}"
            email = clean_email.upper()
            phone = ""
        else:
            name = f"{_introduce_typo(fname, rng)} {lname}"
            email = ""
            phone = clean_phone

        dup_date = orig_date + pd.Timedelta(days=rng.randint(5, 180))
        records.append({
            "source_customer_id": f"{other_src[:3]}_{dup_counter:05d}",
            "source_system": other_src,
            "full_name": name,
            "email": email,
            "phone": phone,
            "country_raw": rng.choice(COUNTRY_VARIANTS[country]),
            "segment": segment,
            "updated_at": min(dup_date, pd.Timestamp("2026-12-01")).strftime("%Y-%m-%d"),
            "_true_entity_id": eid,
            "_true_country": country,
        })
        dup_counter += 1

    df = pd.DataFrame(records).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    return df


def generate_sales_and_budget(customers_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    np_rng = np.random.default_rng(SEED)
    stores_df = pd.DataFrame(STORES, columns=["store_id", "store_name", "country", "country_code", "region"])
    products_df = pd.DataFrame(PRODUCTS, columns=["product_id", "product_name", "category", "unit_price", "unit_cost"])

    # Map country -> customer IDs
    cust_by_country = {
        c: customers_df.loc[customers_df["_true_country"] == c, "source_customer_id"].tolist()
        for c in ["France", "Maroc", "Côte d'Ivoire", "Bénin"]
    }
    stores_by_country = {
        c: stores_df.loc[stores_df["country"] == c, "store_id"].tolist()
        for c in ["France", "Maroc", "Côte d'Ivoire", "Bénin"]
    }

    # Country base volume & monthly growth rates (24 months: Jan 2025 -> Dec 2026)
    country_profile = {
        "France": {"base_tx": 340, "growth": 0.008, "budget_bias": 1.02},
        "Maroc": {"base_tx": 240, "growth": 0.015, "budget_bias": 0.99},
        "Côte d'Ivoire": {"base_tx": 210, "growth": 0.022, "budget_bias": 0.96},
        "Bénin": {"base_tx": 185, "growth": 0.026, "budget_bias": 0.94},
    }

    # Seasonality multiplier by month (1..12)
    seasonality = {
        1: 0.88, 2: 0.85, 3: 0.95, 4: 0.98, 5: 1.02, 6: 1.05,
        7: 0.96, 8: 0.92, 9: 1.08, 10: 1.12, 11: 1.24, 12: 1.35,
    }

    months = pd.date_range("2025-01-01", "2026-12-01", freq="MS")
    sales_rows = []
    budget_rows = []
    tx_id = 1

    for m_idx, month_start in enumerate(months):
        month_end = month_start + pd.offsets.MonthEnd(0)
        n_days = month_end.day
        seas = seasonality[month_start.month]

        for country, prof in country_profile.items():
            # Simulate a realistic Q3 2026 dip in France/Maroc for interesting EPM alerts
            shock = 0.89 if (country == "France" and month_start.year == 2026 and month_start.month in (7, 8, 9)) else 1.0
            n_tx = int(prof["base_tx"] * ((1 + prof["growth"]) ** m_idx) * seas * shock * np_rng.uniform(0.95, 1.05))

            c_ids = np_rng.choice(cust_by_country[country], size=n_tx)
            s_ids = np_rng.choice(stores_by_country[country], size=n_tx)
            p_indices = np_rng.integers(0, len(PRODUCTS), size=n_tx)
            days = np_rng.integers(1, n_days + 1, size=n_tx)
            qtys = np_rng.choice([1, 1, 1, 2, 2, 3, 5], size=n_tx)
            discounts = np_rng.choice([0.0, 0.0, 0.0, 0.05, 0.10, 0.15], size=n_tx)

            month_rev_by_cat = {cat: 0.0 for cat in products_df["category"].unique()}
            month_margin_by_cat = {cat: 0.0 for cat in products_df["category"].unique()}

            for k in range(n_tx):
                pid, _, cat, price, cost = PRODUCTS[p_indices[k]]
                qty = int(qtys[k])
                disc = float(discounts[k])
                net_price = round(price * (1 - disc), 2)
                revenue = round(net_price * qty, 2)
                total_cost = round(cost * qty, 2)

                tx_date = month_start + pd.Timedelta(days=int(days[k]) - 1)
                sales_rows.append({
                    "transaction_id": f"TX_{tx_id:07d}",
                    "transaction_date": tx_date.strftime("%Y-%m-%d"),
                    "source_customer_id": c_ids[k],
                    "store_id": s_ids[k],
                    "product_id": pid,
                    "quantity": qty,
                    "unit_price_net": net_price,
                    "discount_rate": disc,
                    "revenue_eur": revenue,
                    "cost_eur": total_cost,
                })
                month_rev_by_cat[cat] += revenue
                month_margin_by_cat[cat] += (revenue - total_cost)
                tx_id += 1

            # Generate Finance EPM Budget per country & category
            for cat in products_df["category"].unique():
                actual_rev = month_rev_by_cat[cat]
                actual_margin = month_margin_by_cat[cat]
                budget_rev = round(actual_rev * prof["budget_bias"] * np_rng.uniform(0.94, 1.07) / shock, 2)
                budget_margin = round(actual_margin * prof["budget_bias"] * np_rng.uniform(0.95, 1.06) / shock, 2)
                budget_rows.append({
                    "budget_month": month_start.strftime("%Y-%m-01"),
                    "country": country,
                    "category": cat,
                    "budget_revenue_eur": budget_rev,
                    "budget_margin_eur": budget_margin,
                })

    sales_df = pd.DataFrame(sales_rows)
    # Inject a few realistic ERP anomalies (duplicate transactions & negative quantity) for ETL cleansing
    dup_tx = sales_df.sample(n=35, random_state=SEED)
    sales_df = pd.concat([sales_df, dup_tx], ignore_index=True)
    bad_idx = sales_df.sample(n=15, random_state=SEED + 1).index
    sales_df.loc[bad_idx, "quantity"] = -1

    budget_df = pd.DataFrame(budget_rows)
    return sales_df, budget_df


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print("Génération des données brutes NovaRetail 360...")

    customers_raw = generate_customers(n_unique=1600, dup_ratio=0.22)
    sales_raw, budget_raw = generate_sales_and_budget(customers_raw)

    stores_df = pd.DataFrame(STORES, columns=["store_id", "store_name", "country", "country_code", "region"])
    products_df = pd.DataFrame(PRODUCTS, columns=["product_id", "product_name", "category", "unit_price", "unit_cost"])

    # Drop internal helper columns before saving raw CRM file
    customers_export = customers_raw.drop(columns=["_true_entity_id", "_true_country"])
    customers_export.to_csv(RAW_DIR / "crm_customers_raw.csv", index=False)
    sales_raw.to_csv(RAW_DIR / "erp_sales_raw.csv", index=False)
    budget_raw.to_csv(RAW_DIR / "finance_budget_raw.csv", index=False)
    stores_df.to_csv(RAW_DIR / "ref_stores.csv", index=False)
    products_df.to_csv(RAW_DIR / "ref_products.csv", index=False)

    print(f"OK - Clients bruts : {len(customers_export):,}")
    print(f"OK - Ventes brutes : {len(sales_raw):,}")
    print(f"OK - Budgets EPM   : {len(budget_raw):,}")
    print(f"Fichiers enregistrés dans : {RAW_DIR}")


if __name__ == "__main__":
    main()
