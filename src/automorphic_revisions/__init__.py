"""Automorphic Revisions: Open-source US SEC XBRL silent revision & red-flag ledger."""

from automorphic_revisions.manifest import verify_manifest, write_manifest
from automorphic_revisions.parser import (
    classify_us_market_session,
    detect_split_ratio,
    extract_red_flags_from_submission,
    extract_revisions_from_companyfacts,
)
from automorphic_revisions.scorecard import build_issuer_scorecard

__version__ = "0.1.0"

__all__ = [
    "build_issuer_scorecard",
    "classify_us_market_session",
    "detect_split_ratio",
    "extract_red_flags_from_submission",
    "extract_revisions_from_companyfacts",
    "verify_manifest",
    "write_manifest",
    "__version__",
]
