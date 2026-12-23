"""Offline regression tests for scripts/notify_due.py (MPL-R02-3, matrix D01-D10).

A prediction becomes eligible for retrospective review only after its whole
inclusive evaluation window has ended: the month after the final month of its
end quarter. Eligibility is not scoring. All fixtures are synthetic, live in
temporary directories, and every month is passed explicitly (no clock lookup).
"""

import tempfile
import unittest
from pathlib import Path

from _helpers import run_cli, write_prediction

CLI = "notify_due.py"
HEADING = "## Predictions due for retrospective scoring — "

# (end quarter label, the three months of that quarter, first eligible month)
QUARTER_CASES = [
    ("2026-Q1", ["2026-01", "2026-02", "2026-03"], "2026-04"),
    ("2026-Q2", ["2026-04", "2026-05", "2026-06"], "2026-07"),
    ("2026-Q3", ["2026-07", "2026-08", "2026-09"], "2026-10"),
    ("2026-Q4", ["2026-10", "2026-11", "2026-12"], "2027-01"),
]


class NotifyDueCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def add(self, seq: int, window: str, status: str = "open", **kwargs: object) -> str:
        stem = f"PREDICTION-20260101-{seq:04d}"
        fields = {"Predicted window": window, "Status": status}
        write_prediction(self.dir, stem, fields=fields, **kwargs)  # type: ignore[arg-type]
        return stem

    def due(self, month: str) -> tuple[str, int]:
        result = run_cli(CLI, "--predictions-dir", str(self.dir), "--month", month)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout, result.returncode

    def assert_not_due(self, month: str) -> None:
        stdout, _ = self.due(month)
        self.assertEqual(stdout, "", f"unexpected reminder output for {month}")

    def assert_due_ids(self, month: str, expected: list[tuple[str, str]]) -> str:
        stdout, _ = self.due(month)
        self.assertTrue(stdout.startswith(f"{HEADING}{month}\n"), stdout)
        listed = [line for line in stdout.splitlines() if line.startswith("- [ ] ")]
        self.assertEqual(
            listed,
            [f"- [ ] [{stem}](predictions/{stem}.md) — window: {win}" for stem, win in expected],
        )
        return stdout


class TestPrematureReminderRegression(NotifyDueCase):
    """D01: the baseline flagged a Q4 window during October-December."""

    def test_d01_q4_window_not_due_during_final_quarter(self) -> None:
        self.add(1, "2026-Q2 through 2026-Q4")
        for month in ("2026-10", "2026-11", "2026-12"):
            with self.subTest(month=month):
                self.assert_not_due(month)


class TestQuarterBoundaries(NotifyDueCase):
    """D02/D03: no reminder in any month of the end quarter; due the month after."""

    def test_d02_no_reminder_in_any_month_of_end_quarter(self) -> None:
        for end, months, _ in QUARTER_CASES:
            for month in months:
                with self.subTest(end=end, month=month):
                    self._tmp.cleanup()
                    self._tmp = tempfile.TemporaryDirectory()
                    self.dir = Path(self._tmp.name)
                    self.add(1, f"2026-Q1 through {end}")
                    self.assert_not_due(month)

    def test_d03_due_exactly_once_in_first_following_month(self) -> None:
        for end, _, first in QUARTER_CASES:
            with self.subTest(end=end, month=first):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self._tmp.name)
                window = f"2026-Q1 through {end}"
                stem = self.add(1, window)
                stdout = self.assert_due_ids(first, [(stem, window)])
                self.assertEqual(stdout.count(stem), 2)  # link text + link target


