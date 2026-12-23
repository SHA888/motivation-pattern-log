"""Draft a prediction from a month of signal digests.

Reads every signals/YYYY-Www.md digest whose ISO-week Monday falls in the prior
calendar month (UTC), ranks candidate patterns by how many of those weeks
activated them, and calls the Claude API to produce one prediction file in the
repo schema. Output goes to stdout by default; redirect or use --out to write
directly.

Freshness gate (fail-closed): every weekly digest expected for the prior month
must exist in signals/ as a regular, readable, non-empty UTF-8 file, or the
script exits nonzero before ranking, context loading, sequence allocation or any
API call. There is no fallback to an older digest. --digest-file narrows the
input to one of those expected files and passes the same gate; it cannot select
an older, future or out-of-tree file. The gate checks file availability only,
not source coverage or content quality.

Usage:
    cd scripts
    uv run --env-file ../.env draft_prediction.py
    uv run --env-file ../.env draft_prediction.py --digest-file ../signals/YYYY-Www.md
    uv run --env-file ../.env draft_prediction.py --activation 2 --out ../predictions/

Environment:
    ANTHROPIC_API_KEY  required
    ANTHROPIC_MODEL    optional, overrides --model default
"""

import argparse
import calendar
import os
import re
import stat
import sys
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

import anthropic

DEFAULT_MODEL = "claude-sonnet-4-6"

VALID_PATTERNS = {
    "status-in-transgressive-subculture",
    "grievance-and-humiliation-reversal",
    "curiosity-past-the-fence",
    "boredom-with-asymmetric-leverage",
    "craft-and-peer-recognition",
    "ideology-faith-nation",
    "coercion-and-desperation",
}

SYSTEM_PROMPT = """\
You are a prediction-drafting assistant for a cybersecurity motivation-pattern research log.

Your task: given a signal digest and the framework context, write ONE complete, falsifiable
prediction file in the exact schema required by the repository.

## SCHEMA (reproduce exactly, including all fields and section headers)

# PREDICTION-{DATE}-{NNNN}

- **Created:** {YYYY-MM-DD}
- **Pattern:** {slug}
- **Substrate:** {specific named system/network/industry — not generic terms like "AI agents"}
- **Leading indicator observed:** {what was actually seen, with reference to the digest signals}
- **Predicted window:** {YYYY-Qn through YYYY-Qn}
- **Predicted shape:** {one concrete paragraph, specific enough to score later}
- **Falsifier:** {one specific observable that, if it occurred, would make this prediction wrong}
- **Confidence:** {low | medium | high}
- **Status:** open

## Reasoning

{One to three paragraphs. State the inference chain: why this pattern, why this substrate,
why this window. Acknowledge what would have to be true for the prediction to fail.
No marketing language.}

## Sources

- {link or signals/ reference from the digest}

## Addenda

## HARD CONSTRAINTS

1. Output ONLY the raw markdown. No commentary, no preamble, no explanation — just the file.
2. The Pattern field must be exactly one of the 7 valid slugs (listed below).
3. Substrate must be specific: name the actual system, platform, or industry vertical.
   Bad: "AI security tools". Good: "LLM-integrated IDE plugins (GitHub Copilot, Cursor, Continue)".
4. Falsifier must be a single, checkable observable — not a vague absence of events.
5. Predicted window must span at least 2 quarters and at most 6 quarters from today.
6. Confidence must reflect genuine uncertainty. Low = plausible but thin evidence.
   Medium = multiple independent signals, pattern-consistent.
   High = reserved for strong convergence.
7. Do NOT score or reference the track record of previous predictions.
8. The Addenda section must exist but be empty (no content after the header).
9. In the Sources section, any reference to a local signals/ file MUST use exactly the
   filename provided in the task prompt (e.g. "signals/2026-W21.md"). Do NOT invent
   variant filenames such as "signals/2026-W21-digest.md" or "signals/2026-W21-raw.md".

## VALID PATTERN SLUGS

- status-in-transgressive-subculture
- grievance-and-humiliation-reversal
- curiosity-past-the-fence
- boredom-with-asymmetric-leverage
- craft-and-peer-recognition
- ideology-faith-nation
- coercion-and-desperation
"""


