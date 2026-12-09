# `automorphic-revisions` (`accounting-revisions-us`)

[![CI](https://github.com/automorphic-research/accounting-revisions-us/actions/workflows/ci.yml/badge.svg)](https://github.com/automorphic-research/accounting-revisions-us/actions/workflows/ci.yml)
[![Hugging Face Dataset](https://img.shields.io/badge/Hugging%20Face-us--accounting--revisions--pit-ffd21e?logo=huggingface&logoColor=000)](https://huggingface.co/datasets/automorphic-research/us-accounting-revisions-pit)
[![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776ab)](https://github.com/automorphic-research/accounting-revisions-us/blob/main/pyproject.toml)
[![Code License: MIT](https://img.shields.io/badge/code-MIT-2ea043)](./LICENSE)
[![Data License: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-0969da)](./DATA_LICENSE)

**Open-source point-in-time U.S. SEC XBRL silent financial revision ("Little-r" vs. "Big-R") and accounting red-flag ledger across 15,854 U.S. issuers — rebuilt 100% from public-domain SEC EDGAR APIs (`17 U.S.C. § 105`).**

> Built by **[Automorphic Research](https://automorphic-research.github.io)** (得一研究) · [GitHub Org](https://github.com/automorphic-research) · [Companion PIT Auditor (`pit-spine-us`)](https://github.com/automorphic-research/pit-spine-us)  
> **Code License**: `MIT` · **Public-Domain-Derived Datasets & Reports**: `CC BY 4.0`

---

## Full-Universe Empirical Snapshot (15,854 U.S. SEC Registrants · Zero Survivorship Bias)

Built end-to-end from official SEC bulk archives (`companyfacts.zip` + `submissions.zip`) into **17.7 MB** of zstd-compressed Parquet hosted on Hugging Face ([Report #002](./reports/001-silent-revision-iceberg/report.md)):

| Dataset Table (Hugging Face Parquet) | Rows | Compressed Size | Key Empirical Finding |
|---|---:|---:|---|
| **`xbrl_silent_revisions.parquet`** | **270,764** | `12.9 MB` | **82.8% (213,796)** of non-split revisions are unannounced **"Little-r" silent revisions** (vs. **44,543** Big-R amended); **60.85%** revise prior numbers **downward**; median hidden lag = **365.0 days** |
| **`accounting_red_flags.parquet`** | **143,990** | `4.2 MB` | **74,332** `NT 10-K/Q/20-F` late filings · **22,272** `8-K 4.01` auditor changes · **21,984** `8-K 3.01` delisting notices · **14,164** `Form 25/25-NSE` · **6,203** `8-K 4.02` non-reliance restatements |
| **`issuer_revision_scorecard.parquet`** | **15,854** | `569 KB` | Issuer-level silent revision frequency, downward ratio, worst net-income markdown, median lag, and red-flag counts (including delisted & bankrupt issuers) |

---

## Query All 15,854 U.S. Issuers Instantly with DuckDB (Zero Download)

```sql
SELECT cik, ticker, entity_name,
       little_r_silent_count, big_r_amended_count,
       downward_non_split_count, item_402_count,
       auditor_change_401_count, late_filing_nt_count
FROM 'hf://datasets/automorphic-research/us-accounting-revisions-pit/issuer_revision_scorecard.parquet'
WHERE item_402_count >= 2
ORDER BY big_r_amended_count DESC
LIMIT 15;
```

Or inspect silent downward net-income revisions with exact SEC filing URLs and `available_at` timestamps:

```sql
SELECT ticker, entity_name, period_end,
       first_filed_date, revised_filed_date, lag_days,
       first_value, revised_value, round(delta_pct * 100, 2) AS delta_pct_100,
       revised_sec_url
FROM 'hf://datasets/automorphic-research/us-accounting-revisions-pit/xbrl_silent_revisions.parquet'
WHERE revision_type = 'little_r_silent'
  AND canonical_metric = 'net_income'
  AND is_downward_revision = TRUE
ORDER BY delta_abs ASC
LIMIT 20;
```

---

## Honest Accounting & Engineering Boundaries

- **Same-Tag Strictness**: Revisions are computed strictly within the exact `(raw_xbrl_tag, unit, period_start, period_end)` key so accounting-standard tag transitions (e.g., ASC 606) never produce spurious differences.
- **Split-Adjustment Guard**: Per-share changes matching standard forward/reverse split multipliers (including 2-decimal EPS rounding tolerance for reverse splits like GE 1-for-8) are isolated into `split_adjusted_per_share` (**12,425** rows isolated) rather than misclassified as accounting revisions.
- **Discontinued Operations & Spin-Offs ≠ Fraud**: Major corporate spin-offs (e.g., GE, Danaher) legitimately reclassify prior comparative continuing-operations lines inside routine `10-K`/`10-Q` filings under ASC 205-20. Always combine `little_r_silent` with spin-off context and discrete red flags (`Item 4.02`, `Item 4.01`, `NT 10-K/Q`).
- **Honest Timestamps**: Records `available_at_precision` (`acceptance_datetime_plus_lag` with a 5-minute EDGAR dissemination buffer vs. `filing_date_only`); intraday times are never fabricated when SEC metadata omits `acceptanceDateTime`.

---

## Local CLI & Cloud Reproducibility

```bash
pip install "git+https://github.com/automorphic-research/accounting-revisions-us.git"

# Rebuild the 10-issuer live SEC EDGAR benchmark locally in ~20 seconds
automorphic-revisions build-sample --out-dir datasets

# Verify LF-normalized SHA-256 manifest
automorphic-revisions verify-manifest datasets/manifest.json

# Stream full U.S. universe (15,854 issuers) from official SEC bulk archives (Kaggle/Cloud ready)
automorphic-revisions build-bulk \
  --companyfacts-zip /path/to/companyfacts.zip \
  --submissions-zip /path/to/submissions.zip \
  --out-dir datasets_full
```

---

## Governance & Disclaimer

Published by **Automorphic Research (得一研究)** strictly for open-source quantitative engineering, reproducible data auditing, and academic research. Nothing in this repository or dataset constitutes investment advice, a securities recommendation, an accounting allegation, or a solicitation to manage assets in Hong Kong or any other jurisdiction.
