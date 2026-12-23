"""Offline regression tests for audit_signal_archive.py (MPL-R02-5, S01-S11).

All fixtures are neutral and synthetic: signal arrays hold empty objects, the
Markdown files hold a fixed placeholder line, and dates are fixed literals. No
test reads the clock, the network, credentials, or real signal content, and no
test runs the collector or the digest/draft generators.
"""

import ast
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _helpers import REPO_ROOT, SCRIPTS_DIR, load_script_module, run_cli

aud = load_script_module("audit_signal_archive")

MD_TEXT = "synthetic placeholder digest\n"
SENTINEL_TEXT = "SENTINEL-ENTRY-TEXT-MUST-NOT-APPEAR"


def raw_record(label: str, **overrides) -> dict:
    """Neutral, internally consistent top-level record for `label`."""
    monday = aud.date.fromisocalendar(int(label[:4]), int(label[6:]), 1)
    record = {
        "fetched_at": f"{monday.isoformat()}T07:00:00+00:00",
        "week": label,
        "sources_scanned": 3,
        "total_fetched": 4,
        "new_signals": 2,
        "signals": [{}, {}],
    }
    record.update(overrides)
    return record


def _fullwidth(digits: str) -> str:
    return "".join(chr(0xFF10 + int(c)) for c in digits)


def _snapshot(root: Path) -> dict[str, bytes | str | None]:
    snap: dict[str, bytes | str | None] = {}
    for p in sorted(root.rglob("*")):
        rel = str(p.relative_to(root))
        if p.is_symlink():
            snap[rel] = "symlink:" + os.readlink(p)
        elif p.is_file():
            snap[rel] = p.read_bytes()
        else:
            snap[rel] = None
    return snap


class AuditCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        # Resolved, so a platform temp dir under a symlinked ancestor stays valid.
        self.root = Path(self._tmp.name).resolve()
        self.archive = self.root / "archive"
        self.archive.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_raw(self, label: str, record: object | None = None, *, text: str | None = None):
        path = self.archive / f"{label}-raw.json"
        if text is None:
            text = json.dumps(raw_record(label) if record is None else record)
        path.write_text(text, encoding="utf-8")
        return path

    def write_md(self, label: str, text: str = MD_TEXT) -> Path:
        path = self.archive / f"{label}.md"
        path.write_text(text, encoding="utf-8")
        return path

    def write_pair(self, *labels: str) -> None:
        for label in labels:
            self.write_raw(label)
            self.write_md(label)

    def run_audit(self, start: str, end: str, archive: Path | str | None = None) -> dict:
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["--archive-dir", str(archive or self.archive), "--start", start, "--end", end]
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = aud.main(argv)
        self.assertEqual(code, 0, stderr.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        return json.loads(stdout.getvalue())

    def week(self, label: str) -> dict:
        report = self.run_audit(label, label)
        self.assertEqual(len(report["weeks"]), 1)
        return report["weeks"][0]

    def run_invocation_error(self, *argv: str) -> str:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = aud.main(list(argv))
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        return stderr.getvalue()


class TestLegacyAggregate(AuditCase):
    """S01: complete local pair; legacy aggregate exposed, coverage unknown."""

    def test_s01_complete_pair_metadata(self) -> None:
        record = raw_record("2026-W10", signals=[{"text": SENTINEL_TEXT}, {}])
        self.write_raw("2026-W10", record)
        self.write_md("2026-W10")
        week = self.week("2026-W10")
        self.assertEqual(week["pair_status"], "present")
        self.assertEqual(week["monday"], "2026-03-02")
        self.assertEqual(
            week["raw"], {"filename": "2026-W10-raw.json", "status": "valid", "reason": None}
        )
        self.assertEqual(
            week["markdown"], {"filename": "2026-W10.md", "status": "valid", "reason": None}
        )
        meta = week["metadata"]
        self.assertEqual(meta["status"], "consistent")
        self.assertEqual(meta["issues"], [])
        self.assertEqual(meta["reported_nonempty_sources"], 3)
        self.assertEqual(
            (meta["total_fetched"], meta["new_signals"], meta["signals_length"]), (4, 2, 2)
        )
        self.assertIs(meta["new_signals_matches_signals_length"], True)
        self.assertIs(meta["new_signals_within_total_fetched"], True)
        self.assertNotIn("sources_scanned", meta)

    def test_s01_coverage_and_attempts_unknown(self) -> None:
        self.write_pair("2026-W10")
        report = self.run_audit("2026-W10", "2026-W10")
        meta = report["weeks"][0]["metadata"]
        self.assertEqual(meta["source_coverage"], "unknown")
        for field in (
            "attempted_sources",
            "successful_empty_sources",
            "failed_sources",
            "configured_source_denominator",
        ):
            self.assertIsNone(meta[field], field)
        self.assertEqual(report["summary"]["source_coverage"], "unknown")
        self.assertEqual(
            report["archive_provenance"], "supplied directory; canonical status not asserted"
        )
        self.assertTrue(any("legacy sources_scanned" in item for item in report["limitations"]))

    def test_s01_no_event_content_emitted(self) -> None:
        record = raw_record(
            "2026-W10", signals=[{"title": SENTINEL_TEXT, "url": SENTINEL_TEXT}, {}]
        )
        self.write_raw("2026-W10", record)
        self.write_md("2026-W10", f"{SENTINEL_TEXT}\n")
        result = run_cli(
            "audit_signal_archive.py", "--archive-dir", str(self.archive),
            "--start", "2026-W10", "--end", "2026-W10",
        )  # fmt: skip
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SENTINEL_TEXT, result.stdout + result.stderr)
        self.assertNotIn('"signals":', result.stdout)


