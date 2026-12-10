"""CLI entry point for Automorphic Revisions."""

from __future__ import annotations

import argparse
import json
import sys

from automorphic_revisions.builder import (
    BENCHMARK_CIKS,
    DEFAULT_USER_AGENT,
    build_from_bulk_zips,
    build_from_ciks,
)
from automorphic_revisions.manifest import verify_manifest


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="automorphic-revisions",
        description="v0.1.0-preview heuristic SEC XBRL comparative-change and filing red-flag ledger.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    p_sample = sub.add_parser(
        "build-sample",
        help="Build live clean-room benchmark revision & red-flag ledger from data.sec.gov.",
    )
    p_sample.add_argument("--out-dir", default="datasets")
    p_sample.add_argument(
        "--ciks",
        nargs="+",
        default=list(BENCHMARK_CIKS),
        help="SEC CIKs to fetch (default: 10 curated benchmark US issuers).",
    )
    p_sample.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    p_sample.add_argument("--delay-seconds", type=float, default=0.2)

    p_bulk = sub.add_parser(
        "build-bulk",
        help="Build a ledger of matching CIKs from SEC companyfacts.zip and submissions.zip.",
    )
    p_bulk.add_argument("--companyfacts-zip", required=True)
    p_bulk.add_argument("--submissions-zip", required=True)
    p_bulk.add_argument("--out-dir", default="datasets_full")
    p_bulk.add_argument("--max-ciks", type=int, default=None)
    p_bulk.add_argument("--write-csv", action="store_true")

    p_ver = sub.add_parser("verify-manifest", help="Verify SHA-256 integrity of a manifest.json.")
    p_ver.add_argument("manifest", nargs="?", default="datasets/manifest.json")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build-sample":
        res = build_from_ciks(
            args.ciks,
            args.out_dir,
            user_agent=args.user_agent,
            delay_seconds=args.delay_seconds,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "build-bulk":
        res = build_from_bulk_zips(
            args.companyfacts_zip,
            args.submissions_zip,
            args.out_dir,
            max_ciks=args.max_ciks,
            write_csv=args.write_csv,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "verify-manifest":
        verify_manifest(args.manifest)
        print(f"OK: SHA-256 verified for {args.manifest}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
