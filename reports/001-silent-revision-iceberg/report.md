# Comparative changes and filing red flags in the SEC bulk snapshot

**Automorphic Research · v0.1.0-preview · Snapshot built 2026-12-09, audited 2026-12-10**

This heuristic ledger records when a later periodic filing reports a different numerical fact for the same XBRL tag, unit and period. An accession can change dozens of facts and an issuer can file many accessions. Counts below distinguish those units. The published v0.1.0 snapshot is **not yet PIT-ready for direct backtest ingestion**. [Hugging Face dataset](https://huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit) · [Published Parquet hashes](../../datasets/full_us_manifest.json)

## Coverage and counting units

| Snapshot table | Fact or flag rows | Distinct accessions | Distinct CIKs |
|---|---:|---:|---:|
| Comparative changes | 270,764 | 75,573 revised filings | 11,088 |
| Filing red flags | 143,990 | 140,079 flagged filings | 14,399 |
| Full-window scorecard | 15,854 issuer summaries | — | 15,854 |

The 15,854 CIKs passed the parser's filters and have at least one matching record in this SEC bulk snapshot. Of these, 4,766 appear only in the flag table and 10,178 have blank snapshot tickers. The revision and flag CIK populations overlap. The build did not construct a historical investable U.S. common-stock universe or establish its survivorship properties.

## Comparative changes in the published files

| Published `revision_type` | Fact rows | Share of non-split rows | Rule used in this snapshot |
|---|---:|---:|---|
| `little_r_silent` | 213,796 | 82.8% | Unamended comparative change outside the old Item 4.02 window, after split screening |
| `big_r_amended` | 44,543 | 17.2% | Revised periodic form had a `/A` suffix or the issuer had an Item 4.02 within 90 days on either side |
| `split_adjusted_per_share` | 12,425 | — | EPS ratio matched a common split multiplier within rounding tolerance. This rule took precedence in the published build. |

Among the **258,339 non-split fact rows**, 60.85% were downward relative to the first reported value. Within `little_r_silent` alone, 60.03% were downward. The median filing-date gap between the first and revised observations was **365 days**, consistent with annual comparative reporting. The ledger measures filing dates and provides no error-discovery date.

| Canonical metric | Non-split fact rows | Canonical metric | Non-split fact rows |
|---|---:|---|---:|
| Net income | 53,277 | Cash and cash equivalents | 16,623 |
| Operating income | 44,707 | Diluted EPS | 16,198 |
| Revenue | 37,541 | Total assets | 7,865 |
| Operating cash flow | 23,697 | Total liabilities | 7,318 |
| Stockholders' equity | 23,447 | Accounts receivable | 5,061 |
| Gross profit | 19,185 | Inventory | 3,420 |

The flag table counts one record per accession, event type and item code. It includes 74,332 late-filing notices, 22,272 auditor-change flags, 21,984 delisting-notice flags, 14,164 Form 25/25-NSE flags, 6,203 Item 4.02 non-reliance flags, 3,167 Item 2.04 flags and 1,868 Item 1.03 flags. An accession can appear in more than one category.

## Temporal audit of the v0.1.0 snapshot

| Check | Observed in the published files | Interpretation |
|---|---|---|
| Item 4.02 timing | 4,050 fact rows have a same-CIK notice 1–90 days after the revised filing. Of these, **2,228** were labeled `big_r_amended` with neither a `/A` form nor a prior/same-day notice within 90 days. | Those 2,228 labels depended on a future filing. The corrected parser uses only prior or same-day notices for classification. |
| Early periods | 532 rows have `period_end < 2009-01-01`. The earliest period end is 1967-05-25 (TENX, CIK `0000034956`, since-inception cash-flow context). The earliest first filing date is 2009-04-30. | Filing history and reporting-period history have different start dates. |
| Period ends after filing | 419 rows have `period_end > first_filed_date`. In 3 of them the period end also follows the revised filing date. | Inspect the filing context before assigning these facts to a historical period. |
| Missing acceptance times | 24,459 rows have revised `available_at_precision = filing_date_only`. In 32,076 rows `first_available_at_utc = unknown`. | These are separate, potentially overlapping tests. A filing date alone cannot establish intraday availability. |

Do not join the snapshot's `big_r_amended` labels or the full-window issuer scorecard to earlier dates in a backtest. Future filing flags and later fact changes enter those aggregates. An as-of calculation needs observations available by the historical cutoff. In new output, even `label_known_at_date` has day-level precision for same-day notices.

## GE as a negative control

GE (CIK `0000040545`) is a **negative control for ASC 205-20 discontinued-operations reclassifications**. The snapshot contains **292** GE `little_r_silent` fact rows across **44 distinct revised accessions**. In its 2024 Form 10-K, Note 2, GE describes discontinued operations associated with the GE Vernova and GE HealthCare spin-offs and presents comparative figures for prior years. This is a documented reason for changes in unamended comparatives. The 292 rows are screening matches. Attributing a specific row to a separation or to an error requires reviewing that accession. [GE 2024 Form 10-K, Note 2](https://www.sec.gov/Archives/edgar/data/40545/000004054525000015/ge-20241231.htm)

## Rebuilding and checking the evidence

The checked-in 10-issuer benchmark contains **738 comparative fact rows across 157 revised accessions and 10 CIKs**, plus **56 flag records across 56 accessions and 8 CIKs**. Its files are outputs of a live SEC fetch. They retain the original schema and can be checked offline. [Benchmark manifest](../../datasets/manifest.json)

For a new build, the parser tests materiality against both the first and preceding reported value, so a material return to the original value is retained. Each row carries `revision_class` (also available as `revision_type`), `heuristic_rule_basis` and `label_known_at_date`. An amended form or prior/same-day Item 4.02 takes precedence over an EPS ratio. A future Item 4.02 distance is stored in `retrospective_future_402_days` for retrospective audits only. Exclude it from historical features. The bulk builder includes archived submissions shards and the issuer scorecard uses the standard median for even-length samples.

To inspect the data remotely without pre-downloading the full file, use DuckDB's `httpfs` extension with network access. The same SQL works offline on local Parquet. [Query and build instructions](../../README.md#querying-the-data) · [SEC bulk build script](../../kaggle/run_full_us_build.py)

Automorphic Research licenses its curated compilation and original report under CC BY 4.0. SEC EDGAR is the public regulatory source for the underlying numerical facts and filing metadata. [Data license](../../DATA_LICENSE)