class TestGaps(AuditCase):
    """S02: every expected label appears with a distinct state; no fallback."""

    def test_s02_gap_raw_only_markdown_only(self) -> None:
        self.write_pair("2026-W10", "2026-W14")
        self.write_raw("2026-W11")
        self.write_md("2026-W12")
        self.write_pair("2026-W09", "2026-W15")  # outside the range; must not be used
        report = self.run_audit("2026-W10", "2026-W14")
        states = {w["label"]: w["pair_status"] for w in report["weeks"]}
        self.assertEqual(
            states,
            {
                "2026-W10": "present",
                "2026-W11": "raw_only",
                "2026-W12": "markdown_only",
                "2026-W13": "missing",
                "2026-W14": "present",
            },
        )
        week13 = report["weeks"][3]
        self.assertEqual(week13["raw"]["status"], "absent")
        self.assertEqual(week13["markdown"]["status"], "absent")
        self.assertEqual(week13["metadata"]["status"], "not_available")
        self.assertIsNone(week13["metadata"]["reported_nonempty_sources"])
        self.assertEqual(report["weeks"][2]["metadata"]["status"], "not_available")
        self.assertEqual(report["weeks"][1]["metadata"]["status"], "consistent")
        self.assertEqual(
            report["summary"]["pairs"],
            {"present": 2, "raw_only": 1, "markdown_only": 1, "missing": 1, "invalid": 0},
        )
        self.assertFalse(report["summary"]["all_expected_pairs_present"])
        self.assertNotIn("2026-W09", json.dumps(report))
        self.assertNotIn("2026-W15", json.dumps(report))

    def test_s02_never_lists_directory(self) -> None:
        self.write_pair("2026-W10")
        with (
            mock.patch.object(aud.os, "listdir", side_effect=AssertionError("listdir")),
            mock.patch.object(aud.os, "scandir", side_effect=AssertionError("scandir")),
        ):
            self.run_audit("2026-W10", "2026-W12")


