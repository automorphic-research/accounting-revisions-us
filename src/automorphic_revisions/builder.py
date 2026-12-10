"""Build the comparative-change ledger from SEC API responses or bulk snapshots."""

from __future__ import annotations

import json
import time
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from automorphic_revisions.manifest import sha256_file, write_manifest
from automorphic_revisions.parser import (
    extract_red_flags_from_submission,
    extract_revisions_from_companyfacts,
)
from automorphic_revisions.scorecard import build_issuer_scorecard

DEFAULT_USER_AGENT = "AutomorphicResearch/0.1 (automorphic.ops@gmail.com)"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik10}.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"

# Benchmark public-company CIKs spanning major US sectors, documented accounting restatements,
# auditor changes, late filings, and mega-cap controls.
BENCHMARK_CIKS: tuple[str, ...] = (
    "0001375365",  # Super Micro Computer, Inc. (SMCI)
    "0000007084",  # Archer-Daniels-Midland Co. (ADM)
    "0000794367",  # Macy's, Inc. (M)
    "0000040545",  # General Electric Co. (GE)
    "0000320193",  # Apple Inc. (AAPL)
    "0000789019",  # Microsoft Corp. (MSFT)
    "0000104169",  # Walmart Inc. (WMT)
    "0001318605",  # Tesla, Inc. (TSLA)
    "0001045810",  # NVIDIA Corp. (NVDA)
    "0001652044",  # Alphabet Inc. (GOOGL)
)

REVISION_COLUMNS: list[str] = [
    "cik",
    "ticker",
    "entity_name",
    "taxonomy",
    "canonical_metric",
    "raw_xbrl_tag",
    "unit",
    "statement_kind",
    "period_start",
    "period_end",
    "duration_days",
    "first_accession",
    "first_form",
    "first_filed_date",
    "first_available_at_utc",
    "first_value",
    "revised_accession",
    "revised_form",
    "revised_filed_date",
    "revised_available_at_utc",
    "available_at_precision",
    "revised_us_market_session",
    "revised_value",
    "delta_abs",
    "delta_pct",
    "is_downward_revision",
    "is_material_revision",
    "split_adjusted_flag",
    "revision_type",
    "lag_days",
    "first_sec_url",
    "revised_sec_url",
    "prev_value",
    "delta_vs_prev_abs",
    "delta_vs_prev_pct",
    "direction",
    "direction_vs_prev",
    "revision_class",
    "heuristic_rule_basis",
    "label_known_at_date",
    "retrospective_future_402_days",
]

RED_FLAG_COLUMNS: list[str] = [
    "cik",
    "ticker",
    "entity_name",
    "event_type",
    "form",
    "item_code",
    "accession_number",
    "filing_date",
    "acceptance_datetime_utc",
    "us_market_session",
    "sec_filing_url",
]


def _fetch_sec_json(url: str, user_agent: str, delay_seconds: float = 0.2) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept-Encoding": "identity",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = resp.read().decode("utf-8")
    if delay_seconds > 0:
        time.sleep(delay_seconds)
    return json.loads(raw)


