"""Offline regression tests for the draft_prediction.py freshness gate (MPL-R02-4, F01-F11).

The gate is a fail-closed filename/calendar availability check on prior-month
digest inputs. Positive-path tests call only the pure selection helpers; they
never run drafting. Blocked-path tests drive the real main() with fail-on-call
doubles for every downstream step, so a gate failure cannot reach ranking,
context loading, sequence allocation, the model client or any file write. No
network, real credential or real signal/forecast content is used.
"""

import ast
import contextlib
import errno
import inspect
import io
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from _helpers import REPO_ROOT, load_script_module, run_cli

dp = load_script_module("draft_prediction")

FIXTURE_TEXT = "synthetic test digest\n"
NOV_2026 = ["2026-W45", "2026-W46", "2026-W47", "2026-W48", "2026-W49"]  # five Mondays
FEB_2026 = ["2026-W06", "2026-W07", "2026-W08", "2026-W09"]  # four Mondays
DEC_2026 = ["2026-W50", "2026-W51", "2026-W52", "2026-W53"]  # includes ISO week 53
DEC_2024 = ["2024-W49", "2024-W50", "2024-W51", "2024-W52", "2025-W01"]  # 2024-12-30 = 2025-W01
TODAY_FOR_NOV_2026 = date(2026, 12, 23)

DOWNSTREAM = (
    "rank_patterns",
    "load_static_context",
    "load_existing_predictions",
    "next_sequence",
    "call_api",
    "log_cost",
    "fix_signal_sources",
    "expand_sources",
)


def _snapshot(root: Path) -> dict[str, bytes | None]:
    return {
        str(p.relative_to(root)): (p.read_bytes() if p.is_file() and not p.is_symlink() else None)
        for p in sorted(root.rglob("*"))
    }


class FreshnessCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.signals = self.root / "signals"
        self.signals.mkdir()
        (self.root / "predictions").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, *labels: str, text: str = FIXTURE_TEXT) -> None:
        for label in labels:
            (self.signals / f"{label}.md").write_text(text, encoding="utf-8")

    def assert_blocked(self, today: date, *, digest_file: Path | None = None) -> str:
        with self.assertRaises(dp.DigestGateError) as ctx:
            if digest_file is None:
                dp.select_month_digests(self.signals, today)
            else:
                dp.select_explicit_digest(self.signals, digest_file, today)
        return str(ctx.exception)

    def run_main_blocked(self, today: date, *extra: str) -> tuple[str, str]:
        """Drive the real main() and require it to stop at the gate with no side effects."""
        sentinel = self.root / "predictions" / "SENTINEL.md"
        sentinel.write_text("pre-existing sentinel\n", encoding="utf-8")
        out_dir = self.root / "out"
        before = _snapshot(self.root)
        argv = ["draft_prediction.py", "--repo-root", str(self.root), "--out", str(out_dir)]
        doubles = {name: mock.Mock(side_effect=AssertionError(name)) for name in DOWNSTREAM}
        client = mock.Mock(side_effect=AssertionError("anthropic client constructed"))
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(dp, "utc_today", return_value=today))
            for name, double in doubles.items():
                stack.enter_context(mock.patch.object(dp, name, double))
            stack.enter_context(mock.patch.object(dp.anthropic, "Anthropic", client))
            stack.enter_context(
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-placeholder-not-a-key"})
            )
            stack.enter_context(mock.patch("sys.argv", [*argv, *extra]))
            stack.enter_context(contextlib.redirect_stdout(stdout))
            stack.enter_context(contextlib.redirect_stderr(stderr))
            with self.assertRaises(SystemExit) as ctx:
                dp.main()
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("digest freshness gate blocked drafting", stderr.getvalue())
        for name, double in doubles.items():
            self.assertFalse(double.called, f"{name} was reached")
        self.assertFalse(client.called)
        self.assertFalse(out_dir.exists())
        self.assertEqual(_snapshot(self.root), before)
        return stdout.getvalue(), stderr.getvalue()


