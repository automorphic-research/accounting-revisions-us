"""Tests for accounting red-flag extraction, issuer scorecard, and manifest checks."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from automorphic_revisions.builder import build_from_bulk_zips
from automorphic_revisions.manifest import verify_manifest
from automorphic_revisions.parser import extract_red_flags_from_submission
from automorphic_revisions.scorecard import build_issuer_scorecard


@pytest.mark.parametrize("wrap_filings", [False, True], ids=["edgar-shard", "wrapped-shard"])
def test_bulk_build_includes_historical_filings(tmp_path: Path, wrap_filings: bool) -> None:
    sub = {
        "cik": "0009999999",
        "name": "RED FLAG INC",
        "tickers": ["RFLG"],
        "filings": {
            "recent": {
                "accessionNumber": [
                    "0009999999-23-000001",
                    "0009999999-24-000002",
                    "0009999999-24-000003",
                    "0009999999-24-000004",
                ],
                "form": ["10-K", "NT 10-K", "8-K", "10-K"],
                "filingDate": ["2023-03-01", "2024-03-02", "2024-04-10", "2024-05-01"],
                "acceptanceDateTime": [
                    "2023-03-01T21:10:00.000Z",
                    "2024-03-02T22:00:00.000Z",
                    "2024-04-10T12:00:00.000Z",
                    "2024-05-01T21:05:00.000Z",
                ],
                "items": [[], [], ["4.01", "3.01"], []],
                "primaryDocument": ["a.htm", "nt.htm", "k8.htm", "b.htm"],
            }
        },
    }
    cf = {
        "cik": 9999999,
        "entityName": "RED FLAG INC",
        "facts": {
            "us-gaap": {
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 50_000_000,
                                "accn": "0009999999-23-000001",
                                "form": "10-K",
                                "filed": "2023-03-01",
                            },
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 40_000_000,
                                "accn": "0009999999-24-000004",
                                "form": "10-K",
                                "filed": "2024-05-01",
                            },
                        ]
                    }
                }
            }
        },
    }

    flags = extract_red_flags_from_submission(sub)
    types = {f["event_type"] for f in flags}
    assert types == {"late_filing_nt_10k", "auditor_change_8k_401", "delisting_notice_8k_301"}

    # Test end-to-end bulk ZIP streaming build + manifest SHA-256 verification
    cf_zip = tmp_path / "companyfacts.zip"
    sub_zip = tmp_path / "submissions.zip"
    with zipfile.ZipFile(cf_zip, "w") as zf:
        zf.writestr("CIK0009999999.json", json.dumps(cf))
    block = sub["filings"]["recent"]
    # Only the revised 10-K is in the recent block. Its first filing and all flags are archived.
    sub["filings"]["recent"] = {key: values[-1:] for key, values in block.items()}
    archive = {key: values[:-1] for key, values in block.items()}
    archive["items"][2].append("4.02")
    foreign = {"accessionNumber": ["other"], "form": ["8-K"], "items": ["4.02"], "filingDate": ["2024-05-31"]}
    with zipfile.ZipFile(sub_zip, "w") as zf:
        zf.writestr("CIK0009999999.json", json.dumps(sub))
        shard = {"filings": archive} if wrap_filings else archive
        zf.writestr("CIK0009999999-submissions-001.json", json.dumps(shard))
        zf.writestr("CIK0000000001-submissions-001.json", json.dumps(foreign))

    out_dir = tmp_path / "out"
    res = build_from_bulk_zips(cf_zip, sub_zip, out_dir, write_csv=True)
    assert res["revisions_rows"] == 1
    assert res["red_flags_rows"] == 4
    assert res["scorecard_rows"] == 1
    assert verify_manifest(out_dir / "manifest.json") is True

    # Ensure LF line endings on generated CSVs
    csv_bytes = (out_dir / "xbrl_silent_revisions.csv").read_bytes()
    assert b"\r\n" not in csv_bytes
    with (out_dir / "xbrl_silent_revisions.csv").open(encoding="utf-8", newline="") as file:
        row, = csv.DictReader(file)
    assert row["revision_class"] == row["revision_type"] == "big_r_amended"
    assert row["heuristic_rule_basis"] == "prior_or_same_day_item_402"
    assert row["first_available_at_utc"] == "2023-03-01T21:15:00Z"
    assert row["label_known_at_date"] == row["revised_filed_date"] == "2024-05-01"
    assert row["retrospective_future_402_days"] == ""
    assert float(row["prev_value"]) == 50_000_000
    assert float(row["delta_vs_prev_abs"]) == -10_000_000
    assert float(row["delta_vs_prev_pct"]) == -0.2
    assert row["direction"] == row["direction_vs_prev"] == "downward"
    rev_df = pd.read_parquet(out_dir / "xbrl_silent_revisions.parquet")
    assert list(rev_df.columns) == list(row)
    assert rev_df["retrospective_future_402_days"].dtype == "Int64"
    rf_df = pd.read_parquet(out_dir / "accounting_red_flags.parquet")
    assert list(rf_df.loc[rf_df["item_code"] == "4.02", "accession_number"]) == ["0009999999-24-000003"]

    sc = build_issuer_scorecard([], flags)
    assert int(sc.iloc[0]["auditor_change_401_count"]) == 1
    assert int(sc.iloc[0]["late_filing_nt_count"]) == 1
    assert int(sc.iloc[0]["delisting_flag_count"]) == 1


def test_scorecard_uses_standard_median_for_even_number_of_filing_gaps() -> None:
    row = {"cik": "1", "entity_name": "Sample", "ticker": "S", "delta_pct": 0.1}
    revisions = [
        {**row, "lag_days": days, "split_adjusted_flag": split}
        for days, split in [(200, False), (100, False), (800, True)]
    ]
    assert build_issuer_scorecard(revisions, []).iloc[0]["median_lag_days"] == 150.0


def test_scorecard_skips_undefined_percentages_when_aggregating() -> None:
    row = {"cik": "1", "entity_name": "Sample", "ticker": "S", "canonical_metric": "net_income"}
    revisions = [{**row, "is_downward_revision": True, "delta_pct": pct} for pct in (None, -0.2)]
    summary = build_issuer_scorecard(revisions, []).iloc[0]
    assert summary["max_abs_delta_pct_non_split"] == 0.2
    assert summary["worst_downward_net_income_pct"] == -0.2
    assert summary["downward_non_split_count"] == 2
