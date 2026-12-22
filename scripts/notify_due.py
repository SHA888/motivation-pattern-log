"""Find open predictions whose full evaluation window has closed.

A window "YYYY-Qa through YYYY-Qb" is inclusive: it ends on the last day of its
final quarter. A prediction becomes eligible for retrospective review only in a
month strictly after that final month (e.g. a 2026-Q4 window first in 2027-01).
Eligibility is not scoring.

Outputs a markdown checklist to stdout. Exits 0 with empty output if
no predictions are due — the caller (monthly-due.yml) checks for empty
output before opening an issue.

Usage:
    uv run notify_due.py --predictions-dir ../predictions --month 2026-05
"""

import argparse
import re
import sys
from pathlib import Path

# ASCII digits only: in str patterns \d also matches other Unicode decimal digits.
WINDOW_RE = re.compile(r"([0-9]{4})-Q([1-4]) through ([0-9]{4})-Q([1-4])")
MONTH_RE = re.compile(r"([0-9]{4})-([0-9]{2})")
WINDOW_FIELD_RE = re.compile(r"^-\s+\*\*Predicted window:\*\*\s+(.+)$", re.MULTILINE)
STATUS_FIELD_RE = re.compile(r"^-\s+\*\*Status:\*\*\s+(\w+)$", re.MULTILINE)

# Last month of each quarter
QUARTER_END_MONTH = {1: 3, 2: 6, 3: 9, 4: 12}


def parse_month(value: str) -> tuple[int, int]:
    """Parse a canonical YYYY-MM evaluation month (year 1-9999, month 01-12)."""
    m = MONTH_RE.fullmatch(value)
    if m:
        year, month = int(m.group(1)), int(m.group(2))
        if 1 <= year <= 9999 and 1 <= month <= 12:
            return year, month
    raise argparse.ArgumentTypeError(f"expected YYYY-MM with month 01-12, got {value!r}")


def parse_prediction(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    window_m = WINDOW_FIELD_RE.search(text)
    status_m = STATUS_FIELD_RE.search(text)
    return {
        "file": path.name,
        "window": window_m.group(1).strip() if window_m else "",
        "status": status_m.group(1).strip() if status_m else "",
    }


def window_end_quarter(window_str: str) -> tuple[int, int] | None:
    """Return (end_year, end_quarter) for a canonical, ordered window, or None.

    The whole string must be "YYYY-Qn through YYYY-Qn" with years 1-9999 and the
    start quarter no later than the end quarter. Anything else is not eligible.
    """
    m = WINDOW_RE.fullmatch(window_str)
    if not m:
        return None
    start = (int(m.group(1)), int(m.group(2)))
    end = (int(m.group(3)), int(m.group(4)))
    if start[0] < 1 or end[0] < 1 or start > end:
        return None
    return end


def window_closed(end: tuple[int, int], current: tuple[int, int]) -> bool:
    """True once `current` (year, month) is strictly after the window's final month."""
    end_year, end_quarter = end
    return current > (end_year, QUARTER_END_MONTH[end_quarter])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions-dir", type=Path, required=True)
    parser.add_argument(
        "--month", required=True, type=parse_month, help="Evaluation month as YYYY-MM (UTC)"
    )
    args = parser.parse_args()
    current_year, current_month = args.month
    month_label = f"{current_year:04d}-{current_month:02d}"

    due: list[dict] = []
    for pred_file in sorted(args.predictions_dir.glob("PREDICTION-*.md")):
        p = parse_prediction(pred_file)
        if p["status"] != "open":
            continue
        end = window_end_quarter(p["window"])
        if end is None:
            continue
        if window_closed(end, (current_year, current_month)):
            due.append(p)

    if not due:
        sys.exit(0)

    print(f"## Predictions due for retrospective scoring — {month_label}")
    print()
    print(
        "Each open prediction below is eligible for retrospective review because its "
        "full evaluation window has closed. This checklist identifies eligibility only; it "
        "is not a scoring result and does not by itself authorize any change to a frozen "
        "prediction record."
    )
    print()
    for p in due:
        pred_id = p["file"].replace(".md", "")
        print(f"- [ ] [{pred_id}](predictions/{p['file']}) — window: {p['window']}")
    print()
    print(
        "_Scoring may be performed by the repository author or by an automated agent "
        "(framework v1.0.0). Whoever scores: the scoring addendum is bound by the "
        "frozen falsifier and predicted shape, not by narrative judgement. "
        "See `ARCHITECTURE.md` §6._"
    )


if __name__ == "__main__":
    main()