# Canonical weekly digest filename, ASCII digits only.
DIGEST_NAME_RE = re.compile(r"([0-9]{4})-W([0-9]{2})\.md")


class DigestGateError(Exception):
    """Raised when prior-month digest inputs fail the freshness gate."""


def utc_today() -> date:
    """Current date in UTC. The only clock read; tests patch this function."""
    return datetime.now(UTC).date()


def prior_month(today: date) -> tuple[int, int]:
    """Return (year, month) of the calendar month preceding `today`."""
    year, month = today.year, today.month - 1
    if month == 0:
        year, month = year - 1, 12
    return year, month


def expected_week_labels(year: int, month: int) -> list[str]:
    """ISO week labels (YYYY-Www) for every Monday in the given calendar month.

    A week belongs to the month containing its ISO-week Monday. The ISO year can
    differ from the calendar year (e.g. Monday 2024-12-30 is 2025-W01).
    Returned in chronological order.
    """
    labels = []
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        d = date(year, month, day)
        if d.weekday() == calendar.MONDAY:
            iso = d.isocalendar()
            labels.append(f"{iso.year:04d}-W{iso.week:02d}")
    return labels


def _error_reason(kind: str, exc: Exception) -> str:
    """Short diagnostic for a filesystem error, without echoing the path."""
    detail = getattr(exc, "strerror", None) or type(exc).__name__
    return f"{kind} error: {detail}"


def digest_file_problem(path: Path) -> str | None:
    """Return why `path` is not a usable digest file, or None if it is usable.

    Metadata is read with lstat() so errors such as permission denied, symlink
    loops or invalid path bytes are reported, not mistaken for a missing file.
    """
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError) as exc:
        return _error_reason("metadata", exc)
    if stat.S_ISLNK(mode):
        return "symlink"
    if not stat.S_ISREG(mode):
        return "not a regular file"
    try:
        data = path.read_bytes()
    except OSError:
        return "unreadable"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return "not valid UTF-8"
    if not text.strip():
        return "empty"
    return None


def select_month_digests(signals_dir: Path, today: date) -> list[Path]:
    """Return the complete prior-month digest set for `today`, or raise DigestGateError."""
    year, month = prior_month(today)
    labels = expected_week_labels(year, month)
    problems = []
    for label in labels:
        reason = digest_file_problem(signals_dir / f"{label}.md")
        if reason:
            problems.append(f"{label} ({reason})")
    if problems:
        raise DigestGateError(
            f"target month {year}-{month:02d} expects {', '.join(labels)}; "
            f"unavailable: {', '.join(problems)}"
        )
    return [signals_dir / f"{label}.md" for label in labels]


def select_explicit_digest(signals_dir: Path, digest_file: Path, today: date) -> list[Path]:
    """Validate a --digest-file choice against the same gate, or raise DigestGateError."""
    year, month = prior_month(today)
    name = digest_file.name

    def blocked(reason: str) -> DigestGateError:
        return DigestGateError(f"target month {year}-{month:02d}: --digest-file {name!r} {reason}")

    m = DIGEST_NAME_RE.fullmatch(name)
    if not m:
        raise blocked("is not a canonical YYYY-Www.md name")
    try:
        date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    except ValueError:
        raise blocked("is not a valid ISO week") from None
    try:
        is_link = stat.S_ISLNK(digest_file.lstat().st_mode)
    except FileNotFoundError:
        is_link = False
    except (OSError, ValueError) as exc:
        raise blocked(f"failed: {_error_reason('metadata', exc)}") from None
    if is_link:
        raise blocked("is a symlink")
    try:
        inside = digest_file.parent.resolve() == signals_dir.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise blocked(f"failed: {_error_reason('path resolution', exc)}") from None
    if not inside:
        raise blocked(f"is not directly inside {signals_dir}")
    expected = expected_week_labels(year, month)
    if name.removesuffix(".md") not in expected:
        raise blocked(f"is not one of the expected digests ({', '.join(expected)})")
    select_month_digests(signals_dir, today)
    return [signals_dir / name]


