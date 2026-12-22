"""Offline regression tests for scripts/validate_patterns.py (matrix T08-T11)."""

import tempfile
import unittest
from pathlib import Path

from _helpers import PATTERN_FIELDS, PATTERN_SECTIONS, load_script_module, run_cli, write_pattern

vpat = load_script_module("validate_patterns")
CLI = "validate_patterns.py"


class PatternFixtureCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TestValidPattern(PatternFixtureCase):
    """T08: a well-formed synthetic pattern passes."""

    def test_t08_valid_pattern_has_no_errors(self) -> None:
        self.assertEqual(vpat.validate_file(write_pattern(self.dir)), [])

    def test_t08_valid_pattern_cli_exits_zero(self) -> None:
        write_pattern(self.dir)
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All 1 pattern file(s) valid.", result.stdout)


class TestPatternRequiredMetadata(PatternFixtureCase):
    """T09: each required metadata field removed independently is reported."""

    def test_t09_required_field_list_matches_schema(self) -> None:
        self.assertEqual(list(PATTERN_FIELDS), vpat.REQUIRED_FIELDS)

    def test_t09_each_missing_field_is_reported(self) -> None:
        for field in vpat.REQUIRED_FIELDS:
            with self.subTest(field=field):
                path = write_pattern(self.dir, omit_fields=(field,))
                self.assertEqual(vpat.validate_file(path), [f"Missing required field: '{field}'"])


class TestPatternSyntaxAndSections(PatternFixtureCase):
    """T10: filename, H1, Status, date formats and required sections."""

    def test_t10_invalid_filename_rejected(self) -> None:
        path = write_pattern(self.dir, name="synthetic-fixture.md")
        self.assertEqual(
            vpat.validate_file(path),
            ["Filename 'synthetic-fixture.md' does not match NN-pattern-name.md"],
        )

    def test_t10_invalid_h1_rejected(self) -> None:
        path = write_pattern(self.dir, h1="# Synthetic fixture pattern")
        self.assertEqual(vpat.validate_file(path), ["H1 heading must start with '# Pattern:'"])

    def test_t10_invalid_status_rejected(self) -> None:
        path = write_pattern(self.dir, fields={"Status": "experimental"})
        errors = vpat.validate_file(path)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'Status' must be active|retired|provisional", errors[0])

    def test_t10_status_with_pipe_annotation_accepted(self) -> None:
        for status in sorted(vpat.VALID_STATUS):
            with self.subTest(status=status):
                path = write_pattern(
                    self.dir, fields={"Status": f"{status} | synthetic annotation"}
                )
                self.assertEqual(vpat.validate_file(path), [])

    def test_t10_invalid_date_formats_rejected(self) -> None:
        # Regex shape check only; not calendar validation.
        for field in ("Added", "Last revised"):
            with self.subTest(field=field):
                path = write_pattern(self.dir, fields={field: "15-01-2026"})
                self.assertEqual(
                    vpat.validate_file(path),
                    [f"'{field}' must be YYYY-MM-DD, got: '15-01-2026'"],
                )

    def test_t10_each_missing_section_is_reported(self) -> None:
        self.assertEqual(list(PATTERN_SECTIONS), vpat.REQUIRED_SECTIONS)
        for section in vpat.REQUIRED_SECTIONS:
            with self.subTest(section=section):
                path = write_pattern(self.dir, omit_sections=(section,))
                self.assertEqual(
                    vpat.validate_file(path), [f"Missing required section: '{section}'"]
                )


class TestPatternCli(PatternFixtureCase):
    """T11: CLI argument handling and TEMPLATE.md exclusion."""

    def test_t11_template_is_excluded(self) -> None:
        (self.dir / "TEMPLATE.md").write_text("# not a valid pattern\n", encoding="utf-8")
        write_pattern(self.dir)
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All 1 pattern file(s) valid.", result.stdout)

    def test_t11_template_only_directory_succeeds(self) -> None:
        (self.dir / "TEMPLATE.md").write_text("# not a valid pattern\n", encoding="utf-8")
        result = run_cli(CLI, str(self.dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TEMPLATE.md excluded", result.stdout)

    def test_t11_missing_argument_fails(self) -> None:
        result = run_cli(CLI)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stderr)

    def test_t11_non_directory_fails(self) -> None:
        result = run_cli(CLI, str(self.dir / "does-not-exist"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a directory", result.stderr)

    def test_t11_invalid_file_fails_cli(self) -> None:
        write_pattern(self.dir, omit_fields=("Added",))
        result = run_cli(CLI, str(self.dir))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "ERROR [99-synthetic-fixture.md]: Missing required field: 'Added'", result.stderr
        )


if __name__ == "__main__":
    unittest.main()
