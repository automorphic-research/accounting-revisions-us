# Report #002: The Silent Revision Iceberg — 17 Years of Unannounced "Little-r" Financial Revisions Across 15,854 U.S. Issuers

> **Author**: Automorphic Research (得一研究)  
> **Date**: 2026-12-09  
> **License**: CC BY 4.0  
> **Full-Universe Dataset (`17.7 MB` zstd Parquet)**: [`huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit`](https://huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit)  
> **Reproducible Cloud Builder**: [`kaggle/run_full_us_build.py`](../../kaggle/run_full_us_build.py)  
> **Full-Universe SHA-256 Manifest**: [`datasets/full_us_manifest.json`](../../datasets/full_us_manifest.json)

---

## Executive Summary

Point-in-time backtesting of U.S. equity fundamental factors faces a silent, structural distortion that standard filing-date filters fail to catch: **unannounced comparative revisions ("Little-r" revisions)**.

Streaming the entire public-domain U.S. SEC EDGAR bulk XBRL archive (`companyfacts.zip` + `submissions.zip`, `17 U.S.C. § 105`) across **15,854 SEC registrants** (including delisted and bankrupt corporations — zero survivorship bias), we uncover four empirical facts:

1. **82.8% of non-split material financial revisions are silent ("Little-r")**: Across **270,764** material revisions (`>= 1%` and `>= \$100,000` or `>= \$0.02/share`), **213,796** occurred quietly inside routine comparative `10-K`/`10-Q`/`20-F` filings with **no `/A` amendment and no `8-K Item 4.02` non-reliance disclosure**; only **44,543 (17.2%)** were formal "Big-R" amended restatements (after explicitly isolating **12,425** stock-split per-share adjustments).
2. **60.85% of non-split revisions are downward**: When companies quietly revise historical revenue, net income, or cash flow, more than three out of five changes revise previously reported figures **downward**.
3. **Median hidden lag is exactly 365 days (1 full year)**: Silent revisions overwhelmingly surface inside the comparative prior-year column of the next annual or quarterly filing (`median_lag_days = 365.0`). Any fundamental database that overwrites prior-period records with the latest reported figure leaks a full year of future accounting corrections into historical factor backtests.
4. **143,990 discrete accounting & distress red-flag events**: Alongside the XBRL revision ledger, we align exact SEC `acceptanceDateTime` timestamps and U.S. Eastern session labels (`pre_market` / `intraday` / `after_hours` / `weekend`) for **74,332** late-filing notices (`NT 10-K/Q/20-F`), **22,272** auditor changes (`8-K Item 4.01`), **21,984** delisting notices (`8-K Item 3.01`), **14,164** deregistrations (`Form 25/25-NSE`), **6,203** formal non-reliance restatements (`8-K Item 4.02`), **3,167** debt acceleration/default notices (`8-K Item 2.04`), and **1,868** bankruptcy/receivership filings (`8-K Item 1.03`).

---

## 1. Full-Universe Breakdown (15,854 U.S. SEC Registrants)

### Revision Distribution by Class
| Classification | Row Count | Share of Non-Split | Definition |
|---|---:|---:|---|
| **`little_r_silent`** | **213,796** | **82.8%** | Material change on exact `(raw_xbrl_tag, unit, period_start, period_end)` inside a routine `10-K`/`10-Q`/`20-F` with no `/A` and no nearby `8-K Item 4.02` |
| **`big_r_amended`** | **44,543** | **17.2%** | Material change in an amended filing (`10-K/A`, `10-Q/A`, `20-F/A`, `40-F/A`) or within `±90` days of an `8-K Item 4.02` non-reliance disclosure |
| **`split_adjusted_per_share`** | **12,425** | *(isolated)* | Per-share comparative change matching standard forward/reverse split ratios (with 2-decimal EPS rounding tolerance) |
| **Total Material Revisions** | **270,764** | — | Spanning **11,088** unique SEC registrants |

### Non-Split Revisions by Canonical Financial Metric
| Canonical Metric | Non-Split Revisions |
|---|---:|
| `net_income` | 53,277 |
| `operating_income` | 44,707 |
| `revenue` | 37,541 |
| `operating_cash_flow` | 23,697 |
| `stockholders_equity` | 23,447 |
| `gross_profit` | 19,185 |
| `cash_and_equivalents` | 16,623 |
| `eps_diluted` | 16,198 |
| `total_assets` | 7,865 |
| `total_liabilities` | 7,318 |
| `accounts_receivable` | 5,061 |
| `inventory` | 3,420 |

---

## 2. Empirical Contrast: Benchmark Case Studies

To validate precision and false-positive discipline, our live 10-issuer benchmark (`datasets/`) contrasts documented accounting trouble spots against mega-cap controls:

| Ticker | Little-r Silent | Big-R Amended | Split-Isolated | Downward (Non-Split) | `8-K 4.02` (Non-Reliance) | `8-K 4.01` (Auditor Change) | `NT 10-K/Q` (Late Filing) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`SMCI`** | 11 | **73** | 7 | **43** | **1** | **3** | **13** |
| **`ADM`** | 21 | **2** | 0 | **20** | **1** | 0 | **2** |
| **`M`** | **101** | 0 | 0 | **52** | 0 | 0 | 0 |
| **`GE`** *(spin-off reclassifications)* | 292 | 0 | 14 | 236 | 0 | 2 | 0 |
| **`GOOGL`** *(control)* | 9 | 0 | 7 | **0** | 0 | 0 | 0 |

And across the full 15,854-issuer universe, the top Big-R + red-flag cluster surfaces notorious historical blowups and accounting restatement sagas — including **General Cable (`0000886035`, 218 Big-R, 3× Item 4.02)**, **Pareteum Corp (`0001084384`, 133 Big-R, 4× Item 4.02, 7× Auditor Changes, 32× Late Filings)**, **Weatherford International (`0001453090`, 130 Big-R, 3× Item 4.02)**, **Iconix Brand Group (`0000857737`, 143 Big-R, 3× Item 4.02)**, and **Orthofix Medical (`0000884624`, 182 Big-R, 2× Item 4.02)**.

---

## 3. Honest Accounting & Methodological Boundaries

A credible quantitative database must state explicitly what a comparative revision **is** and **is not**:

1. **Discontinued Operations & Spin-Off Reclassifications ≠ Fraud**: Conglomerates executing major divestitures or spin-offs (such as **General Electric** separating GE HealthCare and GE Vernova, or **Danaher**) legitimately restate comparative prior-period continuing-operations lines inside routine `10-K`/`10-Q` filings under ASC 205-20. Researchers using `little_r_silent` as an accounting-quality alpha factor must combine it with corporate action context, downward bias, and discrete red flags (`Item 4.02`, `Item 4.01`, `NT 10-K/Q`) rather than equating every silent change with malfeasance.
2. **Same-Tag Strictness**: Comparing strictly within `(raw_xbrl_tag, unit, period_start, period_end)` eliminates false revisions from taxonomy migrations (e.g., ASC 606), at the known trade-off that a revision accompanied by an XBRL tag rename will not be linked across tags.
3. **Timestamp Honesty**: When SEC `submissions` metadata provides `acceptanceDateTime`, `available_at_utc` adds a deterministic 5-minute EDGAR dissemination buffer (`available_at_precision = "acceptance_datetime_plus_lag"`); older accessions lacking `acceptanceDateTime` are explicitly tagged `"filing_date_only"` rather than fabricating intraday timestamps.

---

## 4. Reproduce Instantly via DuckDB (`hf://`, Zero Download)

```sql
-- Top downward silent net-income revisions across all 15,854 U.S. SEC issuers
SELECT cik, ticker, entity_name, period_end,
       first_filed_date, revised_filed_date, lag_days,
       first_value, revised_value, round(delta_pct * 100, 2) AS delta_pct_100
FROM 'hf://datasets/automorphic-research/us-accounting-revisions-pit/xbrl_silent_revisions.parquet'
WHERE revision_type = 'little_r_silent'
  AND canonical_metric = 'net_income'
  AND is_downward_revision = TRUE
ORDER BY delta_abs ASC
LIMIT 20;
```