def _write_outputs(
    out_dir: Path,
    revisions: list[dict[str, Any]],
    red_flags: list[dict[str, Any]],
    *,
    scope: str,
    write_csv: bool = True,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rev_df = (
        pd.DataFrame(revisions, columns=REVISION_COLUMNS)
        if revisions
        else pd.DataFrame(columns=REVISION_COLUMNS)
    )
    # Keep audit distances integral in both formats, including all-missing batches.
    rev_df = rev_df.astype(
        {"retrospective_future_402_days": "Int64", "delta_pct": "float64", "delta_vs_prev_pct": "float64"}
    )
    rf_df = (
        pd.DataFrame(red_flags, columns=RED_FLAG_COLUMNS)
        if red_flags
        else pd.DataFrame(columns=RED_FLAG_COLUMNS)
    )
    sc_df = build_issuer_scorecard(rev_df, rf_df)

    artifacts: dict[str, dict[str, Any]] = {}
    tables = [
        ("xbrl_silent_revisions", rev_df),
        ("accounting_red_flags", rf_df),
        ("issuer_revision_scorecard", sc_df),
    ]
    for stem, df in tables:
        pq = out_dir / f"{stem}.parquet"
        df.to_parquet(pq, index=False, compression="zstd")
        artifacts[pq.name] = {
            "bytes": pq.stat().st_size,
            "sha256": sha256_file(pq),
            "rows": int(len(df)),
        }
        if write_csv:
            csv_p = out_dir / f"{stem}.csv"
            df.to_csv(csv_p, index=False, lineterminator="\n")
            artifacts[csv_p.name] = {
                "bytes": csv_p.stat().st_size,
                "sha256": sha256_file(csv_p),
                "rows": int(len(df)),
            }

    mp = write_manifest(out_dir / "manifest.json", artifacts, scope=scope)
    return {
        "manifest": str(mp),
        "revisions_rows": len(rev_df),
        "red_flags_rows": len(rf_df),
        "scorecard_rows": len(sc_df),
        "artifacts": artifacts,
    }


def build_from_ciks(
    ciks: list[str] | tuple[str, ...],
    out_dir: str | Path,
    *,
    user_agent: str = DEFAULT_USER_AGENT,
    delay_seconds: float = 0.2,
    write_csv: bool = True,
) -> dict[str, Any]:
    """Live clean-room build from official data.sec.gov JSON endpoints for given CIKs."""
    all_revs: list[dict[str, Any]] = []
    all_flags: list[dict[str, Any]] = []

    for raw_cik in ciks:
        cik10 = str(raw_cik).strip().zfill(10)
        sub = _fetch_sec_json(SEC_SUBMISSIONS_URL.format(cik10=cik10), user_agent, delay_seconds)
        cf = _fetch_sec_json(SEC_COMPANYFACTS_URL.format(cik10=cik10), user_agent, delay_seconds)
        all_flags.extend(extract_red_flags_from_submission(sub))
        all_revs.extend(extract_revisions_from_companyfacts(cf, submission=sub))

    return _write_outputs(
        Path(out_dir).resolve(),
        all_revs,
        all_flags,
        scope=f"live_benchmark_{len(ciks)}_ciks",
        write_csv=write_csv,
    )


def build_from_bulk_zips(
    companyfacts_zip: str | Path,
    submissions_zip: str | Path,
    out_dir: str | Path,
    *,
    max_ciks: int | None = None,
    write_csv: bool = False,
) -> dict[str, Any]:
    """Read company facts and recent and historical filing blocks one CIK at a time."""
    all_revs: list[dict[str, Any]] = []
    all_flags: list[dict[str, Any]] = []

    with zipfile.ZipFile(companyfacts_zip, "r") as zf_cf, zipfile.ZipFile(submissions_zip, "r") as zf_sub:
        sub_names = set(zf_sub.namelist())
        shards: dict[str, list[str]] = defaultdict(list)
        for member in sub_names:
            prefix, separator, suffix = member.partition("-submissions-")
            if separator and prefix.startswith("CIK") and suffix.endswith(".json"):
                shards[f"{prefix}.json"].append(member)
        cf_names = sorted(n for n in zf_cf.namelist() if n.startswith("CIK") and n.endswith(".json"))
        if max_ciks is not None:
            cf_names = cf_names[:max_ciks]

        for name in cf_names:
            try:
                cf = json.loads(zf_cf.read(name).decode("utf-8"))
            except Exception:
                continue
            sub: dict[str, Any] | None = None
            if name in sub_names:
                try:
                    sub = json.loads(zf_sub.read(name).decode("utf-8"))
                except Exception:
                    sub = None
            if sub is not None:
                for member in sorted(shards.get(name, [])):
                    shard = json.loads(zf_sub.read(member))
                    # EDGAR shards use column arrays at the root. Also accept wrapped filing blocks.
                    filings = shard.get("filings", shard)
                    sub.setdefault("_extra_filings", []).append(filings.get("recent", filings))
                all_flags.extend(extract_red_flags_from_submission(sub))
            all_revs.extend(extract_revisions_from_companyfacts(cf, submission=sub))

    return _write_outputs(
        Path(out_dir).resolve(),
        all_revs,
        all_flags,
        scope="full_us_sec_bulk_universe",
        write_csv=write_csv,
    )
