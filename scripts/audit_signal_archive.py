"""Audit the availability and top-level metadata of archived weekly signal files.

Read-only, offline, metadata-only. For every ISO week label in an explicit
inclusive range, reports whether the supplied directory holds the direct raw
file `YYYY-Www-raw.json` and the Markdown digest `YYYY-Www.md`, and checks the
raw file's top-level aggregate fields. It never lists the directory, never
follows symlinks (in the archive path or for the files), and never writes
anything.

Reading versus inspecting: the bytes of each expected file are read in full,
because UTF-8 validity, emptiness and JSON syntax can only be checked that way,
and the raw JSON is parsed as a whole. Only the top-level aggregate fields are
then inspected; `signals` is used only for its type and length. Entry content,
identifiers, source names and Markdown text are never inspected, and no record
content or exception text is emitted: output carries only file names, status and
reason codes, the aggregate values, and the `week` and `fetched_at` values when
they pass validation.

What it does NOT establish:
- Canonical provenance. The directory is reported exactly as supplied; whether
  it matches a pinned repository tree must be established separately.
- Source coverage. The legacy `sources_scanned` field counts sources that
  returned a nonempty list, so a successful-but-empty source and a failed
  source are indistinguishable. Attempted, successful-empty and failed source
  states and the configured-source denominator are therefore always reported
  as unknown. A present, metadata-consistent pair is not verified in content
  or coverage.
- Content validity of the Markdown digest (only readable nonempty UTF-8).
- Protection against the archive path being changed while the audit runs; the
  path is checked once, up front.

Usage:
    cd scripts
    uv run audit_signal_archive.py --archive-dir ../signals --start 2026-W21 --end 2026-W52

Exit status: 0 when the audit ran (missing or invalid weeks are reported in the
JSON on stdout); 2 for an invalid range or archive directory (stderr only).
"""

import argparse
import json
import os
import re
import stat
import sys
from datetime import UTC, date, datetime, timedelta

REPORT_SCHEMA = "mpl-signal-archive-audit/1"
WEEK_LABEL_RE = re.compile(r"([0-9]{4})-W([0-9]{2})")
# Extended-format ISO-8601 date-time with a "T" separator, seconds, optional 1-6
# fraction digits and a mandatory "Z" or +HH:MM/-HH:MM offset. ASCII digits only.
_DATE_TIME = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?P<hour>[0-9]{2}):[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?"
TIMESTAMP_RE = re.compile(_DATE_TIME + r"(?:Z|[+-](?P<off_h>[0-9]{2}):(?P<off_m>[0-9]{2}))")
NAIVE_TIMESTAMP_RE = re.compile(_DATE_TIME)
COUNT_FIELDS = ("sources_scanned", "total_fetched", "new_signals")
OPEN_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)

LIMITATIONS = (
    "archive_dir is reported as supplied; canonical provenance is not asserted",
    "reported_nonempty_sources is the legacy sources_scanned count of sources that "
    "returned a nonempty list; it is not an attempt, success or coverage count",
    "attempted, successful-empty and failed source states and the configured-source "
    "denominator are not recorded in this schema and are reported as unknown",
    "a present, metadata-consistent pair is not verified in content or coverage",
    "file bytes are read to check UTF-8 and JSON syntax, but only top-level aggregate "
    "fields are inspected; entry content, identifiers, source names and Markdown text "
    "are not inspected or emitted",
)


class InvocationError(Exception):
    """Invalid range or archive directory; reported on stderr with exit status 2."""


def parse_week_label(text: str) -> tuple[int, int]:
    """Parse a canonical ASCII YYYY-Www label naming a real ISO week."""
    m = WEEK_LABEL_RE.fullmatch(text)
    if not m:
        raise ValueError("not a canonical YYYY-Www ISO week label")
    year, week = int(m.group(1)), int(m.group(2))
    try:
        if year < 1:
            raise ValueError
        date.fromisocalendar(year, week, 1)
    except ValueError:
        raise ValueError("not a real ISO week") from None
    return year, week