class TestInvalidPaths(AuditCase):
    """S03: symlinks, directories, invalid UTF-8, unreadable and empty files."""

    def test_s03_symlinks_are_not_followed(self) -> None:
        target = self.root / "outside"
        target.mkdir()
        (target / "real-raw.json").write_text(json.dumps(raw_record("2026-W10")), encoding="utf-8")
        (target / "real.md").write_text(MD_TEXT, encoding="utf-8")
        (self.archive / "2026-W10-raw.json").symlink_to(target / "real-raw.json")
        (self.archive / "2026-W10.md").symlink_to(target / "real.md")
        (self.archive / "2026-W11-raw.json").symlink_to(self.root / "dangling")
        week10, week11 = self.run_audit("2026-W10", "2026-W11")["weeks"]
        self.assertEqual(
            week10["raw"],
            {"filename": "2026-W10-raw.json", "status": "invalid", "reason": "symlink"},
        )
        self.assertEqual(week10["markdown"]["reason"], "symlink")
        self.assertEqual(week10["pair_status"], "invalid")
        self.assertEqual(week10["metadata"]["status"], "not_available")
        self.assertEqual(week11["raw"]["reason"], "symlink")

    def test_s03_open_uses_nofollow(self) -> None:
        self.write_pair("2026-W10")
        seen = []
        real_open = os.open

        def recording_open(path, flags, *args, **kwargs):
            seen.append(flags)
            return real_open(path, flags, *args, **kwargs)

        with mock.patch.object(aud.os, "open", side_effect=recording_open):
            self.run_audit("2026-W10", "2026-W10")
        self.assertEqual(len(seen), 2)
        for flags in seen:
            self.assertEqual(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC), 0)
            self.assertTrue(flags & os.O_NOFOLLOW)

    def test_s03_directory_invalid_utf8_empty(self) -> None:
        (self.archive / "2026-W10-raw.json").mkdir()
        (self.archive / "2026-W10.md").write_bytes(b"\xff\xfe synthetic")
        self.write_raw("2026-W11", text="")
        self.write_md("2026-W11", " \n\t\n")
        week10, week11 = self.run_audit("2026-W10", "2026-W11")["weeks"]
        self.assertEqual(
            (week10["raw"]["status"], week10["raw"]["reason"]), ("invalid", "not_regular_file")
        )
        self.assertEqual(
            (week10["markdown"]["status"], week10["markdown"]["reason"]),
            ("invalid", "invalid_utf8"),
        )
        self.assertEqual((week11["raw"]["status"], week11["raw"]["reason"]), ("invalid", "empty"))
        self.assertEqual(
            (week11["markdown"]["status"], week11["markdown"]["reason"]), ("invalid", "empty")
        )
        self.assertEqual(week10["pair_status"], "invalid")
        self.assertEqual(week11["pair_status"], "invalid")

    def test_s03_simulated_unreadable(self) -> None:
        self.write_pair("2026-W10", "2026-W11", "2026-W12")
        real_lstat, real_open, real_read = os.lstat, os.open, os.read
        fds: dict[int, str] = {}

        def lstat(path, *args, **kwargs):
            if str(path).endswith("2026-W10-raw.json"):
                raise PermissionError(13, "simulated")
            return real_lstat(path, *args, **kwargs)

        def open_(path, flags, *args, **kwargs):
            if str(path).endswith("2026-W11.md"):
                raise PermissionError(13, "simulated")
            fd = real_open(path, flags, *args, **kwargs)
            fds[fd] = str(path)
            return fd

        def read(fd, n):
            if fds.get(fd, "").endswith("2026-W12-raw.json"):
                raise OSError(5, "simulated")
            return real_read(fd, n)

        with (
            mock.patch.object(aud.os, "lstat", side_effect=lstat),
            mock.patch.object(aud.os, "open", side_effect=open_),
            mock.patch.object(aud.os, "read", side_effect=read),
        ):
            w10, w11, w12 = self.run_audit("2026-W10", "2026-W12")["weeks"]
        self.assertEqual(
            (w10["raw"]["status"], w10["raw"]["reason"]), ("unreadable", "metadata_error")
        )
        self.assertEqual(
            (w11["markdown"]["status"], w11["markdown"]["reason"]), ("unreadable", "open_error")
        )
        self.assertEqual((w12["raw"]["status"], w12["raw"]["reason"]), ("unreadable", "read_error"))
        for week in (w10, w11, w12):
            self.assertEqual(week["pair_status"], "invalid")


class TestBadJson(AuditCase):
    """S04: malformed JSON and wrong shapes; diagnostics never echo record data."""

    def test_s04_malformed_and_nonobject(self) -> None:
        cases = {
            "2026-W10": ('{"week": "' + SENTINEL_TEXT, "malformed_json"),
            "2026-W11": (f'["{SENTINEL_TEXT}"]', "root_not_object"),
            "2026-W12": ("NaN", "malformed_json"),
            "2026-W13": ('"' + SENTINEL_TEXT + '"', "root_not_object"),
        }
        for label, (text, _) in cases.items():
            self.write_raw(label, text=text)
            self.write_md(label)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            aud.main(
                ["--archive-dir", str(self.archive), "--start", "2026-W10", "--end", "2026-W13"]
            )
        self.assertNotIn(SENTINEL_TEXT, stdout.getvalue())
        report = json.loads(stdout.getvalue())
        for week in report["weeks"]:
            with self.subTest(label=week["label"]):
                self.assertEqual(week["raw"]["status"], "invalid")
                self.assertEqual(week["raw"]["reason"], cases[week["label"]][1])
                self.assertEqual(week["metadata"]["status"], "not_available")
                self.assertEqual(week["pair_status"], "invalid")

    def test_s04_wrong_signals_type(self) -> None:
        self.write_raw("2026-W10", raw_record("2026-W10", signals={"k": SENTINEL_TEXT}))
        self.write_md("2026-W10")
        week = self.week("2026-W10")
        self.assertEqual(week["raw"]["status"], "valid")
        self.assertIn("signals_not_array", week["metadata"]["issues"])
        self.assertIsNone(week["metadata"]["signals_length"])
        self.assertIsNone(week["metadata"]["new_signals_matches_signals_length"])
        self.assertNotIn(SENTINEL_TEXT, json.dumps(week))


