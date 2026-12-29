# Automorphic Revisions

![When a reported number changes](cover.png)

**Inspection-only preview.** [Try a related macro revision example](https://automorphic-research.github.io/daily-essence/002.html). The example uses BLS data. This repository examines SEC filings.

## Offline example · diluted EPS of 1 → 1.3 → 1

Use this source checkout and a clean CPython 3.12 environment (tested on 3.12.10). Install the pinned runtime once. For disconnected setup, first download the wheels on a connected machine with the same platform and Python version using `python -m pip download -r examples/requirements.txt -d wheels`. Transfer that directory alongside the checkout.

```sh
python -m pip install --no-index --find-links wheels -r examples/requirements.txt
python -B examples/replay_eps.py
```

With the pinned packages installed, only the second command is needed. It calls the local parser with synthetic annual filings for one unchanged period. No SEC request or published snapshot is involved.

| EPS (USD/share) | Change from first | Change from previous |
|---|---|---|
| 1.30 | +0.30 (+30%) | +0.30 (+30%) |
| 1.00 | 0.00 (0%) | −0.30 (−23.0769%) |

The script prints fractional changes (−0.230769 means −23.0769%). The reversal still clears the preceding-value screen. Both rows are heuristic `little_r_silent` cases. A separate audit adds an Item 4.02 one day after the reversal and checks that only retrospective metadata changes. Never use that future distance as a historical feature. Filing dates do not establish intraday receipt. This check does not repair previously published data.

[![CI](https://github.com/automorphic-research/accounting-revisions-us/actions/workflows/ci.yml/badge.svg)](https://github.com/automorphic-research/accounting-revisions-us/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/automorphic-revisions)](https://pypi.org/project/automorphic-revisions/)
[![Hugging Face dataset](https://img.shields.io/badge/Hugging%20Face-us--accounting--revisions--pit-ffd21e)](https://huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit)
[![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776ab)](pyproject.toml)
[![Code license MIT](https://img.shields.io/badge/code-MIT-2ea043)](LICENSE)
[![Compilation license CC BY 4.0](https://img.shields.io/badge/compilation-CC%20BY%204.0-0969da)](DATA_LICENSE)

**v0.1.0-preview** is a heuristic SEC XBRL comparative-change and filing red-flag ledger. The Python package version is `0.1.0`. The published tables are **not yet point-in-time (PIT) ready for direct backtest ingestion**. Use them to locate changes to a reported number and inspect the underlying filings.

## What the published snapshot counts

The v0.1.0 Hugging Face snapshot contains **15,854 filtered CIKs** with at least one matching record in the SEC bulk snapshot. Of these, 11,088 have comparative-change rows and 4,766 have filing flags only. The snapshot ticker is blank for 10,178 CIKs. This selection does not establish a historical investable U.S. common-stock universe or measure survivorship bias. [Dataset](https://huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit) · [Full snapshot manifest](datasets/full_us_manifest.json)

| Table | Counting unit | Published snapshot |
|---|---|---|
| `xbrl_silent_revisions` | Changed fact for an exact tag, unit and period in a revised accession | 270,764 rows across 75,573 revised accessions, including 213,796 rows labeled `little_r_silent`, 44,543 labeled `big_r_amended` and 12,425 split-ratio matches |
| `accounting_red_flags` | Accession, flag type and item code | 143,990 records across 140,079 distinct accessions. A single filing can carry multiple flags. |
| `issuer_revision_scorecard` | One CIK across the full build window | 15,854 rows. Joining these aggregates to earlier dates exposes later filings. |

**Audit of the published snapshot, 2026-12-10**

- **Look-ahead.** Of 4,050 fact rows with a same-issuer Item 4.02 filed 1–90 days later, **2,228 were labeled `big_r_amended` solely on that future evidence**. They had neither a `/A` form nor a prior/same-day notice in the 90-day window. Keep the published `big_r_amended` labels and the full-window scorecard out of historical backtest joins. The parser fix takes effect on rebuild.
- **Period dates.** 532 rows have `period_end < 2009-01-01`. The earliest is 1967-05-25, a since-inception cash-flow context for TENX (CIK `0000034956`). The earliest `first_filed_date` is 2009-04-30. For 419 rows the period ends after the first filing date. In 3 of those rows it also ends after the revised filing date.
- **Time precision.** 24,459 rows have `available_at_precision = filing_date_only`. Another measurement, `first_available_at_utc = unknown`, applies to 32,076 rows. These count revised and first filings respectively and may overlap. Where an acceptance time exists, the parser adds a configurable delay (five minutes by default). The resulting time is an estimate.
- **Direction and timing.** Against the first reported value, 60.85% of all non-split fact rows are downward, compared with 60.03% within `little_r_silent`. The median filing-date gap is 365 days, consistent with annual comparative reporting. Neither filing date identifies when an error was discovered.

**GE (CIK `0000040545`) is a negative control for ASC 205-20 discontinued-operations reclassifications.** The benchmark has 292 `little_r_silent` fact rows across 44 revised accessions for GE. Its 2024 Form 10-K, Note 2, describes discontinued operations following the GE Vernova and GE HealthCare spin-offs. One separation can change many prior-period figures in routine comparatives. Establishing the cause of an individual row requires reviewing the filing. [GE 2024 Form 10-K, Note 2](https://www.sec.gov/Archives/edgar/data/40545/000004054525000015/ge-20241231.htm) · [Snapshot audit report](reports/001-silent-revision-iceberg/report.md)

## Reading new parser output

The parser compares consecutive unambiguous observations within a CIK, taxonomy, raw XBRL tag, unit, period start and period end. It emits a changed value if it clears both the absolute and relative thresholds against **either** the first or the immediately preceding observation. Defaults are 1% and $100,000, or 1% and $0.02 per share. These are screening thresholds. A change of tag is outside this comparison.

| Columns | Meaning |
|---|---|
| `first_value`, `delta_abs`, `delta_pct`, `direction` | Change from the first observation. Both delta fields are signed. Percent changes are fractions (0.10 = 10%). |
| `prev_value`, `delta_vs_prev_abs`, `delta_vs_prev_pct`, `direction_vs_prev` | Change from the preceding observation, including observations below the screening thresholds. A return to the first value can have `direction = unchanged` and a material downward step. Percent change is missing at a zero baseline and the absolute threshold applies. |
| `revision_class`, `revision_type` | Identical heuristic bucket in new output. `revision_type` is also present in the published snapshots. |
| `heuristic_rule_basis` | First matching rule in the order below. |
| `label_known_at_date` | Equals `revised_filed_date`. The label uses filing **dates**. A same-day Item 4.02 could have arrived later in the session. |
| `retrospective_future_402_days` | Days to the nearest later Item 4.02 within 1–90 days, blank otherwise. **Retrospective audit metadata only. Exclude from PIT features.** |

The following rules select one bucket per changed fact. None establishes an SEC accounting-error verdict or links an Item 4.02 to a specific fact.

| Priority | `heuristic_rule_basis` | `revision_class` | Evidence |
|---:|---|---|---|
| 1 | `form_amendment_suffix` | `big_r_amended` | The revised periodic filing is a `/A` form. |
| 2 | `prior_or_same_day_item_402` | `big_r_amended` | The same issuer filed an Item 4.02 on the revision date or in the preceding 90 days. |
| 3 | `split_ratio_heuristic` | `split_adjusted_per_share` | The per-share ratio matches a common split multiplier within rounding tolerance. |
| 4 | `unamended_comparative_change` | `little_r_silent` | The routine comparative changed and none of the preceding rules matched. |

## Querying the data

DuckDB can query the Hugging Face Parquet remotely without pre-downloading the full file. The `hf://` path requires network access and the `httpfs` extension. This query counts fact rows, revised filings and issuers separately. [DuckDB Hugging Face support](https://duckdb.org/docs/current/core_extensions/httpfs/hugging_face)

```sql
INSTALL httpfs;
LOAD httpfs;

SELECT revision_type,
       count(*) AS fact_rows,
       count(DISTINCT revised_accession) AS revised_filings,
       count(DISTINCT cik) AS issuers
FROM 'hf://datasets/automorphic-research/us-accounting-revisions-pit/xbrl_silent_revisions.parquet'
GROUP BY revision_type
ORDER BY revision_type;
```

For an offline query, replace the `FROM` path with a local Parquet file. The checked-in `datasets/xbrl_silent_revisions.parquet` contains the 10-issuer benchmark. A downloaded copy of the full snapshot supports the same query.

## Verifying and rebuilding

The tracked benchmark was fetched live from SEC EDGAR. Its 738 fact rows, 56 flag records and 10 issuer summaries retain the published schema. The checkout contains the derived tables and hashes. Reproducing the original extraction requires its source inputs. A fresh live pull produces a new snapshot and may yield different counts.

```bash
pip install -e '.[dev]'
automorphic-revisions verify-manifest datasets/manifest.json

# Fetch a new 10-issuer sample into a separate directory (requires SEC access).
automorphic-revisions build-sample --out-dir datasets_rebuilt

# Build from supplied SEC bulk archives, including historical submission shards.
automorphic-revisions build-bulk \
  --companyfacts-zip /path/to/companyfacts.zip \
  --submissions-zip /path/to/submissions.zip \
  --out-dir datasets_full
```

The live sample reads the primary submissions response for each requested CIK. Use the bulk path for archived submissions. A historical feature table requires an explicit as-of cutoff, records available by that cutoff, and period and timestamp validation. The scorecard summarizes the entire supplied build window.

## Source and licenses

SEC EDGAR is the official public regulatory source. The tables contain extracted numerical facts and filing metadata. Issuers author their filings and may include third-party material. Public access through EDGAR does not place those filings in the public domain. Automorphic Research licenses its curated compilation and original documentation under CC BY 4.0, to the extent it holds rights in them. The Python code is MIT licensed. [Data license](DATA_LICENSE) · [Code license](LICENSE)

Automorphic Research publishes this project for quantitative engineering, data auditing and academic research. Maintained by [`alex10change`](https://github.com/alex10change) (Founder, Automorphic Research · `automorphic.ops@gmail.com`). Open to quantitative research exchange with institutions and independent researchers. Its screens do not constitute investment advice, a securities recommendation or an accounting allegation. [Automorphic Research](https://automorphic-research.github.io) · [GitHub organization](https://github.com/automorphic-research) · [Companion PIT auditor](https://github.com/automorphic-research/pit-spine-us)
