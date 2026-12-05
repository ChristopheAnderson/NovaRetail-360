"""Moteur MDM & Qualité de Données (esprit Semarchy xDM).

Fonctions clés :
1. Standardisation (pays, emails, téléphones, noms).
2. Évaluation de la Data Quality AVANT et APRÈS MDM (Complétude, Unicité, Validité).
3. Matching & Déduplication (clé exacte email/téléphone + fuzzy matching RapidFuzz sur nom/pays).
4. Consolidation en Golden Record selon des règles de survivance (source prioritaire + fraîcheur).
5. Journal d'audit complet des fusions (traçabilité gouvernance).
"""

from __future__ import annotations

import re
from collections import defaultdict
import pandas as pd
from rapidfuzz import fuzz

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

COUNTRY_MAP = {
    "france": "France",
    "fr": "France",
    "maroc": "Maroc",
    "ma": "Maroc",
    "morocco": "Maroc",
    "cote d'ivoire": "Côte d'Ivoire",
    "côte d'ivoire": "Côte d'Ivoire",
    "ci": "Côte d'Ivoire",
    "benin": "Bénin",
    "bénin": "Bénin",
    "bj": "Bénin",
}

SOURCE_PRIORITY = {
    "ERP_SAP": 1,
    "CRM_Salesforce": 2,
    "ECOM_Web": 3,
}


def normalize_country(val: str) -> str:
    if not isinstance(val, str) or not val.strip():
        return "Inconnu"
    key = val.strip().lower()
    return COUNTRY_MAP.get(key, val.strip().title())


def normalize_phone(val: str) -> str:
    if not isinstance(val, str) or not val.strip():
        return ""
    digits = re.sub(r"[^\d+]", "", val)
    return digits


def normalize_email(val: str) -> str:
    if not isinstance(val, str) or not val.strip():
        return ""
    return val.strip().lower()


def is_valid_email(val: str) -> bool:
    if not isinstance(val, str) or not val.strip():
        return False
    return bool(EMAIL_REGEX.match(val.strip()))


