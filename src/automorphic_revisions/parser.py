"""Core point-in-time SEC XBRL silent revision & accounting red-flag parser.

Design invariants:
  1. Same-tag exact-period comparison: compares values across sequential SEC
     accessions strictly within the same `(raw_xbrl_tag, unit, period_start, period_end)`
     key so accounting standard tag switches (e.g. ASC 606) never produce false revisions.
  2. Split-adjustment guard: flags per-share comparative changes matching standard
     forward/reverse stock-split multipliers (`split_adjusted_flag = True`).
  3. Honest Big-R vs Little-r classification:
     - `big_r_amended`: revised in an amended form (`10-K/A`, `10-Q/A`, `20-F/A`, `40-F/A`)
       or within +/- 90 days of an Item 4.02 non-reliance 8-K.
     - `little_r_silent`: revised silently inside a routine comparative `10-K` / `10-Q` / `20-F`
       with no `/A` amendment and no associated Item 4.02 notice.
  4. Honest timestamps: maps accession numbers to exact SEC `acceptanceDateTime` from
     submissions metadata; falls back explicitly to `filing_date_only` rather than
     fabricating intraday timestamps.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from automorphic_revisions.taxonomy import (
    AMENDED_FORMS,
    COMMON_SPLIT_RATIOS,
    PERIODIC_FORMS,
    RED_FLAG_8K_ITEMS,
    RED_FLAG_FORMS,
    TAG_TO_SPEC,
)

try:
    _NY_TZ: ZoneInfo | None = ZoneInfo("America/New_York")
except ZoneInfoNotFoundError:
    _NY_TZ = None


def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _parse_acceptance_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def classify_us_market_session(acceptance_utc: str | None) -> str:
    """Classify an SEC UTC acceptance timestamp into US Eastern equity session buckets."""
    dt = _parse_acceptance_utc(acceptance_utc)
    if dt is None:
        return "unknown"
    if _NY_TZ is None:
        # Fallback to EST/EDT-free marker when OS tzdata is unavailable
        return "utc_only_tzdata_missing"
    et = dt.astimezone(_NY_TZ)
    if et.weekday() >= 5:
        return "weekend"
    minutes = et.hour * 60 + et.minute
    if minutes < 9 * 60 + 30:
        return "pre_market"
    if minutes < 16 * 60:
        return "intraday"
    return "after_hours"


def detect_split_ratio(first_value: float, revised_value: float, tolerance: float = 0.015) -> bool:
    """Return True if revised_value / first_value matches a common stock split ratio.

    Accounts for 2-decimal EPS rounding error (+/- $0.005 on original per-share values)
    so reverse splits on small EPS values (e.g. GE 1-for-8) are not misclassified.
    """
    if first_value == 0.0 or revised_value == 0.0:
        return False
    if (first_value > 0) != (revised_value > 0):
        return False
    for target in COMMON_SPLIT_RATIOS:
        expected = first_value * target
        rounding_slack = 0.006 * max(target, 1.0)
        allowed = max(abs(expected) * tolerance, rounding_slack)
        if abs(revised_value - expected) <= allowed:
            return True
    return False


def build_sec_filing_url(cik: str, accession_number: str, primary_document: str = "") -> str:
    cik_int = str(int(cik))
    acc_nodash = accession_number.replace("-", "")
    if primary_document:
        return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{primary_document}"
    return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{accession_number}-index.htm"


def extract_submission_index(submission: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Build an accession -> metadata lookup and extract accounting red-flag events.

    Returns:
        (accession_meta, red_flags)
    """
    cik = str(submission.get("cik", "")).zfill(10)
    entity_name = str(submission.get("name") or "").strip()
    tickers = submission.get("tickers") or []
    primary_ticker = str(tickers[0]).upper() if tickers else ""

    accession_meta: dict[str, dict[str, Any]] = {}
    red_flags: list[dict[str, Any]] = []

    def _ingest_block(block: dict[str, Any]) -> None:
        accs = block.get("accessionNumber") or []
        forms = block.get("form") or []
        fdates = block.get("filingDate") or []
        adates = block.get("acceptanceDateTime") or []
        items_list = block.get("items") or []
        pdocs = block.get("primaryDocument") or []

        n = len(accs)
        for i in range(n):
            acc = str(accs[i])
            form = str(forms[i]).strip() if i < len(forms) else ""
            fdate = str(fdates[i]).strip() if i < len(fdates) else ""
            adt = str(adates[i]).strip() if i < len(adates) else ""
            pdoc = str(pdocs[i]).strip() if i < len(pdocs) else ""
            raw_items = items_list[i] if i < len(items_list) else []
            if isinstance(raw_items, str):
                items = [x.strip() for x in raw_items.split(",") if x.strip()]
            elif isinstance(raw_items, list):
                items = [str(x).strip() for x in raw_items if str(x).strip()]
            else:
                items = []

            accession_meta[acc] = {
                "form": form,
                "filing_date": fdate,
                "acceptance_datetime_utc": adt,
                "primary_document": pdoc,
                "items": items,
            }

            session = classify_us_market_session(adt)
            url = build_sec_filing_url(cik, acc, pdoc)

            if form in RED_FLAG_FORMS:
                red_flags.append(
                    {
                        "cik": cik,
                        "ticker": primary_ticker,
                        "entity_name": entity_name,
                        "event_type": RED_FLAG_FORMS[form],
                        "form": form,
                        "item_code": "",
                        "accession_number": acc,
                        "filing_date": fdate,
                        "acceptance_datetime_utc": adt or "unknown",
                        "us_market_session": session,
                        "sec_filing_url": url,
                    }
                )
            elif form in {"8-K", "8-K/A"} and items:
                for code in items:
                    if code in RED_FLAG_8K_ITEMS:
                        red_flags.append(
                            {
                                "cik": cik,
                                "ticker": primary_ticker,
                                "entity_name": entity_name,
                                "event_type": RED_FLAG_8K_ITEMS[code],
                                "form": form,
                                "item_code": code,
                                "accession_number": acc,
                                "filing_date": fdate,
                                "acceptance_datetime_utc": adt or "unknown",
                                "us_market_session": session,
                                "sec_filing_url": url,
                            }
                        )

    recent = (submission.get("filings") or {}).get("recent")
    if isinstance(recent, dict):
        _ingest_block(recent)

    # Support optional pre-merged historical blocks attached under `_extra_filings`
    for extra in submission.get("_extra_filings") or []:
        if isinstance(extra, dict):
            _ingest_block(extra)

    # Deduplicate red flags deterministically by (accession_number, event_type, item_code)
    seen: set[tuple[str, str, str]] = set()
    unique_flags: list[dict[str, Any]] = []
    for rf in sorted(red_flags, key=lambda x: (x["filing_date"], x["accession_number"], x["event_type"])):
        k = (rf["accession_number"], rf["event_type"], rf["item_code"])
        if k not in seen:
            seen.add(k)
            unique_flags.append(rf)

    return accession_meta, unique_flags