def rank_patterns(digest_paths: list[Path]) -> tuple[list[str], Counter]:
    """Rank valid pattern slugs by how many digests activated them.

    A pattern counts at most once per digest (so the score is the number of
    weeks it activated). Ties break by first appearance, chronologically.
    """
    counts: Counter = Counter()
    order: list[str] = []
    for p in digest_paths:
        text = p.read_text(encoding="utf-8")
        seen_in_digest: set[str] = set()
        for heading in parse_activations(text):
            m = re.match(r"\s*([a-z][a-z-]+)", heading)
            slug = m.group(1) if m else ""
            if slug not in VALID_PATTERNS:
                continue
            if slug not in order:
                order.append(slug)
            if slug not in seen_in_digest:
                counts[slug] += 1
                seen_in_digest.add(slug)
    ranked = sorted(order, key=lambda s: (-counts[s], order.index(s)))
    return ranked, counts


def load_static_context(repo_root: Path) -> str:
    parts: list[str] = []
    arch_path = repo_root / "ARCHITECTURE.md"
    parts.append(f"# Framework reference: ARCHITECTURE.md\n\n{arch_path.read_text()}")
    for pat_file in sorted((repo_root / "patterns").glob("*.md")):
        if pat_file.name == "TEMPLATE.md":
            continue
        parts.append(pat_file.read_text())
    return "\n\n---\n\n".join(parts)


def load_existing_predictions(predictions_dir: Path) -> str:
    files = sorted(predictions_dir.glob("PREDICTION-*.md"))
    if not files:
        return "No predictions written yet."
    summaries: list[str] = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        # Extract pattern, substrate, window, status lines for brief summary
        lines = []
        for field in ("Pattern", "Substrate", "Predicted window", "Status"):
            m = re.search(rf"^\*\*{field}:\*\*\s*(.+)$", text, re.MULTILINE)
            if m:
                lines.append(f"  {field}: {m.group(1).strip()}")
        summaries.append(f"- {f.name}\n" + "\n".join(lines))
    return "Existing predictions (to avoid duplication):\n\n" + "\n\n".join(summaries)


def next_sequence(predictions_dir: Path) -> int:
    files = list(predictions_dir.glob("PREDICTION-*.md"))
    if not files:
        return 1
    nums = []
    for f in files:
        m = re.search(r"-(\d{4})\.md$", f.name)
        if m:
            nums.append(int(m.group(1)))
    return max(nums) + 1 if nums else 1


def parse_activations(digest_text: str) -> list[str]:
    """Return list of activation subsection headings from the digest."""
    return re.findall(r"^### (.+)$", digest_text, re.MULTILINE)


def fix_signal_sources(content: str, digest_filename: str, signals_dir: Path) -> str:
    """Replace hallucinated signals/ paths with the actual digest filename.

    The model occasionally invents variant names like '2026-W21-digest.md' or
    '2026-W21-raw.md'. We correct any signals/*.md reference that does not
    correspond to a real file on disk.
    """
    real_files = {f.name for f in signals_dir.glob("*.md") if f.name != "TEMPLATE.md"}

    def replace(m: re.Match) -> str:
        fname = m.group(1)
        if fname in real_files:
            return m.group(0)  # already correct
        print(
            f"INFO: corrected hallucinated source path 'signals/{fname}' "
            f"→ 'signals/{digest_filename}'",
            file=sys.stderr,
        )
        return f"signals/{digest_filename}"

    return re.sub(r"signals/([\w.\-]+\.md)", replace, content)


PATTERN_FIELD_RE = re.compile(r"^-\s+\*\*Pattern:\*\*\s*(.+)$", re.MULTILINE)
ACTIVATION_HEADING_RE = re.compile(r"^### ([a-z][a-z-]+)\b.*$", re.MULTILINE)
SIGNALS_LINE_RE = re.compile(r"^-\s+\*\*Signals:\*\*\s*(.+)$", re.MULTILINE)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
SOURCES_BLOCK_RE = re.compile(r"(^## Sources\s*\n)(.*?)(?=^## Addenda)", re.MULTILINE | re.DOTALL)