def compute_quality_metrics(df: pd.DataFrame, is_golden: bool = False) -> dict:
    """Calcule les KPIs de qualité de données (Complétude, Validité, Unicité, Score global)."""
    n = len(df)
    if n == 0:
        return {"records": 0, "completeness": 0.0, "validity": 0.0, "uniqueness": 0.0, "overall_score": 0.0}

    email_col = "email"
    phone_col = "phone"
    country_col = "country" if is_golden else "country_raw"

    has_name = df["full_name"].fillna("").astype(str).str.strip().ne("")
    has_email = df[email_col].fillna("").astype(str).str.strip().ne("")
    has_phone = df[phone_col].fillna("").astype(str).str.strip().ne("")
    has_country = df[country_col].fillna("").astype(str).str.strip().ne("")

    completeness = float((has_name.mean() + has_email.mean() + has_phone.mean() + has_country.mean()) / 4.0 * 100.0)

    valid_email = df[email_col].fillna("").astype(str).apply(lambda x: True if x.strip() == "" else is_valid_email(x))
    valid_country = df[country_col].fillna("").astype(str).isin(["France", "Maroc", "Côte d'Ivoire", "Bénin"])
    validity = float((valid_email.mean() * 0.5 + valid_country.mean() * 0.5) * 100.0)

    if is_golden:
        uniqueness = 100.0
    else:
        norm_emails = df[email_col].fillna("").astype(str).str.strip().str.lower()
        non_empty = norm_emails[norm_emails != ""]
        dup_emails = non_empty.duplicated().sum()
        norm_phones = df[phone_col].fillna("").astype(str).apply(normalize_phone)
        non_empty_p = norm_phones[norm_phones != ""]
        dup_phones = non_empty_p.duplicated().sum()
        est_dups = max(dup_emails, dup_phones)
        uniqueness = float(max(0.0, (1.0 - est_dups / n) * 100.0))

    overall = round(completeness * 0.35 + validity * 0.30 + uniqueness * 0.35, 1)
    return {
        "records": int(n),
        "completeness": round(completeness, 1),
        "validity": round(validity, 1),
        "uniqueness": round(uniqueness, 1),
        "overall_score": overall,
    }


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def run_mdm_pipeline(raw_customers: pd.DataFrame, fuzzy_threshold: int = 86) -> dict:
    """Exécute la standardisation, le rapprochement (matching) et la consolidation Golden Record."""
    df = raw_customers.copy().reset_index(drop=True)
    metrics_before = compute_quality_metrics(df, is_golden=False)

    # 1. Standardisation
    df["country_std"] = df["country_raw"].apply(normalize_country)
    df["email_std"] = df["email"].apply(normalize_email)
    df["email_valid"] = df["email_std"].apply(is_valid_email)
    df["phone_std"] = df["phone"].apply(normalize_phone)
    df["name_norm"] = (
        df["full_name"].fillna("").astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    )
    df["source_rank"] = df["source_system"].map(SOURCE_PRIORITY).fillna(99)

    n = len(df)
    uf = _UnionFind(n)
    match_reasons: dict[tuple[int, int], tuple[str, float]] = {}

    # 2a. Exact match on valid email
    email_groups = defaultdict(list)
    for idx, row in df.iterrows():
        if row["email_valid"]:
            email_groups[row["email_std"]].append(idx)
    for idxs in email_groups.values():
        if len(idxs) > 1:
            base = idxs[0]
            for other in idxs[1:]:
                uf.union(base, other)
                match_reasons[(min(base, other), max(base, other))] = ("Email exact", 100.0)

    # 2b. Exact match on normalized phone
    phone_groups = defaultdict(list)
    for idx, row in df.iterrows():
        if len(row["phone_std"]) >= 8:
            phone_groups[row["phone_std"]].append(idx)
    for idxs in phone_groups.values():
        if len(idxs) > 1:
            base = idxs[0]
            for other in idxs[1:]:
                if uf.find(base) != uf.find(other):
                    uf.union(base, other)
                    match_reasons[(min(base, other), max(base, other))] = ("Téléphone exact", 98.0)

    # 2c. Fuzzy match blocked by (country_std, segment, first_char_of_sorted_tokens) for speed
    blocks = defaultdict(list)
    for idx, row in df.iterrows():
        tokens = sorted(row["name_norm"].split())
        key = (row["country_std"], row["segment"], tokens[0][:2] if tokens else "")
        blocks[key].append(idx)

    for idxs in blocks.values():
        if len(idxs) < 2 or len(idxs) > 120:
            continue
        for i in range(len(idxs)):
            a = idxs[i]
            name_a = df.at[a, "name_norm"]
            for j in range(i + 1, len(idxs)):
                b = idxs[j]
                if uf.find(a) == uf.find(b):
                    continue
                name_b = df.at[b, "name_norm"]
                score = fuzz.token_sort_ratio(name_a, name_b)
                if score >= fuzzy_threshold:
                    # Avoid merging two clearly different valid emails
                    ea, eb = df.at[a, "email_std"], df.at[b, "email_std"]
                    if df.at[a, "email_valid"] and df.at[b, "email_valid"] and ea != eb:
                        continue
                    uf.union(a, b)
                    match_reasons[(min(a, b), max(a, b))] = ("Fuzzy Nom + Pays", round(float(score), 1))

    # 3. Build clusters & Golden Records (Survivorship rules)
    clusters = defaultdict(list)
    for idx in range(n):
        clusters[uf.find(idx)].append(idx)

    golden_rows = []
    crosswalk_rows = []
    audit_rows = []

    for g_num, (_, member_idxs) in enumerate(sorted(clusters.items()), start=1):
        golden_id = f"GLD_{g_num:05d}"
        sub = df.loc[member_idxs].sort_values(by=["source_rank", "updated_at"], ascending=[True, False])

        # Survivorship: best full_name (Title case from highest-priority source)
        best_name = sub["full_name"].iloc[0].strip().title()
        valid_emails = sub.loc[sub["email_valid"], "email_std"].tolist()
        best_email = valid_emails[0] if valid_emails else ""
        valid_phones = [p for p in sub["phone_std"].tolist() if len(p) >= 8]
        best_phone = valid_phones[0] if valid_phones else ""
        best_country = sub["country_std"].iloc[0]
        best_segment = sub["segment"].iloc[0]
        sources_merged = ", ".join(sorted(sub["source_system"].unique()))
        last_update = sub["updated_at"].max()

        golden_rows.append({
            "golden_customer_id": golden_id,
            "full_name": best_name,
            "email": best_email,
            "phone": best_phone,
            "country": best_country,
            "segment": best_segment,
            "sources_count": len(member_idxs),
            "sources_merged": sources_merged,
            "last_updated_at": last_update,
        })

        for m_idx in member_idxs:
            crosswalk_rows.append({
                "source_customer_id": df.at[m_idx, "source_customer_id"],
                "source_system": df.at[m_idx, "source_system"],
                "golden_customer_id": golden_id,
            })

        if len(member_idxs) > 1:
            # Log merge audit
            reason_label = "Règle MDM combinée"
            best_score = 95.0
            for i in range(len(member_idxs)):
                for j in range(i + 1, len(member_idxs)):
                    pair = (min(member_idxs[i], member_idxs[j]), max(member_idxs[i], member_idxs[j]))
                    if pair in match_reasons:
                        reason_label, best_score = match_reasons[pair]
                        break
            audit_rows.append({
                "golden_customer_id": golden_id,
                "golden_name": best_name,
                "country": best_country,
                "merged_records": len(member_idxs),
                "source_ids": " + ".join(sub["source_customer_id"].tolist()),
                "raw_names": " | ".join(sub["full_name"].tolist()),
                "match_rule": reason_label,
                "confidence_score": best_score,
            })

    golden_df = pd.DataFrame(golden_rows)
    crosswalk_df = pd.DataFrame(crosswalk_rows)
    audit_df = pd.DataFrame(audit_rows)

    metrics_after = compute_quality_metrics(golden_df, is_golden=True)

    return {
        "golden_customers": golden_df,
        "crosswalk": crosswalk_df,
        "merge_audit": audit_df,
        "metrics_before": metrics_before,
        "metrics_after": metrics_after,
        "duplicates_resolved": int(len(df) - len(golden_df)),
    }
