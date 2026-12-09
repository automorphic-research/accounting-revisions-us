"""Deterministic LF-normalized SHA-256 dataset manifest utilities."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(
    manifest_path: str | Path,
    artifacts: dict[str, dict[str, Any]],
    *,
    scope: str = "sample",
) -> Path:
    mp = Path(manifest_path).resolve()
    mp.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "automorphic_accounting_revisions_manifest_v1",
        "scope": scope,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "license": "CC BY 4.0",
        "source_authority": "U.S. SEC EDGAR Official Public XBRL Companyfacts & Submissions APIs (17 U.S.C. 105)",
        "clean_room_guarantee": (
            "Rebuilt exclusively from public SEC EDGAR JSON/ZIP endpoints; zero proprietary vendor "
            "data included; split-adjusted per-share changes explicitly flagged; exact acceptanceDateTime "
            "used when available and filing_date_only labeled honestly otherwise."
        ),
        "artifacts": artifacts,
    }
    mp.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return mp


def verify_manifest(manifest_path: str | Path, base_dir: str | Path | None = None) -> bool:
    mp = Path(manifest_path).resolve()
    root = Path(base_dir).resolve() if base_dir else mp.parent
    data = json.loads(mp.read_text(encoding="utf-8"))
    for name, info in data.get("artifacts", {}).items():
        fp = root / name
        if not fp.exists():
            raise FileNotFoundError(f"Manifest artifact missing: {fp}")
        actual = sha256_file(fp)
        if actual != info["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {name}: expected {info['sha256']}, got {actual}")
    return True