class TestInvalidMetadata(AuditCase):
    """S05: missing, boolean, negative, noninteger and inconsistent fields vs valid zero."""

    def meta_for(self, record: dict) -> dict:
        self.write_raw("2026-W10", record)
        self.write_md("2026-W10")
        return self.week("2026-W10")["metadata"]

    def test_s05_valid_zero(self) -> None:
        meta = self.meta_for(
            raw_record("2026-W10", sources_scanned=0, total_fetched=0, new_signals=0, signals=[])
        )
        self.assertEqual(meta["status"], "consistent")
        self.assertEqual(meta["reported_nonempty_sources"], 0)
        self.assertEqual(
            (meta["total_fetched"], meta["new_signals"], meta["signals_length"]), (0, 0, 0)
        )

    def test_s05_field_type_errors(self) -> None:
        cases = {
            "missing": (None, "{f}_missing"),
            "boolean": (False, "{f}_boolean"),
            "negative": (-1, "{f}_negative"),
            "float": (2.0, "{f}_not_integer"),
            "string": ("2", "{f}_not_integer"),
            "null": (None, "{f}_not_integer"),
        }
        output_name = {"sources_scanned": "reported_nonempty_sources"}
        for field in aud.COUNT_FIELDS:
            for label, (value, code) in cases.items():
                with self.subTest(field=field, case=label):
                    record = raw_record("2026-W10")
                    if label == "missing":
                        del record[field]
                    else:
                        record[field] = value
                    meta = self.meta_for(record)
                    self.assertEqual(meta["status"], "issues")
                    self.assertIn(code.format(f=field), meta["issues"])
                    self.assertIsNone(meta[output_name.get(field, field)])

    def test_s05_missing_keys_are_null_not_zero(self) -> None:
        meta = self.meta_for({})
        self.assertEqual(
            meta["issues"],
            [
                "week_missing",
                "fetched_at_missing",
                "sources_scanned_missing",
                "total_fetched_missing",
                "new_signals_missing",
                "signals_missing",
            ],
        )
        for field in (
            "week",
            "fetched_at",
            "reported_nonempty_sources",
            "total_fetched",
            "new_signals",
            "signals_length",
        ):
            self.assertIsNone(meta[field], field)

    def test_s05_consistency_checks(self) -> None:
        meta = self.meta_for(raw_record("2026-W10", new_signals=3))
        self.assertIn("new_signals_signals_length_mismatch", meta["issues"])
        self.assertIs(meta["new_signals_matches_signals_length"], False)
        self.assertIs(meta["new_signals_within_total_fetched"], True)
        meta = self.meta_for(raw_record("2026-W10", total_fetched=1))
        self.assertEqual(meta["issues"], ["new_signals_exceeds_total_fetched"])
        self.assertIs(meta["new_signals_within_total_fetched"], False)
        self.assertIs(meta["new_signals_matches_signals_length"], True)


class TestUtcProvenance(AuditCase):
    """S06: timezone-aware parsing, UTC normalization, mismatches explicit, no relabeling."""

    def meta_for(self, label: str, **overrides) -> dict:
        self.write_raw(label, raw_record(label, **overrides))
        self.write_md(label)
        week = self.week(label)
        self.assertEqual(week["label"], label)
        return week["metadata"]

    def test_s06_offset_normalized_and_week_mismatch(self) -> None:
        # Monday 2026-12-28 05:00 at +09:00 is Sunday 2026-12-27 20:00 UTC (2026-W52).
        meta = self.meta_for("2026-W53", fetched_at="2026-12-28T05:00:00+09:00")
        self.assertEqual(meta["fetched_at"], "2026-12-28T05:00:00+09:00")
        self.assertEqual(meta["fetched_at_utc"], "2026-12-27T20:00:00+00:00")
        self.assertEqual(meta["fetched_at_utc_iso_week"], "2026-W52")
        self.assertIs(meta["fetched_at_utc_week_matches_filename"], False)
        self.assertEqual(meta["issues"], ["fetched_at_utc_week_mismatch"])
        self.assertEqual(meta["week"], "2026-W53")

    def test_s06_z_suffix_and_matching_week(self) -> None:
        meta = self.meta_for("2026-W10", fetched_at="2026-03-03T00:13:37Z")
        self.assertEqual(meta["fetched_at_utc"], "2026-03-03T00:13:37+00:00")
        self.assertIs(meta["fetched_at_utc_week_matches_filename"], True)
        self.assertEqual(meta["status"], "consistent")

    def test_s06_invalid_timestamps(self) -> None:
        cases = {
            "naive": ("2026-03-02T07:00:00", "fetched_at_not_timezone_aware"),
            "garbage": ("not-a-timestamp", "fetched_at_invalid"),
            "number": (1767225600, "fetched_at_invalid"),
            "non-ascii": (chr(0xFF12) + "026-03-02T07:00:00+00:00", "fetched_at_invalid"),
        }
        for label, (value, code) in cases.items():
            with self.subTest(case=label):
                meta = self.meta_for("2026-W10", fetched_at=value)
                self.assertIn(code, meta["issues"])
                self.assertIsNone(meta["fetched_at"])
                self.assertIsNone(meta["fetched_at_utc"])
                self.assertIsNone(meta["fetched_at_utc_week_matches_filename"])

    def test_s06_filename_week_mismatch_not_relabeled(self) -> None:
        meta = self.meta_for("2026-W10", week="2026-W11")
        self.assertEqual(meta["week"], "2026-W11")
        self.assertIs(meta["week_matches_filename"], False)
        self.assertIn("week_filename_mismatch", meta["issues"])

    def test_s06_noncanonical_week_field_not_echoed(self) -> None:
        for value in ("2026-w10", "2026-W10 ", 202610, _fullwidth("2026") + "-W10"):
            with self.subTest(value=value):
                meta = self.meta_for("2026-W10", week=value)
                self.assertIn("week_not_canonical", meta["issues"])
                self.assertIsNone(meta["week"])
                self.assertIsNone(meta["week_matches_filename"])


