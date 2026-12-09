# Changelog

## [0.1.0] - 2026-12-09

### Added
- Core SEC XBRL bi-temporal revision engine (`extract_revisions_from_companyfacts`) distinguishing `little_r_silent`, `big_r_amended`, and `split_adjusted_per_share` (including small-EPS 2-decimal rounding slack for reverse splits).
- SEC accounting & distress red-flag extractor (`8-K` Items `4.02`, `4.01`, `3.01`, `1.03`, `2.04`, `NT 10-K/Q/20-F`, `Form 25/25-NSE`) with U.S. Eastern session classification.
- Issuer-level integrity scorecard (`issuer_revision_scorecard.parquet`) and LF SHA-256 manifest verification.
- Dual-mode clean-room builder (`build-sample` live API + `build-bulk` streaming SEC bulk ZIPs) plus zero-local-VPN Kaggle cloud script (`kaggle/run_full_us_build.py`).
- Live-verified 10-issuer U.S. benchmark dataset (`SMCI`, `ADM`, `M`, `GE`, `AAPL`, `MSFT`, `WMT`, `TSLA`, `NVDA`, `GOOGL`).
