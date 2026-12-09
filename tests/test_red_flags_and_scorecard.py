"""Tests for accounting red-flag extraction, issuer scorecard, and manifest checks."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from automorphic_revisions.builder import build_from_bulk_zips
from automorphic_revisions.manifest import verify_manifest
from automorphic_revisions.parser import extract_red_flags_from_submission
from automorphic_revisions.scorecard import build_issuer_scorecard


def test_red_flag_extraction_and_scorecard_aggregation(tmp_path: Path) -> None:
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
    with zipfile.ZipFile(sub_zip, "w") as zf:
        zf.writestr("CIK0009999999.json", json.dumps(sub))

    out_dir = tmp_path / "out"
    res = build_from_bulk_zips(cf_zip, sub_zip, out_dir, write_csv=True)
    assert res["revisions_rows"] == 1
    assert res["red_flags_rows"] == 3
    assert res["scorecard_rows"] == 1
    assert verify_manifest(out_dir / "manifest.json") is True

    # Ensure LF line endings on generated CSVs
    csv_bytes = (out_dir / "xbrl_silent_revisions.csv").read_bytes()
    assert b"\r\n" not in csv_bytes

    sc = build_issuer_scorecard([], flags)
    assert int(sc.iloc[0]["auditor_change_401_count"]) == 1
    assert int(sc.iloc[0]["late_filing_nt_count"]) == 1
    assert int(sc.iloc[0]["delisting_flag_count"]) == 1
