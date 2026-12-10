"""Issuer-level summaries of comparative changes and filing flags across a build window."""

from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Any

import pandas as pd

SCORECARD_COLUMNS: list[str] = [
    "cik",
    "ticker",
    "entity_name",
    "total_material_revisions",
    "little_r_silent_count",
    "big_r_amended_count",
    "split_adjusted_count",
    "downward_non_split_count",
    "downward_ratio",
    "max_abs_delta_pct_non_split",
    "worst_downward_net_income_pct",
    "median_lag_days",
    "item_402_count",
    "auditor_change_401_count",
    "late_filing_nt_count",
    "delisting_flag_count",
]


def build_issuer_scorecard(
    revisions: list[dict[str, Any]] | pd.DataFrame,
    red_flags: list[dict[str, Any]] | pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate each issuer's full snapshot across the supplied build window.

    Joining this scorecard to historical dates leaks later observations. An as-of
    feature table requires aggregating only records known at each historical cutoff.
    """
    rev_df = pd.DataFrame(revisions) if not isinstance(revisions, pd.DataFrame) else revisions.copy()
    rf_df = pd.DataFrame(red_flags) if not isinstance(red_flags, pd.DataFrame) else red_flags.copy()

    issuers: dict[str, dict[str, str]] = {}
    for df in (rev_df, rf_df):
        if not df.empty and "cik" in df.columns:
            for row in df[["cik", "ticker", "entity_name"]].drop_duplicates("cik").to_dict("records"):
                cik = str(row["cik"]).zfill(10)
                cur = issuers.setdefault(cik, {"ticker": "", "entity_name": ""})
                if row.get("ticker") and not cur["ticker"]:
                    cur["ticker"] = str(row["ticker"])
                if row.get("entity_name") and not cur["entity_name"]:
                    cur["entity_name"] = str(row["entity_name"])

    if not issuers:
        return pd.DataFrame(columns=SCORECARD_COLUMNS)

    rev_by_cik: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not rev_df.empty:
        for row in rev_df.to_dict("records"):
            rev_by_cik[str(row["cik"]).zfill(10)].append(row)

    rf_by_cik: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not rf_df.empty:
        for row in rf_df.to_dict("records"):
            rf_by_cik[str(row["cik"]).zfill(10)].append(row)

    out_rows: list[dict[str, Any]] = []
    for cik in sorted(issuers):
        revs = rev_by_cik.get(cik, [])
        rfs = rf_by_cik.get(cik, [])
        non_split = [r for r in revs if not r.get("split_adjusted_flag")]
        little_r = [r for r in revs if r.get("revision_type") == "little_r_silent"]
        big_r = [r for r in revs if r.get("revision_type") == "big_r_amended"]
        splits = [r for r in revs if r.get("split_adjusted_flag")]
        downward = [r for r in non_split if r.get("is_downward_revision")]

        ni_down = [
            float(r["delta_pct"])
            for r in downward
            if r.get("canonical_metric") == "net_income" and pd.notna(r["delta_pct"])
        ]
        lags = [int(r["lag_days"]) for r in non_split if r.get("lag_days", -1) >= 0]
        med_lag = float(median(lags)) if lags else 0.0
        max_abs_pct = max((abs(float(r["delta_pct"])) for r in non_split if pd.notna(r["delta_pct"])), default=0.0)

        out_rows.append(
            {
                "cik": cik,
                "ticker": issuers[cik]["ticker"],
                "entity_name": issuers[cik]["entity_name"],
                "total_material_revisions": len(revs),
                "little_r_silent_count": len(little_r),
                "big_r_amended_count": len(big_r),
                "split_adjusted_count": len(splits),
                "downward_non_split_count": len(downward),
                "downward_ratio": round(len(downward) / len(non_split), 4) if non_split else 0.0,
                "max_abs_delta_pct_non_split": round(max_abs_pct, 6),
                "worst_downward_net_income_pct": round(min(ni_down), 6) if ni_down else 0.0,
                "median_lag_days": med_lag,
                "item_402_count": sum(1 for f in rfs if f["event_type"] == "non_reliance_restatement_8k_402"),
                "auditor_change_401_count": sum(1 for f in rfs if f["event_type"] == "auditor_change_8k_401"),
                "late_filing_nt_count": sum(1 for f in rfs if f["event_type"].startswith("late_filing_nt_")),
                "delisting_flag_count": sum(
                    1
                    for f in rfs
                    if f["event_type"]
                    in {"delisting_notice_8k_301", "exchange_delisting_25nse", "issuer_delisting_25"}
                ),
            }
        )

    return pd.DataFrame(out_rows, columns=SCORECARD_COLUMNS)