def extract_pattern_urls(digest_text: str, pattern_slug: str) -> list[tuple[str, str]]:
    """Return ordered, deduped (title, url) pairs from every activation subsection
    in digest_text whose heading is `pattern_slug`.

    A digest can activate the same pattern in more than one subsection in the
    same week (e.g. two independent boredom-with-asymmetric-leverage clusters);
    all of them are pulled in. Subsections for other patterns, and Discarded
    clusters / Notes for review (which aren't backed by a Signals: line), are
    excluded — those URLs don't back this prediction's claims.
    """
    headings = list(ACTIVATION_HEADING_RE.finditer(digest_text))
    seen: set[str] = set()
    urls: list[tuple[str, str]] = []
    for i, m in enumerate(headings):
        if m.group(1) != pattern_slug:
            continue
        end = headings[i + 1].start() if i + 1 < len(headings) else len(digest_text)
        section = digest_text[m.end() : end]
        sig_line = SIGNALS_LINE_RE.search(section)
        if not sig_line:
            continue
        for title, url in MD_LINK_RE.findall(sig_line.group(1)):
            if url not in seen:
                seen.add(url)
                urls.append((title, url))
    return urls


def expand_sources(content: str, signals_dir: Path) -> str:
    """Expand each cited signals/*.md bullet in the Sources section with the
    actual article URLs behind this prediction's Pattern, deterministically —
    so a reader can follow a claim straight to its source instead of opening
    the digest file on GitHub.
    """
    pattern_match = PATTERN_FIELD_RE.search(content)
    block_match = SOURCES_BLOCK_RE.search(content)
    if not pattern_match or not block_match:
        return content
    pattern_slug = pattern_match.group(1).strip()

    out_lines = []
    for line in block_match.group(2).splitlines():
        out_lines.append(line)
        fname_match = re.search(r"signals/[\w.\-]+\.md", line)
        if not fname_match:
            continue
        digest_path = signals_dir / Path(fname_match.group(0)).name
        if not digest_path.is_file():
            continue
        digest_text = digest_path.read_text(encoding="utf-8")
        for title, url in extract_pattern_urls(digest_text, pattern_slug):
            out_lines.append(f"  - [{title}]({url})")
    new_block = "\n".join(out_lines) + "\n"

    return content[: block_match.start(2)] + new_block + content[block_match.end(2) :]


def call_api(
    client: anthropic.Anthropic,
    model: str,
    context: str,
    digest_text: str,
    existing_preds: str,
    activation_hint: str,
    seq: int,
    today: str,
    digest_filenames: list[str],
    real_signal_files: list[str],
) -> tuple[str, dict]:
    signal_files_note = (
        "Real signals/ files you may cite (exact filenames — do not invent others):\n"
        + "\n".join(f"  signals/{f}" for f in sorted(real_signal_files))
    )
    digest_cite_note = ", ".join(f"signals/{n}" for n in digest_filenames)
    user_content = (
        f"Framework context (ARCHITECTURE.md + all pattern files):\n\n{context}\n\n"
        f"---\n\n{existing_preds}\n\n"
        f"---\n\n"
        f"{signal_files_note}\n\n"
        f"---\n\n"
        f"Signal digests to base the prediction on "
        f"(this month's weekly digests: {digest_cite_note}):\n\n"
        f"{digest_text}\n\n"
        f"---\n\n"
        f"Task: Draft one prediction synthesizing this month's evidence for the "
        f"recurring activation: **{activation_hint}**\n\n"
        f"Use filename PREDICTION-{today.replace('-', '')}-{seq:04d}.md "
        f"and Created date {today}.\n"
        f"Sequence number: {seq:04d}.\n"
        f"When citing digests in Sources, use one or more of exactly: {digest_cite_note}\n"
        f"Output only the raw markdown file."
    )
    response = client.messages.create(
        model=model,
        max_tokens=2048,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": user_content,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
            }
        ],
    )
    content = response.content[0].text if response.content else ""
    usage = {
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "cache_creation_input_tokens": getattr(response.usage, "cache_creation_input_tokens", 0),
        "cache_read_input_tokens": getattr(response.usage, "cache_read_input_tokens", 0),
    }
    return content, usage