class TestYearRollover(NotifyDueCase):
    """D04: Q4 rolls over to January; future-year windows are never early."""

    def test_d04_december_not_due_january_due(self) -> None:
        window = "2026-Q3 through 2026-Q4"
        stem = self.add(1, window)
        self.assert_not_due("2026-12")
        self.assert_due_ids("2027-01", [(stem, window)])

    def test_d04_future_year_window_not_due_early(self) -> None:
        window = "2027-Q1 through 2027-Q4"
        stem = self.add(1, window)
        for month in ("2026-12", "2027-01", "2027-06", "2027-10", "2027-12"):
            with self.subTest(month=month):
                self.assert_not_due(month)
        self.assert_due_ids("2028-01", [(stem, window)])


class TestOverdueRemainsEligible(NotifyDueCase):
    """D05: an open prediction stays eligible in later months (intentional repeat)."""

    def test_d05_still_eligible_months_and_years_later(self) -> None:
        window = "2026-Q1 through 2026-Q2"
        stem = self.add(1, window)
        for month in ("2026-07", "2026-08", "2026-12", "2027-01", "2028-05"):
            with self.subTest(month=month):
                self.assert_due_ids(month, [(stem, window)])


class TestNonOpenStatus(NotifyDueCase):
    """D06: only `open` predictions are eligible."""

    def test_d06_non_open_or_missing_status_never_due(self) -> None:
        window = "2025-Q1 through 2025-Q2"
        cases = {
            "confirmed": {},
            "failed": {},
            "ambiguous": {},
            "withdrawn": {},
            "pending": {},
            "OPEN": {},
            "missing": {"omit_fields": ("Status",)},
        }
        for status, kwargs in cases.items():
            with self.subTest(status=status):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self._tmp.name)
                self.add(1, window, status=status, **kwargs)
                self.assert_not_due("2027-01")


class TestMalformedWindow(NotifyDueCase):
    """D07: malformed, reversed or out-of-range windows are skipped, inputs untouched."""

    def test_d07_invalid_windows_not_eligible_and_unchanged(self) -> None:
        windows = {
            "single-quarter": "2025-Q4",
            "trailing-junk": "2025-Q1 through 2025-Q4 (revised)",
            "leading-junk": "approx 2025-Q1 through 2025-Q4",
            "reversed-quarter": "2025-Q4 through 2025-Q1",
            "reversed-year": "2026-Q1 through 2025-Q4",
            "quarter-zero": "2025-Q0 through 2025-Q4",
            "quarter-five": "2025-Q1 through 2025-Q5",
            "year-zero": "0000-Q1 through 0000-Q2",
            "wrong-separator": "2025-Q1 to 2025-Q4",
        }
        for label, window in windows.items():
            with self.subTest(case=label):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self._tmp.name)
                self.add(1, window)
                before = {p.name: p.read_bytes() for p in self.dir.iterdir()}
                self.assert_not_due("2030-01")
                after = {p.name: p.read_bytes() for p in self.dir.iterdir()}
                self.assertEqual(before, after)

    def test_d07_missing_window_not_eligible(self) -> None:
        self.add(1, "unused", omit_fields=("Predicted window",))
        self.assert_not_due("2030-01")


class TestInvalidMonth(NotifyDueCase):
    """D08: malformed --month values are rejected before any eligibility output."""

    def test_d08_invalid_month_rejected(self) -> None:
        self.add(1, "2025-Q1 through 2025-Q2")
        for month in (
            "2026-00",
            "2026-13",
            "2026-1",
            "2026/10",
            "abcd-ef",
            "0000-05",
            "2026-10x",
            "2026-10-01",
            " 2026-10",
            "",
        ):
            with self.subTest(month=month):
                result = run_cli(CLI, "--predictions-dir", str(self.dir), "--month", month)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("--month", result.stderr)

    def test_d08_boundary_months_accepted(self) -> None:
        self.add(1, "2025-Q1 through 2025-Q2")
        for month in ("0001-01", "2026-01", "2026-12", "9999-12"):
            with self.subTest(month=month):
                result = run_cli(CLI, "--predictions-dir", str(self.dir), "--month", month)
                self.assertEqual(result.returncode, 0, result.stderr)


