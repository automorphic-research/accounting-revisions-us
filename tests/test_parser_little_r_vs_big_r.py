"""Synthetic & invariant tests for Little-r vs Big-R revision extraction."""

from __future__ import annotations

from automorphic_revisions.parser import (
    classify_us_market_session,
    detect_split_ratio,
    extract_revisions_from_companyfacts,
)


def _sample_submission(
    extra_items: list[list[str]] | None = None,
    forms: list[str] | None = None,
    accs: list[str] | None = None,
    fdates: list[str] | None = None,
    adts: list[str] | None = None,
) -> dict:
    return {
        "cik": "0001234567",
        "name": "SYNTHETIC TEST CORP",
        "tickers": ["SYNT"],
        "filings": {
            "recent": {
                "accessionNumber": accs
                or [
                    "0001234567-23-000010",
                    "0001234567-24-000010",
                    "0001234567-24-000099",
                ],
                "form": forms or ["10-K", "10-K", "10-K/A"],
                "filingDate": fdates or ["2023-02-20", "2024-02-20", "2024-05-15"],
                "acceptanceDateTime": adts or [
                    "2023-02-20T21:15:00.000Z",  # 16:15 EST -> after_hours
                    "2024-02-20T12:30:00.000Z",  # 07:30 EST -> pre_market
                    "2024-05-15T15:00:00.000Z",  # 11:00 EDT -> intraday
                ],
                "items": extra_items or [[], [], []],
                "primaryDocument": ["f23.htm", "f24.htm", "f24a.htm"],
            }
        },
    }


def test_detects_little_r_silent_revision_and_big_r_amendment() -> None:
    sub = _sample_submission()
    cf = {
        "cik": 1234567,
        "entityName": "SYNTHETIC TEST CORP",
        "facts": {
            "us-gaap": {
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 100_000_000,
                                "accn": "0001234567-23-000010",
                                "form": "10-K",
                                "filed": "2023-02-20",
                            },
                            # Silent comparative revision in next year's routine 10-K (-12%)
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 88_000_000,
                                "accn": "0001234567-24-000010",
                                "form": "10-K",
                                "filed": "2024-02-20",
                            },
                            # Formal Big-R amendment in 10-K/A (-25% vs first)
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 75_000_000,
                                "accn": "0001234567-24-000099",
                                "form": "10-K/A",
                                "filed": "2024-05-15",
                            },
                        ]
                    }
                }
            }
        },
    }

    revs = extract_revisions_from_companyfacts(cf, submission=sub)
    assert len(revs) == 2

    little_r, big_r = revs[0], revs[1]
    assert little_r["revision_type"] == "little_r_silent"
    assert little_r["delta_abs"] == -12_000_000.0
    assert abs(little_r["delta_pct"] - (-0.12)) < 1e-6
    assert little_r["is_downward_revision"] is True
    assert little_r["lag_days"] == 365
    assert little_r["available_at_precision"] == "acceptance_datetime_plus_lag"
    assert little_r["revised_available_at_utc"] == "2024-02-20T12:35:00Z"

    assert big_r["revision_type"] == "big_r_amended"
    assert big_r["delta_abs"] == -25_000_000.0
    assert abs(big_r["delta_pct"] - (-0.25)) < 1e-6


def test_flags_stock_split_eps_without_calling_it_little_r() -> None:
    sub = _sample_submission()
    cf = {
        "cik": 1234567,
        "entityName": "SYNTHETIC TEST CORP",
        "facts": {
            "us-gaap": {
                "EarningsPerShareDiluted": {
                    "units": {
                        "USD/shares": [
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 4.00,
                                "accn": "0001234567-23-000010",
                                "form": "10-K",
                                "filed": "2023-02-20",
                            },
                            # 4-for-1 split adjusted EPS in next year's 10-K -> $1.00
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 1.00,
                                "accn": "0001234567-24-000010",
                                "form": "10-K",
                                "filed": "2024-02-20",
                            },
                        ]
                    }
                }
            }
        },
    }

    revs = extract_revisions_from_companyfacts(cf, submission=sub)
    assert len(revs) == 1
    assert revs[0]["split_adjusted_flag"] is True
    assert revs[0]["revision_type"] == "split_adjusted_per_share"


def test_ignores_period_mismatch_and_rounding_noise() -> None:
    sub = _sample_submission()
    cf = {
        "cik": 1234567,
        "entityName": "SYNTHETIC TEST CORP",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            # Q1 vs FY have different start dates -> must NEVER be compared
                            {
                                "start": "2022-01-01",
                                "end": "2022-03-31",
                                "val": 25_000_000,
                                "accn": "0001234567-23-000010",
                                "form": "10-Q",
                                "filed": "2022-05-01",
                            },
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 100_000_000,
                                "accn": "0001234567-23-000010",
                                "form": "10-K",
                                "filed": "2023-02-20",
                            },
                            # Tiny 0.1% rounding change -> filtered out by materiality threshold
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 100_100_000,
                                "accn": "0001234567-24-000010",
                                "form": "10-K",
                                "filed": "2024-02-20",
                            },
                        ]
                    }
                }
            }
        },
    }
    revs = extract_revisions_from_companyfacts(cf, submission=sub)
    assert revs == []


def test_item_402_promotes_nearby_revision_to_big_r() -> None:
    sub = _sample_submission(
        accs=["0001234567-23-000010", "0001234567-24-000005", "0001234567-24-000010"],
        forms=["10-K", "8-K", "10-K"],
        fdates=["2023-02-20", "2024-01-15", "2024-02-20"],
        adts=["2023-02-20T21:15:00.000Z", "2024-01-15T22:00:00.000Z", "2024-02-20T12:30:00.000Z"],
        extra_items=[[], ["4.02"], []],
    )
    cf = {
        "cik": 1234567,
        "entityName": "SYNTHETIC TEST CORP",
        "facts": {
            "us-gaap": {
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 100_000_000,
                                "accn": "0001234567-23-000010",
                                "form": "10-K",
                                "filed": "2023-02-20",
                            },
                            {
                                "start": "2022-01-01",
                                "end": "2022-12-31",
                                "val": 80_000_000,
                                "accn": "0001234567-24-000010",
                                "form": "10-K",
                                "filed": "2024-02-20",
                            },
                        ]
                    }
                }
            }
        },
    }
    revs = extract_revisions_from_companyfacts(cf, submission=sub)
    assert len(revs) == 1
    assert revs[0]["revision_type"] == "big_r_amended"


def test_split_ratio_and_session_helpers() -> None:
    assert detect_split_ratio(10.0, 2.5) is True
    assert detect_split_ratio(10.0, 8.7) is False
    sess = classify_us_market_session("2024-02-20T21:15:00.000Z")
    assert sess in {"after_hours", "utc_only_tzdata_missing"}
    assert classify_us_market_session("") == "unknown"