class TestStaleFallbackRemoved(FreshnessCase):
    """F01: the baseline fell back to the newest digest (W31); that path is gone."""

    # Names and literals of the baseline fallback path (blob 0b551c3).
    FALLBACK_SELECTORS = ("find_latest_digest", "find_month_digests")
    FALLBACK_LITERALS = ("falling back to latest digest", "????-W??.md")

    def test_f01_fallback_selector_removed(self) -> None:
        for name in self.FALLBACK_SELECTORS:
            with self.subTest(name=name):
                self.assertFalse(hasattr(dp, name))

    def test_f01_main_calls_only_gated_selectors(self) -> None:
        tree = ast.parse(inspect.getsource(dp.main))
        called = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        self.assertLessEqual({"select_explicit_digest", "select_month_digests"}, called)
        self.assertFalse(called & set(self.FALLBACK_SELECTORS))

    def test_f01_no_fallback_literals_in_module(self) -> None:
        literals = {
            node.value
            for node in ast.walk(ast.parse(inspect.getsource(dp)))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        for literal in self.FALLBACK_LITERALS:
            with self.subTest(literal=literal):
                self.assertFalse(any(literal in value for value in literals))

    def test_f01_baseline_stale_dates_now_block(self) -> None:
        self.write(*(f"2026-W{w}" for w in range(21, 32)))
        cases = {
            date(2026, 9, 1): ("2026-08", "2026-W32 (missing)"),
            date(2026, 11, 1): ("2026-10", "2026-W41 (missing)"),
            date(2026, 12, 2): ("2026-11", "2026-W45 (missing)"),
            date(2026, 12, 23): ("2026-11", "2026-W49 (missing)"),
        }
        for today, (target, missing) in cases.items():
            with self.subTest(today=today):
                message = self.assert_blocked(today)
                self.assertIn(f"target month {target}", message)
                self.assertIn(missing, message)
                self.assertNotIn("2026-W31", message)


class TestMissingAndPartialMonth(FreshnessCase):
    """F02/F03: absent or partial prior-month sets block with a specific diagnostic."""

    def test_f02_zero_prior_month_files_blocks_main(self) -> None:
        self.write("2026-W31", "2026-W44", "2026-W50", "2026-W52", "2027-W02")
        (self.signals / "2026-W47-raw.json").write_text("{}", encoding="utf-8")
        (self.signals / "TEMPLATE.md").write_text(FIXTURE_TEXT, encoding="utf-8")
        _, stderr = self.run_main_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", stderr)
        for label in NOV_2026:
            self.assertIn(f"{label} (missing)", stderr)

    def test_f03_single_missing_week_blocks(self) -> None:
        for gap in NOV_2026:
            with self.subTest(gap=gap):
                for f in self.signals.iterdir():
                    f.unlink()
                self.write(*(label for label in NOV_2026 if label != gap))
                message = self.assert_blocked(TODAY_FOR_NOV_2026)
                self.assertIn(f"unavailable: {gap} (missing)", message)
                self.assertIn(f"expects {', '.join(NOV_2026)}", message)

    def test_f03_four_monday_month_gap_blocks(self) -> None:
        self.write("2026-W06", "2026-W07", "2026-W09")
        message = self.assert_blocked(date(2026, 3, 10))
        self.assertIn("target month 2026-02", message)
        self.assertIn("unavailable: 2026-W08 (missing)", message)


class TestCompleteMonth(FreshnessCase):
    """F04: a complete set returns exactly the expected files, in Monday order."""

    def test_f04_five_monday_month(self) -> None:
        self.write(*NOV_2026, "2026-W44", "2026-W50", "2027-W02", "2026-W31")
        selected = dp.select_month_digests(self.signals, TODAY_FOR_NOV_2026)
        self.assertEqual(selected, [self.signals / f"{label}.md" for label in NOV_2026])

    def test_f04_four_monday_month(self) -> None:
        self.write(*FEB_2026, "2026-W05", "2026-W10")
        selected = dp.select_month_digests(self.signals, date(2026, 3, 1))
        self.assertEqual(selected, [self.signals / f"{label}.md" for label in FEB_2026])


class TestCalendarRollover(FreshnessCase):
    """F05: January targets December; ISO year may differ; week 53 is valid."""

    def test_f05_expected_labels(self) -> None:
        self.assertEqual(dp.expected_week_labels(2026, 11), NOV_2026)
        self.assertEqual(dp.expected_week_labels(2026, 2), FEB_2026)
        self.assertEqual(dp.expected_week_labels(2026, 12), DEC_2026)
        self.assertEqual(dp.expected_week_labels(2024, 12), DEC_2024)

    def test_f05_january_targets_prior_december_with_week_53(self) -> None:
        self.write(*DEC_2026)
        selected = dp.select_month_digests(self.signals, date(2027, 1, 1))
        self.assertEqual(selected, [self.signals / f"{label}.md" for label in DEC_2026])

    def test_f05_december_2024_includes_next_iso_year_w01(self) -> None:
        self.write(*DEC_2024[:-1])
        message = self.assert_blocked(date(2025, 1, 15))
        self.assertIn("target month 2024-12", message)
        self.assertIn("unavailable: 2025-W01 (missing)", message)
        self.write("2025-W01")
        selected = dp.select_month_digests(self.signals, date(2025, 1, 15))
        self.assertEqual(selected[-1], self.signals / "2025-W01.md")


class TestInvalidExpectedFile(FreshnessCase):
    """F06: an expected file that is not a usable regular UTF-8 file blocks."""

    def setUp(self) -> None:
        super().setUp()
        self.write(*(label for label in NOV_2026 if label != "2026-W47"))
        self.target = self.signals / "2026-W47.md"

    def test_f06_directory(self) -> None:
        self.target.mkdir()
        self.assertIn("2026-W47 (not a regular file)", self.assert_blocked(TODAY_FOR_NOV_2026))

    def test_f06_symlink(self) -> None:
        real = self.root / "elsewhere.md"
        real.write_text(FIXTURE_TEXT, encoding="utf-8")
        self.target.symlink_to(real)
        self.assertIn("2026-W47 (symlink)", self.assert_blocked(TODAY_FOR_NOV_2026))

    def test_f06_dangling_symlink(self) -> None:
        self.target.symlink_to(self.root / "does-not-exist.md")
        self.assertIn("2026-W47 (symlink)", self.assert_blocked(TODAY_FOR_NOV_2026))

    def test_f06_invalid_utf8(self) -> None:
        self.target.write_bytes(b"synthetic \xff\xfe test digest")
        self.assertIn("2026-W47 (not valid UTF-8)", self.assert_blocked(TODAY_FOR_NOV_2026))

    def test_f06_empty_and_whitespace(self) -> None:
        for content in ("", "  \n\t\n"):
            with self.subTest(content=repr(content)):
                self.target.write_text(content, encoding="utf-8")
                self.assertIn("2026-W47 (empty)", self.assert_blocked(TODAY_FOR_NOV_2026))

    def test_f06_read_error_simulated(self) -> None:
        self.write("2026-W47")
        original = Path.read_bytes

        def fake_read_bytes(path: Path) -> bytes:
            if path.name == "2026-W47.md":
                raise PermissionError("simulated read failure")
            return original(path)

        with mock.patch.object(dp.Path, "read_bytes", autospec=True, side_effect=fake_read_bytes):
            message = self.assert_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("2026-W47 (unreadable)", message)


def _fullwidth(text: str) -> str:
    return text.translate(str.maketrans("0123456789", "".join(chr(0xFF10 + i) for i in range(10))))


class TestExplicitDigestRejected(FreshnessCase):
    """F07: --digest-file cannot select stale, future, invalid or out-of-tree files."""

    def setUp(self) -> None:
        super().setUp()
        self.write(*NOV_2026, "2026-W31", "2026-W44", "2027-W02")

    def test_f07_rejected_choices(self) -> None:
        outside = self.root / "elsewhere"
        outside.mkdir()
        (outside / "2026-W45.md").write_text(FIXTURE_TEXT, encoding="utf-8")
        linked = self.root / "linked"
        linked.mkdir()
        (linked / "2026-W46.md").symlink_to(self.signals / "2026-W46.md")
        nested = self.signals / "nested"
        nested.mkdir()
        (nested / "2026-W47.md").write_text(FIXTURE_TEXT, encoding="utf-8")
        cases = {
            "old": (self.signals / "2026-W31.md", "not one of the expected digests"),
            "previous-month": (self.signals / "2026-W44.md", "not one of the expected digests"),
            "future": (self.signals / "2027-W02.md", "not one of the expected digests"),
            "nonexistent": (self.signals / "2026-W50.md", "not one of the expected digests"),
            "outside-signals": (outside / "2026-W45.md", "not directly inside"),
            "nested-in-signals": (nested / "2026-W47.md", "not directly inside"),
            "traversal": (self.signals / ".." / "elsewhere" / "2026-W45.md", "not directly inside"),
            "symlink": (linked / "2026-W46.md", "is a symlink"),
            "week-00": (self.signals / "2026-W00.md", "not a valid ISO week"),
            "week-60": (self.signals / "2026-W60.md", "not a valid ISO week"),
            "week-53-in-52-week-year": (self.signals / "2025-W53.md", "not a valid ISO week"),
            "raw-json": (self.signals / "2026-W45-raw.json", "not a canonical"),
            "lowercase": (self.signals / "2026-w45.md", "not a canonical"),
            "uppercase-ext": (self.signals / "2026-W45.MD", "not a canonical"),
            "template": (self.signals / "TEMPLATE.md", "not a canonical"),
            "non-ascii-digits": (self.signals / f"{_fullwidth('2026')}-W45.md", "not a canonical"),
        }
        for label, (path, expected) in cases.items():
            with self.subTest(case=label):
                self.assertIn(expected, self.assert_blocked(TODAY_FOR_NOV_2026, digest_file=path))


class TestExplicitDigestAccepted(FreshnessCase):
    """F08: a fresh explicit choice is accepted only when the full set is available."""

    def test_f08_fresh_choice_with_full_set(self) -> None:
        self.write(*NOV_2026)
        for label in NOV_2026:
            with self.subTest(label=label):
                chosen = self.signals / f"{label}.md"
                selected = dp.select_explicit_digest(self.signals, chosen, TODAY_FOR_NOV_2026)
                self.assertEqual(selected, [chosen])

    def test_f08_relative_path_from_scripts_dir(self) -> None:
        # The workflow runs from scripts/ and passes ../signals/<name>.
        self.write(*NOV_2026)
        scripts = self.root / "scripts"
        scripts.mkdir()
        (self.root / "elsewhere").mkdir()
        (self.root / "elsewhere" / "2026-W47.md").write_text(FIXTURE_TEXT, encoding="utf-8")
        original_cwd = os.getcwd()
        with contextlib.chdir(scripts):
            self.assertEqual(Path.cwd(), scripts.resolve())
            selected = dp.select_explicit_digest(
                self.signals, Path("../signals/2026-W47.md"), TODAY_FOR_NOV_2026
            )
            self.assertEqual(selected, [self.signals / "2026-W47.md"])
            message = self.assert_blocked(
                TODAY_FOR_NOV_2026, digest_file=Path("../elsewhere/2026-W47.md")
            )
            self.assertIn("not directly inside", message)
        self.assertEqual(os.getcwd(), original_cwd)

    def test_f08_fresh_choice_with_partial_set_blocks(self) -> None:
        self.write(*(label for label in NOV_2026 if label != "2026-W48"))
        message = self.assert_blocked(TODAY_FOR_NOV_2026, digest_file=self.signals / "2026-W47.md")
        self.assertIn("unavailable: 2026-W48 (missing)", message)


def _raise_for(name: str, exc: BaseException, original):
    """Wrap a Path method so it raises `exc` for paths whose name is `name`."""

    def wrapper(path: Path, *args, **kwargs):
        if path.name == name:
            raise exc
        return original(path, *args, **kwargs)

    return wrapper


class TestFilesystemErrors(FreshnessCase):
    """REV-001: metadata and path-resolution errors become controlled gate diagnostics."""

    def denied(self) -> PermissionError:
        return PermissionError(errno.EACCES, "Permission denied")

    def test_default_mode_metadata_error(self) -> None:
        self.write(*NOV_2026)
        wrapped = _raise_for("2026-W47.md", self.denied(), Path.lstat)
        with mock.patch.object(dp.Path, "lstat", autospec=True, side_effect=wrapped):
            message = self.assert_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", message)
        self.assertIn("2026-W47 (metadata error: Permission denied)", message)

    def test_default_mode_signals_is_a_file(self) -> None:
        self.signals.rmdir()
        self.signals.write_text("not a directory\n", encoding="utf-8")
        message = self.assert_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", message)
        self.assertIn("2026-W45 (metadata error: Not a directory)", message)

    def test_default_mode_symlink_loop(self) -> None:
        self.signals.rmdir()
        self.signals.symlink_to(self.signals)
        message = self.assert_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", message)
        self.assertIn("2026-W45 (metadata error: Too many levels of symbolic links)", message)

    def test_default_mode_invalid_path_bytes(self) -> None:
        with self.assertRaises(dp.DigestGateError) as ctx:
            dp.select_month_digests(self.root / "bad\x00dir", TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", str(ctx.exception))
        self.assertIn("2026-W45 (metadata error: ValueError)", str(ctx.exception))

    def test_explicit_mode_metadata_error(self) -> None:
        self.write(*NOV_2026)
        wrapped = _raise_for("2026-W45.md", self.denied(), Path.lstat)
        with mock.patch.object(dp.Path, "lstat", autospec=True, side_effect=wrapped):
            message = self.assert_blocked(
                TODAY_FOR_NOV_2026, digest_file=self.signals / "2026-W45.md"
            )
        self.assertIn("target month 2026-11", message)
        self.assertIn("failed: metadata error: Permission denied", message)

    def test_explicit_mode_invalid_path_bytes(self) -> None:
        message = self.assert_blocked(
            TODAY_FOR_NOV_2026, digest_file=self.root / "bad\x00dir" / "2026-W45.md"
        )
        self.assertIn("target month 2026-11", message)
        self.assertIn("failed: metadata error: ValueError", message)

    def test_explicit_mode_path_resolution_errors(self) -> None:
        self.write(*NOV_2026)
        cases = {
            "oserror": (
                OSError(errno.ELOOP, "Too many levels of symbolic links"),
                "path resolution error: Too many levels of symbolic links",
            ),
            "runtimeerror": (RuntimeError("Symlink loop"), "path resolution error: RuntimeError"),
            "valueerror": (ValueError("embedded null"), "path resolution error: ValueError"),
        }
        for label, (exc, expected) in cases.items():
            with self.subTest(case=label):
                wrapped = _raise_for("signals", exc, Path.resolve)
                with mock.patch.object(dp.Path, "resolve", autospec=True, side_effect=wrapped):
                    message = self.assert_blocked(
                        TODAY_FOR_NOV_2026, digest_file=self.signals / "2026-W45.md"
                    )
                self.assertIn("target month 2026-11", message)
                self.assertIn(expected, message)

    def test_main_reports_metadata_error_in_both_modes(self) -> None:
        self.signals.rmdir()
        self.signals.write_text("not a directory\n", encoding="utf-8")
        for extra in ((), ("--digest-file", str(self.signals / "2026-W45.md"))):
            with self.subTest(extra=extra):
                _, stderr = self.run_main_blocked(TODAY_FOR_NOV_2026, *extra)
                self.assertIn("target month 2026-11", stderr)
                self.assertIn("metadata error: Not a directory", stderr)
                self.assertNotIn("Traceback", stderr)


class TestMainStopsAtGate(FreshnessCase):
    """F09/F10: real main() blocks before any downstream step, writes nothing."""

    def test_f09_default_mode_partial_month(self) -> None:
        self.write(*NOV_2026[:-1], "2026-W31")
        _, stderr = self.run_main_blocked(TODAY_FOR_NOV_2026)
        self.assertIn("target month 2026-11", stderr)
        self.assertIn("unavailable: 2026-W49 (missing)", stderr)

    def test_f09_explicit_mode_stale_file(self) -> None:
        self.write(*NOV_2026, "2026-W31")
        _, stderr = self.run_main_blocked(
            TODAY_FOR_NOV_2026, "--digest-file", str(self.signals / "2026-W31.md")
        )
        self.assertIn("'2026-W31.md' is not one of the expected digests", stderr)

    def test_f09_explicit_mode_fresh_file_partial_set(self) -> None:
        self.write(*NOV_2026[:2])
        _, stderr = self.run_main_blocked(
            TODAY_FOR_NOV_2026, "--digest-file", str(self.signals / "2026-W45.md")
        )
        self.assertIn("2026-W47 (missing)", stderr)

    def test_f09_explicit_mode_relative_path_partial_set(self) -> None:
        self.write(*NOV_2026[:-1])
        scripts = self.root / "scripts"
        scripts.mkdir()
        original_cwd = os.getcwd()
        with contextlib.chdir(scripts):
            _, stderr = self.run_main_blocked(
                TODAY_FOR_NOV_2026, "--digest-file", "../signals/2026-W47.md"
            )
        self.assertEqual(os.getcwd(), original_cwd)
        self.assertIn("target month 2026-11", stderr)
        self.assertIn("unavailable: 2026-W49 (missing)", stderr)

    def test_f09_explicit_mode_invalid_week(self) -> None:
        self.write(*NOV_2026)
        _, stderr = self.run_main_blocked(
            TODAY_FOR_NOV_2026, "--digest-file", str(self.signals / "2026-W99.md")
        )
        self.assertIn("not a valid ISO week", stderr)

    def test_f10_production_cli_blocks_without_writing(self) -> None:
        # Real subprocess with the real UTC clock. signals/ holds no digest at all, and
        # every calendar month has at least four Mondays, so no prior month can be
        # complete regardless of the date the test runs on.
        self.assertEqual(list(self.signals.iterdir()), [])
        self.assertTrue(all(len(dp.expected_week_labels(2026, m)) >= 4 for m in range(1, 13)))
        (self.root / "predictions" / "SENTINEL.md").write_text("sentinel\n", encoding="utf-8")
        before = _snapshot(self.root)
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        out_dir = self.root / "out"
        with mock.patch.dict(os.environ, env, clear=True):
            result = run_cli(
                "draft_prediction.py", "--repo-root", str(self.root), "--out", str(out_dir)
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("digest freshness gate blocked drafting", result.stderr)
        self.assertIn("(missing)", result.stderr)
        self.assertNotIn("ANTHROPIC_API_KEY", result.stderr)
        self.assertNotIn("INFO:", result.stderr)
        self.assertFalse(out_dir.exists())
        self.assertEqual(_snapshot(self.root), before)


class TestWorkflowRouting(unittest.TestCase):
    """F11: static checks that both workflow modes go through the same gated script."""

    WORKFLOW = REPO_ROOT / ".github" / "workflows" / "draft-prediction.yml"

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = cls.WORKFLOW.read_text(encoding="utf-8")
        cls.steps = cls._steps(cls.text)

    @staticmethod
    def _steps(text: str) -> dict[str, str]:
        steps: dict[str, str] = {}
        name, lines = None, []
        for line in text.splitlines():
            if line.startswith("      - name: "):
                if name:
                    steps[name] = "\n".join(lines)
                name, lines = line.removeprefix("      - name: ").strip(), [line]
            elif name:
                lines.append(line)
        if name:
            steps[name] = "\n".join(lines)
        return steps

    def test_f11_single_gated_invocation_for_both_modes(self) -> None:
        self.assertEqual(self.text.count("uv run draft_prediction.py"), 1)
        draft = self.steps["Draft prediction"]
        self.assertIn('uv run draft_prediction.py "${args[@]}"', draft)
        self.assertIn('args+=(--digest-file "../signals/$INPUT_DIGEST_FILE")', draft)
        self.assertNotIn("if:", draft)

    def test_f11_inputs_are_data_not_script_source(self) -> None:
        draft = self.steps["Draft prediction"]
        env_part, run_part = draft.split("        run: |", 1)
        self.assertNotIn("${{", run_part)
        self.assertIn("INPUT_ACTIVATION: ${{ github.event.inputs.activation || '1' }}", env_part)
        self.assertIn("INPUT_DIGEST_FILE: ${{ github.event.inputs.digest_file }}", env_part)

    def test_f11_blocked_run_cannot_reach_pr_creation(self) -> None:
        self.assertNotIn("continue-on-error", self.text)
        for status_fn in ("always()", "failure()", "cancelled()"):
            self.assertNotIn(status_fn, self.text)
        self.assertNotIn("if:", self.steps["Check prediction was written"])
        self.assertIn("if: steps.check.outputs.has_prediction == 'true'", self.steps["Open PR"])

    def test_f11_triggers_and_permissions_unchanged(self) -> None:
        self.assertIn("    - cron: '0 9 1 * *'", self.text)
        self.assertIn("  workflow_dispatch:\n    inputs:\n      activation:", self.text)
        self.assertIn("      digest_file:", self.text)
        self.assertIn("permissions:\n  contents: write\n  pull-requests: write\n", self.text)


if __name__ == "__main__":
    unittest.main()