def extract_red_flags_from_submission(submission: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all accounting & distress red-flag events from an SEC submissions JSON."""
    _, red_flags = extract_submission_index(submission)
    return red_flags


def _near_item_402(revised_date: date | None, item_402_dates: list[date], window_days: int = 90) -> bool:
    if revised_date is None or not item_402_dates:
        return False
    for d402 in item_402_dates:
        if abs((revised_date - d402).days) <= window_days:
            return True
    return False


def extract_revisions_from_companyfacts(
    companyfacts: dict[str, Any],
    submission: dict[str, Any] | None = None,
    *,
    min_rel_change: float = 0.01,
    min_abs_usd: float = 100_000.0,
    min_abs_per_share: float = 0.02,
    include_immaterial: bool = False,
    propagation_lag_minutes: int = 5,
) -> list[dict[str, Any]]:
    """Extract bi-temporal Little-r silent and Big-R amended financial revisions.

    Compares the first periodic SEC filing for an exact `(raw_xbrl_tag, unit, start, end)`
    against subsequent periodic filings reporting a different numeric value for that exact
    historical period.
    """
    cik = str(companyfacts.get("cik", "")).zfill(10)
    entity_name = str(companyfacts.get("entityName") or "").strip()
    primary_ticker = ""
    accession_meta: dict[str, dict[str, Any]] = {}
    item_402_dates: list[date] = []

    if submission is not None:
        sub_name = str(submission.get("name") or "").strip()
        if sub_name and not entity_name:
            entity_name = sub_name
        tickers = submission.get("tickers") or []
        if tickers:
            primary_ticker = str(tickers[0]).upper()
        accession_meta, flags = extract_submission_index(submission)
        for rf in flags:
            if rf["event_type"] == "non_reliance_restatement_8k_402":
                d = _parse_iso_date(rf["filing_date"])
                if d is not None:
                    item_402_dates.append(d)

    facts_root = companyfacts.get("facts") or {}
    revisions: list[dict[str, Any]] = []

    for taxonomy_ns in ("us-gaap", "ifrs-full"):
        ns_dict = facts_root.get(taxonomy_ns)
        if not isinstance(ns_dict, dict):
            continue

        for raw_tag, tag_obj in ns_dict.items():
            spec = TAG_TO_SPEC.get(raw_tag)
            if spec is None or not isinstance(tag_obj, dict):
                continue

            units_dict = tag_obj.get("units") or {}
            if not isinstance(units_dict, dict):
                continue

            for unit_name, entries in units_dict.items():
                if not isinstance(entries, list):
                    continue
                if spec.is_per_share:
                    if "/shares" not in unit_name.lower():
                        continue
                else:
                    if unit_name != "USD":
                        continue

                # Group observations strictly by exact period key
                grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
                for row in entries:
                    if not isinstance(row, dict):
                        continue
                    form = str(row.get("form") or "").strip()
                    if form not in PERIODIC_FORMS:
                        continue
                    acc = str(row.get("accn") or "").strip()
                    filed = str(row.get("filed") or "").strip()
                    val = row.get("val")
                    end_s = str(row.get("end") or "").strip()
                    start_s = str(row.get("start") or "").strip()
                    if not acc or not filed or not end_s or val is None:
                        continue
                    if spec.statement_kind == "duration" and not start_s:
                        continue
                    if spec.statement_kind == "instant" and start_s:
                        continue
                    try:
                        val_f = float(val)
                    except (TypeError, ValueError):
                        continue

                    period_key = (start_s, end_s)
                    # Within a single accession, keep only unique period values; if duplicate
                    # entries exist inside the same accession (e.g. dimensional collision),
                    # mark ambiguous and skip that accession to prevent false positives.
                    existing = grouped[period_key].get(acc)
                    if existing is None:
                        grouped[period_key][acc] = {
                            "accn": acc,
                            "form": form,
                            "filed": filed,
                            "val": val_f,
                            "ambiguous": False,
                        }
                    elif abs(existing["val"] - val_f) > 1e-9:
                        existing["ambiguous"] = True

                for (start_s, end_s), acc_map in grouped.items():
                    valid_obs = [o for o in acc_map.values() if not o["ambiguous"]]
                    if len(valid_obs) < 2:
                        continue

                    # Compute duration_days for duration metrics
                    end_d = _parse_iso_date(end_s)
                    start_d = _parse_iso_date(start_s) if start_s else None
                    duration_days = (end_d - start_d).days if (start_d and end_d) else 0
                    if spec.statement_kind == "duration" and duration_days <= 0:
                        continue

                    # Enrich with exact acceptanceDateTime and sort strictly chronologically
                    enriched: list[dict[str, Any]] = []
                    for o in valid_obs:
                        meta = accession_meta.get(o["accn"], {})
                        adt = meta.get("acceptance_datetime_utc") or ""
                        pdoc = meta.get("primary_document") or ""
                        sort_key = (o["filed"], adt or "9999", o["accn"])
                        enriched.append({**o, "adt": adt, "pdoc": pdoc, "sort_key": sort_key})

                    enriched.sort(key=lambda x: x["sort_key"])
                    first = enriched[0]
                    first_val = first["val"]
                    first_date = _parse_iso_date(first["filed"])
                    first_adt_dt = _parse_acceptance_utc(first["adt"])
                    first_avail_str = (
                        (first_adt_dt + timedelta(minutes=propagation_lag_minutes)).strftime(
                            "%Y-%m-%dT%H:%M:%SZ"
                        )
                        if first_adt_dt
                        else "unknown"
                    )

                    prev_val = first_val
                    for obs in enriched[1:]:
                        rev_val = obs["val"]
                        # Only emit when value actually changes relative to the immediately preceding filing
                        if abs(rev_val - prev_val) <= 1e-9:
                            continue

                        delta_abs = rev_val - first_val
                        delta_pct = (
                            delta_abs / abs(first_val)
                            if abs(first_val) > 1e-9
                            else (1.0 if abs(delta_abs) > 0 else 0.0)
                        )
                        abs_threshold = min_abs_per_share if spec.is_per_share else min_abs_usd
                        is_material = abs(delta_pct) >= min_rel_change and abs(delta_abs) >= abs_threshold

                        if not include_immaterial and not is_material:
                            prev_val = rev_val
                            continue

                        split_flag = (
                            detect_split_ratio(first_val, rev_val) if spec.is_per_share else False
                        )
                        rev_date = _parse_iso_date(obs["filed"])
                        lag_days = (rev_date - first_date).days if (rev_date and first_date) else -1
                        if lag_days < 0:
                            prev_val = rev_val
                            continue

                        is_big_r = (obs["form"] in AMENDED_FORMS) or _near_item_402(
                            rev_date, item_402_dates
                        )
                        if split_flag:
                            rev_type = "split_adjusted_per_share"
                        elif is_big_r:
                            rev_type = "big_r_amended"
                        else:
                            rev_type = "little_r_silent"

                        rev_adt_dt = _parse_acceptance_utc(obs["adt"])
                        rev_avail_str = (
                            (rev_adt_dt + timedelta(minutes=propagation_lag_minutes)).strftime(
                                "%Y-%m-%dT%H:%M:%SZ"
                            )
                            if rev_adt_dt
                            else "unknown"
                        )

                        revisions.append(
                            {
                                "cik": cik,
                                "ticker": primary_ticker,
                                "entity_name": entity_name,
                                "taxonomy": taxonomy_ns,
                                "canonical_metric": spec.canonical,
                                "raw_xbrl_tag": raw_tag,
                                "unit": unit_name,
                                "statement_kind": spec.statement_kind,
                                "period_start": start_s or "",
                                "period_end": end_s,
                                "duration_days": duration_days,
                                "first_accession": first["accn"],
                                "first_form": first["form"],
                                "first_filed_date": first["filed"],
                                "first_available_at_utc": first_avail_str,
                                "first_value": first_val,
                                "revised_accession": obs["accn"],
                                "revised_form": obs["form"],
                                "revised_filed_date": obs["filed"],
                                "revised_available_at_utc": rev_avail_str,
                                "available_at_precision": (
                                    "acceptance_datetime_plus_lag"
                                    if rev_adt_dt is not None
                                    else "filing_date_only"
                                ),
                                "revised_us_market_session": classify_us_market_session(obs["adt"]),
                                "revised_value": rev_val,
                                "delta_abs": round(delta_abs, 6),
                                "delta_pct": round(delta_pct, 6),
                                "is_downward_revision": delta_abs < 0,
                                "is_material_revision": is_material,
                                "split_adjusted_flag": split_flag,
                                "revision_type": rev_type,
                                "lag_days": lag_days,
                                "first_sec_url": build_sec_filing_url(cik, first["accn"], first["pdoc"]),
                                "revised_sec_url": build_sec_filing_url(cik, obs["accn"], obs["pdoc"]),
                            }
                        )
                        prev_val = rev_val

    revisions.sort(
        key=lambda r: (
            r["cik"],
            r["revised_filed_date"],
            r["canonical_metric"],
            r["period_end"],
            r["revised_accession"],
        )
    )
    return revisions