def week_argument(text: str) -> tuple[int, int]:
    try:
        return parse_week_label(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def week_label(d: date) -> str:
    iso = d.isocalendar()
    return f"{iso.year:04d}-W{iso.week:02d}"


def expected_mondays(start: tuple[int, int], end: tuple[int, int]) -> list[date]:
    """Mondays of every ISO week from start through end inclusive, chronologically."""
    first = date.fromisocalendar(*start, 1)
    last = date.fromisocalendar(*end, 1)
    if first > last:
        raise InvocationError("range start is after range end")
    # Count first, so no date past `last` is ever computed (9999-W52 is the maximum).
    count = (last - first).days // 7 + 1
    return [first + timedelta(weeks=i) for i in range(count)]


def check_archive_dir(path: str) -> str:
    """Return the absolute archive path after checking it holds no symlink anywhere.

    The path is walked one component at a time from the root (absolute paths) or
    the physical working directory (relative paths). Every named component, the
    final one and all ancestors, must be a real directory checked with lstat(),
    so a symlink cannot be reached through a parent, a trailing "/" or a "/."
    suffix. "." and empty components are skipped. ".." steps to the parent of a
    component already verified to be a real directory, so lexical and actual
    resolution agree ("link/.." is rejected at "link").
    """
    if not path:
        raise InvocationError("archive directory is empty")
    try:
        current = os.sep if os.path.isabs(path) else os.getcwd()
    except OSError:
        raise InvocationError("working directory could not be read") from None
    parts = [part for part in path.split(os.sep) if part not in ("", ".")]
    for index, part in enumerate(parts):
        if part == "..":
            current = os.path.dirname(current)
            continue
        current = os.path.join(current, part)
        try:
            mode = os.lstat(current).st_mode
        except FileNotFoundError:
            raise InvocationError("archive directory does not exist") from None
        except (OSError, ValueError):
            raise InvocationError("archive directory metadata could not be read") from None
        if stat.S_ISLNK(mode):
            if index == len(parts) - 1:
                raise InvocationError("archive directory is a symlink")
            raise InvocationError("archive directory path contains a symlinked ancestor")
        if not stat.S_ISDIR(mode):
            raise InvocationError("archive directory is not a directory")
    return current


def read_regular_file(path: str) -> tuple[str, str | None, bytes | None]:
    """Return (status, reason, data) for a direct regular file without following links.

    status is one of: absent, readable, invalid, unreadable.
    """
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        return "absent", None, None
    except (OSError, ValueError):
        return "unreadable", "metadata_error", None
    if stat.S_ISLNK(mode):
        return "invalid", "symlink", None
    if not stat.S_ISREG(mode):
        return "invalid", "not_regular_file", None
    try:
        fd = os.open(path, OPEN_FLAGS)
    except OSError:
        return "unreadable", "open_error", None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return "invalid", "not_regular_file", None
        chunks = []
        while chunk := os.read(fd, 1 << 16):
            chunks.append(chunk)
    except OSError:
        return "unreadable", "read_error", None
    finally:
        os.close(fd)
    return "readable", None, b"".join(chunks)


def decode_text(data: bytes) -> tuple[str | None, str | None]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, "invalid_utf8"
    if not text.strip():
        return None, "empty"
    return text, None


def _reject_constant(_: str) -> None:
    raise ValueError("non-finite number")


def check_file(path: str, *, parse_json: bool) -> tuple[dict, object]:
    """File availability entry plus the parsed JSON root (raw files only)."""
    status, reason, data = read_regular_file(path)
    root = None
    if status == "readable":
        text, reason = decode_text(data)
        status = "invalid" if reason else "valid"
        if text is not None and parse_json:
            try:
                root = json.loads(text, parse_constant=_reject_constant)
            except (ValueError, RecursionError):
                status, reason = "invalid", "malformed_json"
            else:
                if not isinstance(root, dict):
                    status, reason, root = "invalid", "root_not_object", None
    return {"status": status, "reason": reason}, root


def _count(root: dict, field: str, issues: list[str]) -> int | None:
    if field not in root:
        issues.append(f"{field}_missing")
        return None
    value = root[field]
    if isinstance(value, bool):
        issues.append(f"{field}_boolean")
    elif not isinstance(value, int):
        issues.append(f"{field}_not_integer")
    elif value < 0:
        issues.append(f"{field}_negative")
    else:
        return value
    return None


def _is_real_week(label: str) -> bool:
    try:
        parse_week_label(label)
    except ValueError:
        return False
    return True


def check_metadata(root: dict | None, label: str) -> dict:
    """Validate top-level aggregate fields; never inspects signal entries."""
    meta: dict = {
        "status": "not_available",
        "week": None,
        "week_matches_filename": None,
        "fetched_at": None,
        "fetched_at_utc": None,
        "fetched_at_utc_iso_week": None,
        "fetched_at_utc_week_matches_filename": None,
        "reported_nonempty_sources": None,
        "total_fetched": None,
        "new_signals": None,
        "signals_length": None,
        "new_signals_matches_signals_length": None,
        "new_signals_within_total_fetched": None,
        "source_coverage": "unknown",
        "attempted_sources": None,
        "successful_empty_sources": None,
        "failed_sources": None,
        "configured_source_denominator": None,
        "issues": [],
    }
    if root is None:
        return meta
    issues: list[str] = []

    if "week" not in root:
        issues.append("week_missing")
    elif not isinstance(root["week"], str) or not WEEK_LABEL_RE.fullmatch(root["week"]):
        issues.append("week_not_canonical")
    elif not _is_real_week(root["week"]):
        issues.append("week_not_real_iso_week")
    else:
        meta["week"] = root["week"]
        meta["week_matches_filename"] = root["week"] == label
        if not meta["week_matches_filename"]:
            issues.append("week_filename_mismatch")

    if "fetched_at" not in root:
        issues.append("fetched_at_missing")
    elif not isinstance(root["fetched_at"], str) or not root["fetched_at"].isascii():
        issues.append("fetched_at_invalid")
    elif not (ts := TIMESTAMP_RE.fullmatch(root["fetched_at"])):
        if NAIVE_TIMESTAMP_RE.fullmatch(root["fetched_at"]):
            issues.append("fetched_at_not_timezone_aware")
        else:
            issues.append("fetched_at_invalid")
    elif int(ts["hour"]) > 23 or int(ts["off_h"] or 0) > 23 or int(ts["off_m"] or 0) > 59:
        # fromisoformat() would roll 24:00:00 or a +05:60 offset over silently.
        issues.append("fetched_at_impossible_date_time")
    else:
        try:
            parsed = datetime.fromisoformat(root["fetched_at"])
        except ValueError:
            issues.append("fetched_at_impossible_date_time")
        else:
            if parsed.utcoffset() is None:
                issues.append("fetched_at_not_timezone_aware")
            else:
                try:
                    utc = parsed.astimezone(UTC)
                except (OverflowError, ValueError):
                    issues.append("fetched_at_invalid")
                else:
                    meta["fetched_at"] = root["fetched_at"]
                    meta["fetched_at_utc"] = utc.isoformat()
                    meta["fetched_at_utc_iso_week"] = week_label(utc.date())
                    matches = meta["fetched_at_utc_iso_week"] == label
                    meta["fetched_at_utc_week_matches_filename"] = matches
                    if not matches:
                        issues.append("fetched_at_utc_week_mismatch")

    counts = {field: _count(root, field, issues) for field in COUNT_FIELDS}
    meta["reported_nonempty_sources"] = counts["sources_scanned"]
    meta["total_fetched"] = counts["total_fetched"]
    meta["new_signals"] = counts["new_signals"]

    if "signals" not in root:
        issues.append("signals_missing")
    elif not isinstance(root["signals"], list):
        issues.append("signals_not_array")
    else:
        meta["signals_length"] = len(root["signals"])

    if meta["new_signals"] is not None and meta["signals_length"] is not None:
        meta["new_signals_matches_signals_length"] = meta["new_signals"] == meta["signals_length"]
        if not meta["new_signals_matches_signals_length"]:
            issues.append("new_signals_signals_length_mismatch")
    if meta["new_signals"] is not None and meta["total_fetched"] is not None:
        meta["new_signals_within_total_fetched"] = meta["new_signals"] <= meta["total_fetched"]
        if not meta["new_signals_within_total_fetched"]:
            issues.append("new_signals_exceeds_total_fetched")

    meta["issues"] = issues
    meta["status"] = "issues" if issues else "consistent"
    return meta


def pair_status(raw: str, markdown: str) -> str:
    if raw == "valid" and markdown == "valid":
        return "present"
    if raw == "absent" and markdown == "absent":
        return "missing"
    if raw == "valid" and markdown == "absent":
        return "raw_only"
    if raw == "absent" and markdown == "valid":
        return "markdown_only"
    return "invalid"


def audit(archive_dir: str, start: tuple[int, int], end: tuple[int, int]) -> dict:
    mondays = expected_mondays(start, end)
    directory = check_archive_dir(archive_dir)
    weeks = []
    for monday in mondays:
        label = week_label(monday)
        raw_name, md_name = f"{label}-raw.json", f"{label}.md"
        raw, root = check_file(os.path.join(directory, raw_name), parse_json=True)
        markdown, _ = check_file(os.path.join(directory, md_name), parse_json=False)
        weeks.append(
            {
                "label": label,
                "monday": monday.isoformat(),
                "raw": {"filename": raw_name, **raw},
                "markdown": {"filename": md_name, **markdown},
                "pair_status": pair_status(raw["status"], markdown["status"]),
                "metadata": check_metadata(root, label),
            }
        )

    pair_counts = {
        key: sum(w["pair_status"] == key for w in weeks)
        for key in ("present", "raw_only", "markdown_only", "missing", "invalid")
    }
    summary = {
        "expected_weeks": len(weeks),
        "pairs": pair_counts,
        "raw_valid": sum(w["raw"]["status"] == "valid" for w in weeks),
        "markdown_valid": sum(w["markdown"]["status"] == "valid" for w in weeks),
        "metadata_consistent": sum(w["metadata"]["status"] == "consistent" for w in weeks),
        "metadata_with_issues": sum(w["metadata"]["status"] == "issues" for w in weeks),
        "all_expected_pairs_present": pair_counts["present"] == len(weeks),
        "source_coverage": "unknown",
    }
    return {
        "schema": REPORT_SCHEMA,
        "archive_dir": archive_dir,
        "archive_provenance": "supplied directory; canonical status not asserted",
        "range": {"start": weeks[0]["label"], "end": weeks[-1]["label"]},
        "summary": summary,
        "weeks": weeks,
        "limitations": list(LIMITATIONS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--archive-dir", required=True, help="Local archive directory to audit")
    parser.add_argument(
        "--start", required=True, type=week_argument, help="First ISO week (YYYY-Www)"
    )
    parser.add_argument(
        "--end", required=True, type=week_argument, help="Last ISO week, inclusive (YYYY-Www)"
    )
    args = parser.parse_args(argv)
    try:
        report = audit(args.archive_dir, args.start, args.end)
    except InvocationError as exc:
        print(f"audit_signal_archive: error: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
