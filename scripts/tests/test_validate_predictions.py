"""Offline regression tests for scripts/validate_predictions.py (matrix T01-T07)."""

import tempfile
import unittest
from pathlib import Path

from _helpers import PREDICTION_FIELDS, load_script_module, run_cli, write_prediction

vp = load_script_module("validate_predictions")
CLI = "validate_predictions.py"
STEM = "PREDICTION-20260115-0001"


class PredictionFixtureCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TestValidPrediction(PredictionFixtureCase):
    """T01: a well-formed synthetic prediction passes."""

    def test_t01_valid_prediction_has_no_errors(self) -> None:
        path = write_prediction(self.dir, STEM)
        self.assertEqual(vp.validate_file(path), [])

    def test_t01_valid_prediction_cli_exits_zero(self) -> None:
        write_prediction(self.dir, STEM)
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All 1 prediction(s) valid.", result.stdout)


class TestPredictionRequiredFields(PredictionFixtureCase):
    """T02: each required field removed independently yields its specific error."""

    def test_t02_required_field_list_matches_schema(self) -> None:
        self.assertEqual(list(PREDICTION_FIELDS), vp.REQUIRED_FIELDS)

    def test_t02_each_missing_required_field_is_reported(self) -> None:
        for field in vp.REQUIRED_FIELDS:
            with self.subTest(field=field):
                path = write_prediction(self.dir, STEM, omit_fields=(field,))
                self.assertEqual(vp.validate_file(path), [f"Missing required field: '{field}'"])


class TestPredictionSyntaxAndVocabulary(PredictionFixtureCase):
    """T03: filename, H1, Created format and controlled vocabularies."""

    def test_t03_invalid_filename_rejected(self) -> None:
        stem = "PREDICTION-20260115-1"
        path = write_prediction(self.dir, stem)
        self.assertEqual(
            vp.validate_file(path),
            [f"Filename '{stem}.md' does not match PREDICTION-YYYYMMDD-NNNN.md"],
        )

    def test_t03_mismatched_h1_rejected(self) -> None:
        path = write_prediction(self.dir, STEM, h1="# PREDICTION-20260115-0999")
        self.assertEqual(vp.validate_file(path), [f"H1 heading must be '# {STEM}'"])

    def test_t03_invalid_field_values_rejected(self) -> None:
        # Format/vocabulary checks only: DATE_RE and WINDOW_RE are regex shape
        # checks, not calendar or chronological validation.
        cases = {
            "Created": ("2026/01/15", "'Created' must be YYYY-MM-DD"),
            "Pattern": ("not-a-pattern", "'Pattern' value 'not-a-pattern' not in allowed"),
            "Predicted window": ("2026-Q2 to 2026-Q4", "'Predicted window' must match"),
            "Confidence": ("certain", "'Confidence' must be low|medium|high"),
            "Status": ("pending", "'Status' must be one of"),
        }
        for field, (value, expected) in cases.items():
            with self.subTest(field=field, value=value):
                path = write_prediction(self.dir, STEM, fields={field: value})
                errors = vp.validate_file(path)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(expected, errors[0])
                self.assertIn(value, errors[0])

    def test_t03_each_allowed_vocabulary_value_accepted(self) -> None:
        allowed = {
            "Pattern": sorted(vp.VALID_PATTERNS),
            "Confidence": sorted(vp.VALID_CONFIDENCE),
            "Status": sorted(vp.VALID_STATUS),
        }
        for field, values in allowed.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    path = write_prediction(self.dir, STEM, fields={field: value})
                    self.assertEqual(vp.validate_file(path), [])


class TestPredictionRequiredSections(PredictionFixtureCase):
    """T04: each required section omitted independently is reported."""

    def test_t04_each_missing_section_is_reported(self) -> None:
        self.assertEqual(vp.REQUIRED_SECTIONS, ["## Reasoning", "## Sources", "## Addenda"])
        for section in vp.REQUIRED_SECTIONS:
            with self.subTest(section=section):
                path = write_prediction(self.dir, STEM, omit_sections=(section,))
                self.assertEqual(vp.validate_file(path), [f"Missing required section: '{section}'"])


class TestSequenceCollision(PredictionFixtureCase):
    """T05/T06: merged-tree simulation of the existing cross-file NNNN check."""

    FIRST = "PREDICTION-20260115-0042"
    SECOND = "PREDICTION-20260301-0042"

    def test_t05_duplicate_sequence_fails_cli_and_names_both_files(self) -> None:
        for stem in (self.FIRST, self.SECOND):
            path = write_prediction(self.dir, stem)
            self.assertEqual(vp.validate_file(path), [], "fixture must be individually valid")
        result = run_cli(CLI, str(self.dir))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Duplicate sequence number 0042", result.stderr)
        self.assertIn(f"{self.FIRST}.md", result.stderr)
        self.assertIn(f"{self.SECOND}.md", result.stderr)

    def test_t06_distinct_sequences_pass_cli(self) -> None:
        write_prediction(self.dir, self.FIRST)
        write_prediction(self.dir, "PREDICTION-20260301-0043")
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All 2 prediction(s) valid.", result.stdout)


class TestPredictionCli(PredictionFixtureCase):
    """T07: CLI argument handling and TEMPLATE.md exclusion."""

    def test_t07_template_is_excluded(self) -> None:
        (self.dir / "TEMPLATE.md").write_text("# not a valid prediction\n", encoding="utf-8")
        write_prediction(self.dir, STEM)
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All 1 prediction(s) valid.", result.stdout)

    def test_t07_template_only_directory_succeeds(self) -> None:
        (self.dir / "TEMPLATE.md").write_text("# not a valid prediction\n", encoding="utf-8")
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TEMPLATE.md excluded", result.stdout)

    def test_t07_missing_argument_fails(self) -> None:
        result = run_cli(CLI)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stderr)

    def test_t07_non_directory_fails(self) -> None:
        result = run_cli(CLI, str(self.dir / "does-not-exist"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a directory", result.stderr)

    def test_t07_invalid_file_fails_cli(self) -> None:
        write_prediction(self.dir, STEM, omit_fields=("Falsifier",))
        result = run_cli(CLI, str(self.dir))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"ERROR [{STEM}.md]: Missing required field: 'Falsifier'", result.stderr)


if __name__ == "__main__":
    unittest.main()