class TestCalendar(AuditCase):
    """S07: chronological cross-year ranges, W53, impossible and noncanonical labels."""

    def test_s07_cross_year_with_week_53(self) -> None:
        report = self.run_audit("2026-W52", "2027-W02")
        self.assertEqual(
            [(w["label"], w["monday"]) for w in report["weeks"]],
            [
                ("2026-W52", "2026-12-21"),
                ("2026-W53", "2026-12-28"),
                ("2027-W01", "2027-01-04"),
                ("2027-W02", "2027-01-11"),
            ],
        )
        self.assertEqual(report["range"], {"start": "2026-W52", "end": "2027-W02"})

    def test_s07_iso_year_differs_from_calendar_year(self) -> None:
        report = self.run_audit("2024-W52", "2025-W01")
        self.assertEqual([w["monday"] for w in report["weeks"]], ["2024-12-23", "2024-12-30"])

    def test_s07_rejected_labels(self) -> None:
        fullwidth = _fullwidth("2026")
        for bad in (
            "2025-W53",
            "2026-W00",
            "2026-W54",
            "2026-w10",
            "2026-W1",
            "26-W10",
            f"{fullwidth}-W10",
            "0000-W01",
            "",
        ):
            for flag in ("--start", "--end"):
                with self.subTest(label=bad, flag=flag):
                    argv = {"--start": "2026-W10", "--end": "2026-W10", flag: bad}
                    args = [x for kv in argv.items() for x in kv]
                    stderr = self.run_invocation_error("--archive-dir", str(self.archive), *args)
                    self.assertIn(flag, stderr)

    def test_s07_reversed_range(self) -> None:
        stderr = self.run_invocation_error(
            "--archive-dir", str(self.archive), "--start", "2027-W01", "--end", "2026-W53"
        )
        self.assertIn("range start is after range end", stderr)


class TestCliContract(AuditCase):
    """S08: deterministic output; invocation errors are nonzero; gaps are not success."""

    def test_s08_deterministic_ascii_output(self) -> None:
        self.write_pair("2026-W10")
        self.write_raw("2026-W11", text="{")
        args = (
            "audit_signal_archive.py",
            "--archive-dir",
            str(self.archive),
            "--start",
            "2026-W09",
            "--end",
            "2026-W12",
        )
        first, second = run_cli(*args), run_cli(*args)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(first.stderr, "")
        self.assertTrue(first.stdout.isascii())
        report = json.loads(first.stdout)
        self.assertEqual(report["schema"], "mpl-signal-archive-audit/1")
        self.assertEqual(
            list(report),
            [
                "schema",
                "archive_dir",
                "archive_provenance",
                "range",
                "summary",
                "weeks",
                "limitations",
            ],
        )
        self.assertEqual(
            [w["label"] for w in report["weeks"]], ["2026-W09", "2026-W10", "2026-W11", "2026-W12"]
        )

    def test_s08_gaps_never_reported_as_complete(self) -> None:
        self.write_pair("2026-W10")
        summary = self.run_audit("2026-W10", "2026-W11")["summary"]
        self.assertFalse(summary["all_expected_pairs_present"])
        self.assertEqual(summary["pairs"]["missing"], 1)
        self.assertEqual(summary["source_coverage"], "unknown")
        complete = self.run_audit("2026-W10", "2026-W10")["summary"]
        self.assertTrue(complete["all_expected_pairs_present"])
        self.assertEqual(complete["source_coverage"], "unknown")
        self.assertNotIn("complete", json.dumps(complete).replace("all_expected_pairs_present", ""))

    def test_s08_bad_archive_root(self) -> None:
        not_dir = self.root / "file"
        not_dir.write_text("x", encoding="utf-8")
        link = self.root / "link"
        link.symlink_to(self.archive)
        cases = {
            "missing": (self.root / "nope", "does not exist"),
            "file": (not_dir, "is not a directory"),
            "symlink": (link, "is a symlink"),
            "nul": (Path(str(self.root) + "/bad\x00dir"), "metadata could not be read"),
        }
        for label, (path, expected) in cases.items():
            with self.subTest(case=label):
                stderr = self.run_invocation_error(
                    "--archive-dir", str(path), "--start", "2026-W10", "--end", "2026-W10"
                )
                self.assertIn(expected, stderr)

    def test_s08_cli_exit_codes(self) -> None:
        ok = run_cli(
            "audit_signal_archive.py",
            "--archive-dir",
            str(self.archive),
            "--start",
            "2026-W10",
            "--end",
            "2026-W10",
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        for argv in (
            ("--archive-dir", str(self.root / "nope"), "--start", "2026-W10", "--end", "2026-W10"),
            ("--archive-dir", str(self.archive), "--start", "2026-W11", "--end", "2026-W10"),
            ("--archive-dir", str(self.archive), "--start", "2026-W60", "--end", "2026-W61"),
            ("--archive-dir", str(self.archive), "--start", "2026-W10"),
            ("--start", "2026-W10", "--end", "2026-W10"),
        ):
            with self.subTest(argv=argv):
                result = run_cli("audit_signal_archive.py", *argv)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr)


