"""Reproduce two revision baselines on synthetic diluted EPS, without a network."""

import sys
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from automorphic_revisions import extract_revisions_from_companyfacts  # noqa: E402


def replay(with_notice=False):
    observations = [
        dict(
            start="2022-01-01",
            end="2022-12-31",
            val=value,
            accn=f"0001234567-2{i}-000010",
            form="10-K",
            filed=f"202{i}-02-20",
        )
        for i, value in enumerate((1.0, 1.3, 1.0), 3)
    ]
    eps = {"units": {"USD/shares": observations}}
    facts = {"cik": 1234567, "facts": {"us-gaap": {"EarningsPerShareDiluted": eps}}}
    recent = {
        "accessionNumber": ["0001234567-25-000011"],
        "form": ["8-K"],
        "filingDate": ["2025-02-21"],
        "items": ["4.02"],
    }
    submission = {"cik": "0001234567", "filings": {"recent": recent if with_notice else {}}}
    return extract_revisions_from_companyfacts(facts, submission)


def main():
    for line in (HERE / "requirements.txt").read_text().splitlines():
        name, pin = line.split("==")
        if version(name) != pin:
            raise RuntimeError(f"Expected {line}")
    fields = ("revised_value", "delta_abs", "delta_pct", "delta_vs_prev_abs", "delta_vs_prev_pct")
    rows = replay()
    values = [tuple(row[k] for k in fields) for row in rows]
    if values != [(1.3, 0.3, 0.3, 0.3, 0.3), (1.0, 0.0, 0.0, -0.3, -0.230769)]:
        raise ValueError(values)
    # A later notice belongs only to this counterfactual audit, never to the replay.
    audit = replay(with_notice=True)
    future = "retrospective_future_402_days"
    if [row[future] for row in audit] != [None, 1] or any(row[future] is not None for row in rows):
        raise ValueError("Unexpected notice window")
    if any(row["revision_class"] != "little_r_silent" for row in rows):
        raise ValueError("Unexpected classification")
    for before, after in zip(rows, audit, strict=True):
        if {k: v for k, v in before.items() if k != future} != {k: v for k, v in after.items() if k != future}:
            raise ValueError("Future evidence changed a historical field")
    print(*fields)
    for row in values:
        print(*row)
    print("Future notice isolated. Both labels remain little_r_silent.")


if __name__ == "__main__":
    main()