# Non-ASCII Unicode decimal digits (category Nd) that Python's str-pattern \d
# and int() both accept. Built from code points to keep this source ASCII-only.
def _digit_table(zero: int) -> dict[int, int]:
    return str.maketrans("0123456789", "".join(chr(zero + i) for i in range(10)))


FULLWIDTH = _digit_table(0xFF10)
ARABIC_INDIC = _digit_table(0x0660)
DEVANAGARI = _digit_table(0x0966)


class TestNonAsciiDigits(NotifyDueCase):
    """REV-001: canonical dates must use ASCII digits 0-9 only."""

    def test_rev001_non_ascii_month_rejected(self) -> None:
        self.add(1, "2025-Q1 through 2025-Q2")
        for label, table in (
            ("fullwidth", FULLWIDTH),
            ("arabic-indic", ARABIC_INDIC),
            ("devanagari", DEVANAGARI),
        ):
            for month in ("2026-10".translate(table), "2026-1" + "0".translate(table)):
                with self.subTest(digits=label, month=month):
                    result = run_cli(CLI, "--predictions-dir", str(self.dir), "--month", month)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("--month", result.stderr)

    def test_rev001_non_ascii_window_not_eligible(self) -> None:
        ascii_window = "2025-Q1 through 2025-Q2"
        for label, table in (
            ("fullwidth", FULLWIDTH),
            ("arabic-indic", ARABIC_INDIC),
            ("devanagari", DEVANAGARI),
        ):
            for window in (
                ascii_window.translate(table),
                "2025-Q1 through " + "2025".translate(table) + "-Q2",
                "2025-Q1 through 2025-Q" + "2".translate(table),
            ):
                with self.subTest(digits=label, window=window):
                    self._tmp.cleanup()
                    self._tmp = tempfile.TemporaryDirectory()
                    self.dir = Path(self._tmp.name)
                    self.add(1, window)
                    self.assert_not_due("2030-01")

    def test_rev001_ascii_control_still_eligible(self) -> None:
        window = "2025-Q1 through 2025-Q2"
        stem = self.add(1, window)
        self.assert_due_ids("2030-01", [(stem, window)])


class TestMixedDirectory(NotifyDueCase):
    """D09: only eligible open records, each once, in sorted filename order."""

    def test_d09_mixed_directory(self) -> None:
        due_late = self.add(7, "2026-Q2 through 2026-Q4")
        self.add(5, "2026-Q4 through 2027-Q1")  # not yet due
        self.add(9, "2028-Q1 through 2028-Q2")  # future
        self.add(3, "2026-Q1 through 2026-Q2", status="confirmed")  # non-open
        due_early = self.add(2, "2026-Q1 through 2026-Q3")
        (self.dir / "TEMPLATE.md").write_text("# template\n", encoding="utf-8")
        (self.dir / "notes.md").write_text("- **Status:** open\n", encoding="utf-8")

        stdout = self.assert_due_ids(
            "2027-01",
            [(due_early, "2026-Q1 through 2026-Q3"), (due_late, "2026-Q2 through 2026-Q4")],
        )
        self.assertIn("full evaluation window has closed", stdout)
        self.assertIn("ARCHITECTURE.md", stdout)
        self.assertIn("frozen falsifier and predicted shape", stdout)
        self.assertEqual(stdout, self.due("2027-01")[0], "output must be deterministic")


class TestNoEligibleRecords(NotifyDueCase):
    """D10: zero eligible records means exit 0 and exactly empty stdout."""

    def test_d10_empty_directory(self) -> None:
        self.assert_not_due("2027-01")

    def test_d10_template_only_directory(self) -> None:
        (self.dir / "TEMPLATE.md").write_text("# template\n", encoding="utf-8")
        self.assert_not_due("2027-01")

    def test_d10_only_not_yet_due_records(self) -> None:
        self.add(1, "2026-Q4 through 2027-Q2")
        self.assert_not_due("2027-06")


if __name__ == "__main__":
    unittest.main()
