"""Repository-level guards (matrix T12-T13). Offline; nothing is executed remotely."""

import hashlib
import unittest

from _helpers import REPO_ROOT, run_cli

PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publish-prediction.yml"

# Git blob SHA-1 of the inert publication workflow approved in MPL-R02-1 (PR #47).
# This is a change detector for that one file, not a proof that no other
# publication path exists. Intentionally changing the hold requires a separately
# owner-approved update to this constant.
APPROVED_PUBLISH_WORKFLOW_BLOB = "a64fb490db8cf29bf51189ed120d212b87bd4711"


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode()
    return hashlib.sha1(header + data).hexdigest()


class TestPublicationHold(unittest.TestCase):
    """T12: the R02-1 inert publication workflow is byte-for-byte unchanged."""

    def test_t12_blob_helper_matches_git_empty_blob(self) -> None:
        self.assertEqual(git_blob_sha1(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_t12_publication_workflow_matches_approved_blob(self) -> None:
        actual = git_blob_sha1(PUBLISH_WORKFLOW.read_bytes())
        self.assertEqual(
            actual,
            APPROVED_PUBLISH_WORKFLOW_BLOB,
            "publish-prediction.yml differs from the approved MPL-R02-1 inert workflow; "
            "changing the publication hold requires explicit owner authorization.",
        )


class TestCanonicalTree(unittest.TestCase):
    """T13: the real validators still pass against the unchanged canonical trees."""

    def test_t13_canonical_predictions_validate(self) -> None:
        result = run_cli("validate_predictions.py", str(REPO_ROOT / "predictions"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"All \d+ prediction\(s\) valid\.")

    def test_t13_canonical_patterns_validate(self) -> None:
        result = run_cli("validate_patterns.py", str(REPO_ROOT / "patterns"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"All \d+ pattern file\(s\) valid\.")


if __name__ == "__main__":
    unittest.main()