class TestNoSideEffects(AuditCase):
    """S09: inputs byte-identical; no network, credentials, subprocess or pipeline modules."""

    ALLOWED_IMPORTS = frozenset({"argparse", "datetime", "json", "os", "re", "stat", "sys"})

    def test_s09_inputs_unchanged(self) -> None:
        self.write_pair("2026-W10", "2026-W12")
        self.write_raw("2026-W11", text="{")
        (self.archive / "2026-W13.md").symlink_to(self.root / "dangling")
        before = _snapshot(self.root)
        mtimes = {p: p.lstat().st_mtime_ns for p in self.archive.iterdir()}
        self.run_audit("2026-W09", "2026-W14")
        self.assertEqual(_snapshot(self.root), before)
        self.assertEqual({p: p.lstat().st_mtime_ns for p in self.archive.iterdir()}, mtimes)

    def test_s09_no_network_subprocess_or_environment(self) -> None:
        import socket
        import subprocess

        self.write_pair("2026-W10")
        boom = AssertionError
        with (
            mock.patch.object(socket, "socket", side_effect=boom("socket")),
            mock.patch.object(socket, "create_connection", side_effect=boom("connect")),
            mock.patch.object(subprocess, "Popen", side_effect=boom("subprocess")),
            mock.patch.object(aud.os, "getenv", side_effect=boom("getenv")),
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            self.run_audit("2026-W10", "2026-W10")

    def test_s09_static_imports_and_names(self) -> None:
        source = (SCRIPTS_DIR / "audit_signal_archive.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module.split(".")[0])
        self.assertLessEqual(imported, self.ALLOWED_IMPORTS)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        for forbidden in (
            "environ",
            "getenv",
            "system",
            "popen",
            "listdir",
            "scandir",
            "walk",
            "remove",
            "unlink",
            "rename",
            "replace",
            "mkdir",
            "write_text",
            "write_bytes",
        ):
            self.assertNotIn(forbidden, names | attrs, forbidden)
        for module in (
            "fetch_signals",
            "draft_digest",
            "draft_prediction",
            "anthropic",
            "httpx",
            "feedparser",
        ):
            self.assertNotIn(module, imported)


class TestArchivePathSymlinks(AuditCase):
    """REV-001: no symlink anywhere in the archive path, in any spelling."""

    def setUp(self) -> None:
        super().setUp()
        self.write_pair("2026-W10")
        self.link = self.root / "link"
        self.link.symlink_to(self.archive)
        (self.root / "parent-link").symlink_to(self.root)

    def assert_rejected(self, path: str, expected: str) -> None:
        with mock.patch.object(aud.os, "open", side_effect=AssertionError("file opened")):
            stderr = self.run_invocation_error(
                "--archive-dir", path, "--start", "2026-W10", "--end", "2026-W10"
            )
        self.assertIn(expected, stderr)

    def test_rev001_final_symlink_spellings(self) -> None:
        for suffix in ("", "/", "/.", "/./", "//", "/./."):
            with self.subTest(suffix=suffix):
                self.assert_rejected(str(self.link) + suffix, "archive directory is a symlink")

    def test_rev001_ancestor_symlink(self) -> None:
        for path in (
            self.root / "parent-link" / "archive",
            self.link / ".",
            self.root / "parent-link" / "link",
        ):
            with self.subTest(path=str(path)):
                expected = "symlinked ancestor" if "parent-link" in str(path) else "is a symlink"
                self.assert_rejected(str(path), expected)
        self.assert_rejected(
            str(self.root / "parent-link" / "archive") + "/.", "symlinked ancestor"
        )

    def test_rev001_dotdot_through_symlink_rejected(self) -> None:
        for path in (
            f"{self.link}/../archive",
            f"{self.link}/..",
            f"{self.root}/parent-link/archive/..",
        ):
            with self.subTest(path=path):
                self.assert_rejected(path, "symlinked ancestor")

    def test_rev001_dotdot_through_real_directories_accepted(self) -> None:
        # The documented form: run from scripts/ with --archive-dir ../signals.
        (self.root / "scripts").mkdir()
        original = os.getcwd()
        with contextlib.chdir(self.root / "scripts"):
            for spelling in ("../archive", "../archive/", "../scripts/../archive/."):
                with self.subTest(spelling=spelling):
                    report = self.run_audit("2026-W10", "2026-W10", spelling)
                    self.assertEqual(report["weeks"][0]["pair_status"], "present")
            self.assert_rejected("../link/", "archive directory is a symlink")
            self.assert_rejected("../parent-link/archive", "symlinked ancestor")
        self.assertEqual(os.getcwd(), original)
        report = self.run_audit("2026-W10", "2026-W10", Path(f"{self.archive}/../archive"))
        self.assertEqual(report["weeks"][0]["pair_status"], "present")

    def test_rev001_relative_ancestor_symlink(self) -> None:
        original = os.getcwd()
        with contextlib.chdir(self.root):
            self.assert_rejected("parent-link/archive/", "symlinked ancestor")
            self.assert_rejected("./link/.", "archive directory is a symlink")
            report = self.run_audit("2026-W10", "2026-W10", Path("archive"))
            self.assertEqual(report["archive_dir"], "archive")
        self.assertEqual(os.getcwd(), original)

    def test_rev001_real_directory_spellings_accepted(self) -> None:
        for spelling in (
            str(self.archive),
            f"{self.archive}/",
            f"{self.archive}/.",
            f"{self.archive}/./",
        ):
            with self.subTest(spelling=spelling):
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = aud.main(
                        ["--archive-dir", spelling, "--start", "2026-W10", "--end", "2026-W10"]
                    )
                self.assertEqual(code, 0)
                report = json.loads(stdout.getvalue())
                self.assertEqual(report["archive_dir"], spelling)
                self.assertEqual(report["weeks"][0]["pair_status"], "present")

    def test_rev001_cli_rejects_trailing_slash_symlink(self) -> None:
        result = run_cli(
            "audit_signal_archive.py", "--archive-dir", f"{self.link}/",
            "--start", "2026-W10", "--end", "2026-W10",
        )  # fmt: skip
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("archive directory is a symlink", result.stderr)


class TestStrictMetadataSyntax(AuditCase):
    """REV-002: metadata week must be a real ISO week; timestamps strictly ISO-8601."""

    def meta_for(self, **overrides) -> dict:
        self.write_raw("2026-W10", raw_record("2026-W10", **overrides))
        self.write_md("2026-W10")
        return self.week("2026-W10")["metadata"]

    def test_rev002_impossible_metadata_weeks(self) -> None:
        for value in ("2025-W53", "2026-W00", "2026-W54", "2026-W99", "0000-W01"):
            with self.subTest(value=value):
                meta = self.meta_for(week=value)
                self.assertIn("week_not_real_iso_week", meta["issues"])
                self.assertNotIn("week_filename_mismatch", meta["issues"])
                self.assertIsNone(meta["week"])
                self.assertIsNone(meta["week_matches_filename"])
                self.assertEqual(meta["status"], "issues")

    def test_rev002_real_week_53_metadata_accepted(self) -> None:
        self.write_raw("2026-W53", raw_record("2026-W53"))
        self.write_md("2026-W53")
        meta = self.week("2026-W53")["metadata"]
        self.assertEqual(meta["week"], "2026-W53")
        self.assertEqual(meta["status"], "consistent")

    def assert_timestamp_rejected(self, value: str, code: str) -> None:
        meta = self.meta_for(fetched_at=value)
        self.assertIn(code, meta["issues"])
        for field in (
            "fetched_at",
            "fetched_at_utc",
            "fetched_at_utc_iso_week",
            "fetched_at_utc_week_matches_filename",
        ):
            self.assertIsNone(meta[field], field)
        self.assertEqual(meta["status"], "issues")

    def test_rev002_malformed_separators_and_forms(self) -> None:
        cases = {
            "space-separator": "2026-03-02 07:00:00+00:00",
            "underscore-separator": "2026-03-02_07:00:00+00:00",
            "lowercase-t": "2026-03-02t07:00:00+00:00",
            "lowercase-z": "2026-03-02T07:00:00z",
            "slash-date": "2026/03/02T07:00:00+00:00",
            "compact-basic": "20260302T070000Z",
            "week-date": "2026-W10-1T07:00:00+00:00",
            "no-seconds": "2026-03-02T07:00+00:00",
            "offset-without-colon": "2026-03-02T07:00:00+0000",
            "offset-with-seconds": "2026-03-02T07:00:00+00:00:00",
            "seven-fraction-digits": "2026-03-02T07:00:00.1234567+00:00",
            "comma-fraction": "2026-03-02T07:00:00,5+00:00",
            "trailing-space": "2026-03-02T07:00:00+00:00 ",
            "date-only": "2026-03-02",
        }
        for label, value in cases.items():
            with self.subTest(case=label):
                self.assert_timestamp_rejected(value, "fetched_at_invalid")

    def test_rev002_naive_timestamps(self) -> None:
        for value in ("2026-03-02T07:00:00", "2026-03-02T07:00:00.642648"):
            with self.subTest(value=value):
                self.assert_timestamp_rejected(value, "fetched_at_not_timezone_aware")

    def test_rev002_impossible_values(self) -> None:
        for value in (
            "2026-02-30T07:00:00+00:00",
            "2026-13-02T07:00:00+00:00",
            "2026-03-02T24:00:00+00:00",
            "2026-03-02T07:60:00+00:00",
            "2026-03-02T07:00:60+00:00",
            "2026-03-02T07:00:00+24:00",
            "2026-03-02T07:00:00+05:60",
        ):
            with self.subTest(value=value):
                self.assert_timestamp_rejected(value, "fetched_at_impossible_date_time")

    def test_rev002_utc_overflow_is_a_diagnostic(self) -> None:
        self.assert_timestamp_rejected("9999-12-31T23:00:00-05:00", "fetched_at_invalid")

    def test_rev002_accepted_forms(self) -> None:
        for value, utc in (
            ("2026-03-02T07:00:00Z", "2026-03-02T07:00:00+00:00"),
            ("2026-03-02T07:00:00.642648+00:00", "2026-03-02T07:00:00.642648+00:00"),
            ("2026-03-02T16:00:00.5+09:00", "2026-03-02T07:00:00.500000+00:00"),
            ("2026-03-02T02:00:00-05:00", "2026-03-02T07:00:00+00:00"),
        ):
            with self.subTest(value=value):
                meta = self.meta_for(fetched_at=value)
                self.assertEqual(meta["fetched_at"], value)
                self.assertEqual(meta["fetched_at_utc"], utc)
                self.assertEqual(meta["status"], "consistent")


class TestMaximumWeek(AuditCase):
    """REV-003: iteration never computes a date past the requested end."""

    def test_rev003_9999_w52_single(self) -> None:
        report = self.run_audit("9999-W52", "9999-W52")
        self.assertEqual(
            [(w["label"], w["monday"]) for w in report["weeks"]], [("9999-W52", "9999-12-27")]
        )
        self.assertEqual(report["weeks"][0]["pair_status"], "missing")

    def test_rev003_range_ending_at_maximum(self) -> None:
        report = self.run_audit("9999-W50", "9999-W52")
        self.assertEqual(
            [w["label"] for w in report["weeks"]], ["9999-W50", "9999-W51", "9999-W52"]
        )
        self.assertEqual(report["summary"]["expected_weeks"], 3)

    def test_rev003_cli_maximum_and_beyond(self) -> None:
        ok = run_cli(
            "audit_signal_archive.py", "--archive-dir", str(self.archive),
            "--start", "9999-W52", "--end", "9999-W52",
        )  # fmt: skip
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertNotIn("Traceback", ok.stderr)
        beyond = self.run_invocation_error(
            "--archive-dir", str(self.archive), "--start", "9999-W52", "--end", "9999-W53"
        )
        self.assertIn("--end", beyond)

    def test_rev003_full_range_from_minimum_is_bounded(self) -> None:
        mondays = aud.expected_mondays((9998, 1), (9999, 52))
        self.assertEqual(mondays[0], aud.date(9997, 12, 29))  # 9998-W01
        self.assertEqual(mondays[-1], aud.date(9999, 12, 27))
        self.assertEqual(len(mondays), 53 + 52)  # 9998 has 53 ISO weeks


class TestReadVersusInspect(unittest.TestCase):
    """Documentation distinguishes reading file bytes from inspecting or emitting content."""

    def test_docstring_and_limitations(self) -> None:
        doc = aud.__doc__
        self.assertIn("bytes of each expected file are read in full", doc)
        self.assertIn("never inspected", doc)
        self.assertNotIn("never reads signal entries", doc)
        self.assertTrue(any("file bytes are read" in item for item in aud.LIMITATIONS))


class TestPinnedCanonicalArchive(unittest.TestCase):
    """S10: the canonical W21-W31 pairs on main are present and metadata-consistent."""

    def test_s10_canonical_pairs(self) -> None:
        result = run_cli(
            "audit_signal_archive.py", "--archive-dir", str(REPO_ROOT / "signals"),
            "--start", "2026-W21", "--end", "2026-W31",
        )  # fmt: skip
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["summary"]["expected_weeks"], 11)
        self.assertEqual(report["summary"]["pairs"]["present"], 11)
        self.assertEqual(report["summary"]["metadata_consistent"], 11)
        self.assertEqual(report["summary"]["source_coverage"], "unknown")
        for week in report["weeks"]:
            with self.subTest(label=week["label"]):
                self.assertEqual(week["metadata"]["week"], week["label"])
                self.assertIs(week["metadata"]["fetched_at_utc_week_matches_filename"], True)
                self.assertIsInstance(week["metadata"]["reported_nonempty_sources"], int)
        self.assertNotIn("http", result.stdout)


if __name__ == "__main__":
    unittest.main()
