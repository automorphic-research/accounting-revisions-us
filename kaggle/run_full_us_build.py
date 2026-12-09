"""Cloud-native full-universe US SEC XBRL silent revision builder for Kaggle/Colab.

Downloads official SEC public bulk archives (~2.3 GB total) directly into `/kaggle/temp/`
(zero local VPN traffic, automatically discarded after run), streams all 10,000+ US
issuers with bounded memory, and writes lean zstd-compressed Parquet tables + SHA-256
manifest to `/kaggle/working/out/`.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

from automorphic_revisions.builder import DEFAULT_USER_AGENT, build_from_bulk_zips

COMPANYFACTS_ZIP_URL = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
SUBMISSIONS_ZIP_URL = "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"


def _download_stream(url: str, dest: Path, user_agent: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    t0 = time.time()
    total = 0
    with urllib.request.urlopen(req, timeout=300) as resp, dest.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
            total += len(chunk)
    print(f"Downloaded {dest.name}: {total / 1e6:.1f} MB in {time.time() - t0:.1f}s")


def main() -> None:
    temp_dir = Path(os.environ.get("AUTOMORPHIC_TEMP_DIR", "/kaggle/temp/sec_bulk"))
    out_dir = Path(os.environ.get("AUTOMORPHIC_OUT_DIR", "/kaggle/working/us_accounting_revisions"))
    user_agent = os.environ.get("SEC_USER_AGENT", DEFAULT_USER_AGENT)

    cf_zip = temp_dir / "companyfacts.zip"
    sub_zip = temp_dir / "submissions.zip"

    if not cf_zip.exists():
        _download_stream(COMPANYFACTS_ZIP_URL, cf_zip, user_agent)
    if not sub_zip.exists():
        _download_stream(SUBMISSIONS_ZIP_URL, sub_zip, user_agent)

    t0 = time.time()
    summary = build_from_bulk_zips(cf_zip, sub_zip, out_dir, write_csv=False)
    print(f"Full US build completed in {time.time() - t0:.1f}s")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
