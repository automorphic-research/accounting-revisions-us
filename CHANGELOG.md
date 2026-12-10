# Changelog

## v0.1.0-preview

Package version `0.1.0` introduces a heuristic SEC XBRL comparative-change and filing red-flag ledger. The published snapshot is not yet PIT-ready for direct backtest ingestion.

### Published data, 2026-12-09

- The SEC bulk snapshot contains 270,764 comparative fact rows and 143,990 filing flags. Its full-window scorecard covers 15,854 filtered CIKs with at least one matching record.
- The tracked 10-issuer benchmark contains 738 comparative rows and 56 flag records in CSV and Parquet. Its manifest identifies the artifacts by SHA-256. The raw SEC inputs are needed for a new extraction.

### Parser and audit corrections, 2026-12-10

- New builds assign the amendment bucket using the revised form or a prior/same-day Item 4.02 within 90 days. Both take precedence over an EPS split-ratio match. Rows carry the deterministic rule, the date the label became known, and a separate retrospective distance to a future notice.
- Changes qualify against the first or immediately preceding value. Both signed deltas and both directions are available, including for returns to the original value.
- The bulk builder reads historical submissions shards for each CIK. The full-window scorecard uses the standard median for even observation counts.
- The existing benchmark and Hugging Face tables predate these fixes. The audit documents future-notice matches, timestamp and period anomalies, and GE as a discontinued-operations negative control. [Snapshot audit](reports/001-silent-revision-iceberg/report.md)
