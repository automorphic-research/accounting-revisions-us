"""Synthetic tests for comparative changes, filing evidence, and heuristic labels."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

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
                            # The /A suffix triggers the amendment bucket (-25% vs first).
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
    assert little_r["revision_class"] == little_r["revision_type"]
    assert little_r["heuristic_rule_basis"] == "unamended_comparative_change"
    assert little_r["revision_type"] == "little_r_silent"
    assert little_r["delta_abs"] == -12_000_000.0
    assert abs(little_r["delta_pct"] - (-0.12)) < 1e-6
    assert little_r["is_downward_revision"] is True
    assert little_r["lag_days"] == 365
    assert little_r["available_at_precision"] == "acceptance_datetime_plus_lag"
    assert little_r["revised_available_at_utc"] == "2024-02-20T12:35:00Z"

    assert big_r["revision_type"] == "big_r_amended"
    assert big_r["heuristic_rule_basis"] == "form_amendment_suffix"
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
    assert revs[0]["heuristic_rule_basis"] == "split_ratio_heuristic"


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
                            # Q1 and FY end on different dates and belong to separate periods.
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


def _comparatives(values: list[float], *, form: str = "10-K", per_share: bool = False) -> dict:
    rows = [
        {
            "start": "2022-01-01",
            "end": "2022-12-31",
            "val": value,
            "filed": f"{2023 + i}-02-20",
            "accn": f"0001234567-{23 + i}-000010",
            "form": form if i else "10-K",
        }
        for i, value in enumerate(values)
    ]
    tag, unit = ("EarningsPerShareDiluted", "USD/shares") if per_share else ("NetIncomeLoss", "USD")
    return {
        "cik": 1234567,
        "facts": {"us-gaap": {tag: {"units": {unit: rows}}}},
    }


def _notices(offsets: list[int]) -> dict:
    filing = date(2024, 2, 20)
    recent = {
        "accessionNumber": [f"0001234567-24-{i:06d}" for i in range(len(offsets))],
        "form": ["8-K"] * len(offsets),
        "items": ["4.02"] * len(offsets),
        "filingDate": [(filing + timedelta(days=days)).isoformat() for days in offsets],
    }
    return {"cik": 1234567, "filings": {"recent": recent}}


@pytest.mark.parametrize(("offsets", "prior", "future_days"), [
    ([-91], False, None), ([-90], True, None), ([-10], True, None), ([0], True, None),
    ([30], False, 30), ([90], False, 90), ([91], False, None),
    ([90, -10, 1, 30], True, 1),
])
def test_item_402_date_window(offsets: list[int], prior: bool, future_days: int | None) -> None:
    row, = extract_revisions_from_companyfacts(_comparatives([1_000_000, 800_000]), _notices(offsets))
    assert row["revision_class"] == row["revision_type"] == ("big_r_amended" if prior else "little_r_silent")
    expected_basis = "prior_or_same_day_item_402" if prior else "unamended_comparative_change"
    assert row["heuristic_rule_basis"] == expected_basis
    assert row["label_known_at_date"] == row["revised_filed_date"] == "2024-02-20"
    assert row["retrospective_future_402_days"] == future_days


@pytest.mark.parametrize(("form", "offsets", "basis"), [
    ("10-K/A", [], "form_amendment_suffix"),
    ("10-K/A", [-10], "form_amendment_suffix"),
    ("10-K", [0], "prior_or_same_day_item_402"),
])
def test_amendment_evidence_precedes_eps_ratio(form: str, offsets: list[int], basis: str) -> None:
    facts = _comparatives([4.0, 1.0], form=form, per_share=True)
    row, = extract_revisions_from_companyfacts(facts, _notices(offsets))
    assert row["revision_class"] == "big_r_amended"
    assert row["heuristic_rule_basis"] == basis
    assert row["split_adjusted_flag"] is False


def test_material_steps_include_reversion_to_original_value() -> None:
    rows = extract_revisions_from_companyfacts(_comparatives([1_000_000, 1_300_000, 1_200_000, 1_000_000]))
    assert [r["first_value"] for r in rows] == [1_000_000] * 3
    assert [r["prev_value"] for r in rows] == [1_000_000, 1_300_000, 1_200_000]
    assert [r["delta_abs"] for r in rows] == [300_000, 200_000, 0]
    assert [r["delta_pct"] for r in rows] == [0.3, 0.2, 0]
    assert [r["delta_vs_prev_abs"] for r in rows] == [300_000, -100_000, -200_000]
    assert [r["delta_vs_prev_pct"] for r in rows] == [0.3, -0.076923, -0.166667]
    assert [r["direction"] for r in rows] == ["upward", "upward", "unchanged"]
    assert [r["direction_vs_prev"] for r in rows] == ["upward", "downward", "downward"]
    assert all(r["is_material_revision"] for r in rows)


def test_first_baseline_can_qualify_an_immaterial_step() -> None:
    rows = extract_revisions_from_companyfacts(_comparatives([1_000_000, 1_300_000, 1_301_000, 1_301_000]))
    assert [r["delta_vs_prev_abs"] for r in rows] == [300_000, 1_000]


def test_absolute_and_relative_floors_must_use_the_same_baseline() -> None:
    # The last observation clears only the dollar floor vs first and only the relative floor vs previous.
    facts = _comparatives([1_000_000, 1_000, 11_000])
    assert extract_revisions_from_companyfacts(facts, min_rel_change=1.0) == []
    rows = extract_revisions_from_companyfacts(facts, min_rel_change=1.0, include_immaterial=True)
    assert [r["is_material_revision"] for r in rows] == [False, False]


def test_previous_value_includes_filtered_observations_and_zero_baselines() -> None:
    rows = extract_revisions_from_companyfacts(_comparatives([0, 10, -200_000, 0, 300_000]))
    assert [r["prev_value"] for r in rows] == [10, -200_000, 0]
    assert [r["delta_pct"] for r in rows] == [None, None, None]
    assert [r["delta_vs_prev_pct"] for r in rows] == [-20_001, 1.0, None]


def test_split_ratio_and_session_helpers() -> None:
    assert detect_split_ratio(10.0, 2.5) is True
    assert detect_split_ratio(10.0, 8.7) is False
    sess = classify_us_market_session("2024-02-20T21:15:00.000Z")
    assert sess in {"after_hours", "utc_only_tzdata_missing"}
    assert classify_us_market_session("") == "unknown"