def log_cost(model: str, usage: dict) -> None:
    rates = {
        "claude-sonnet-4-6": (3.00, 15.00, 3.75, 0.30),
        "claude-haiku-4-5": (0.80, 4.00, 1.00, 0.08),
    }
    r = rates.get(model, rates["claude-sonnet-4-6"])
    cost = (
        usage["input_tokens"] * r[0]
        + usage["output_tokens"] * r[1]
        + usage["cache_creation_input_tokens"] * r[2]
        + usage["cache_read_input_tokens"] * r[3]
    ) / 1_000_000
    print(
        f"INFO: tokens — in: {usage['input_tokens']}, out: {usage['output_tokens']}, "
        f"cache_write: {usage['cache_creation_input_tokens']}, "
        f"cache_read: {usage['cache_read_input_tokens']} — "
        f"estimated cost: ${cost:.4f}",
        file=sys.stderr,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--digest-file",
        type=Path,
        default=None,
        help=(
            "Use only this one of the prior month's expected signals/YYYY-Www.md digests; "
            "the full prior-month set must still pass the freshness gate"
        ),
    )
    parser.add_argument(
        "--activation",
        type=int,
        default=1,
        help="Pattern rank across the month's digests, 1-indexed (default: 1 = most recurring)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Directory to write the prediction file (default: stdout)",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).parent.parent,
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL),
    )
    args = parser.parse_args()

    signals_dir = args.repo_root / "signals"
    predictions_dir = args.repo_root / "predictions"

    today = utc_today()

    try:
        if args.digest_file:
            digest_paths = select_explicit_digest(signals_dir, args.digest_file, today)
        else:
            digest_paths = select_month_digests(signals_dir, today)
    except DigestGateError as exc:
        print(f"ERROR: digest freshness gate blocked drafting: {exc}", file=sys.stderr)
        sys.exit(1)

    digest_filenames = [p.name for p in digest_paths]
    digest_text = "\n\n---\n\n".join(
        f"## Digest: {p.name}\n\n{p.read_text(encoding='utf-8')}" for p in digest_paths
    )
    print(
        f"INFO: using {len(digest_paths)} digest(s): {', '.join(digest_filenames)}",
        file=sys.stderr,
    )

    real_signal_files = [f.name for f in signals_dir.glob("*.md") if f.name != "TEMPLATE.md"]

    ranked, counts = rank_patterns(digest_paths)
    if not ranked:
        print("ERROR: no valid pattern activations found in digest(s)", file=sys.stderr)
        sys.exit(1)

    idx = args.activation - 1
    if idx < 0 or idx >= len(ranked):
        print(
            f"ERROR: --activation {args.activation} out of range "
            f"({len(ranked)} distinct pattern(s) activated this month)",
            file=sys.stderr,
        )
        sys.exit(1)

    chosen = ranked[idx]
    activation_hint = (
        f"{chosen} (activated in {counts[chosen]} of {len(digest_paths)} "
        f"weekly digest(s) this month)"
    )
    print(f"INFO: targeting pattern: {activation_hint}", file=sys.stderr)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    context = load_static_context(args.repo_root)
    existing_preds = load_existing_predictions(predictions_dir)
    seq = next_sequence(predictions_dir)
    today_str = today.isoformat()

    print(f"INFO: calling {args.model} (seq {seq:04d}, date {today_str})...", file=sys.stderr)

    client = anthropic.Anthropic(api_key=api_key)
    content, usage = call_api(
        client,
        args.model,
        context,
        digest_text,
        existing_preds,
        activation_hint,
        seq,
        today_str,
        digest_filenames,
        real_signal_files,
    )
    log_cost(args.model, usage)

    if not content.strip():
        print("ERROR: empty response from API", file=sys.stderr)
        sys.exit(1)

    content = fix_signal_sources(content, digest_filenames[-1], signals_dir)
    content = expand_sources(content, signals_dir)

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        filename = f"PREDICTION-{today_str.replace('-', '')}-{seq:04d}.md"
        out_path = args.out / filename
        out_path.write_text(content if content.endswith("\n") else content + "\n", encoding="utf-8")
        print(f"INFO: written to {out_path}", file=sys.stderr)
    else:
        sys.stdout.write(content)
        if not content.endswith("\n"):
            sys.stdout.write("\n")


if __name__ == "__main__":
    main()
