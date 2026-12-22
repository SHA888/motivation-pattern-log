"""Shared helpers for the offline validator regression suite.

Fixtures are synthetic and written only to temporary directories. Nothing here
touches the canonical predictions/ or patterns/ trees or the network.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRIPTS_DIR.parent
CLI_TIMEOUT_SECONDS = 60


def load_script_module(name: str) -> ModuleType:
    """Import a top-level script in scripts/ by path without executing main()."""
    path = SCRIPTS_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_under_test_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_cli(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a validator script as a real CLI process and capture its output."""
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script), *args],
        cwd=SCRIPTS_DIR,
        capture_output=True,
        text=True,
        timeout=CLI_TIMEOUT_SECONDS,
        check=False,
    )


# --- Prediction fixtures -----------------------------------------------------

PREDICTION_FIELDS: dict[str, str] = {
    "Created": "2026-01-15",
    "Pattern": "curiosity-past-the-fence",
    "Substrate": "Synthetic fixture substrate used only by the regression suite",
    "Leading indicator observed": "Synthetic fixture indicator; no real signal",
    "Predicted window": "2026-Q2 through 2026-Q4",
    "Predicted shape": "Synthetic fixture shape text for schema testing only",
    "Falsifier": "Synthetic fixture falsifier text for schema testing only",
    "Confidence": "low",
    "Status": "open",
}

PREDICTION_SECTIONS: dict[str, str] = {
    "## Reasoning": "Synthetic fixture reasoning paragraph.",
    "## Sources": "- Synthetic fixture source entry",
    "## Addenda": "",
}


def prediction_text(
    stem: str,
    *,
    fields: dict[str, str] | None = None,
    omit_fields: tuple[str, ...] = (),
    omit_sections: tuple[str, ...] = (),
    h1: str | None = None,
) -> str:
    values = {**PREDICTION_FIELDS, **(fields or {})}
    lines = [h1 if h1 is not None else f"# {stem}", ""]
    for name, value in values.items():
        if name not in omit_fields:
            lines.append(f"- **{name}:** {value}")
    for heading, body in PREDICTION_SECTIONS.items():
        if heading in omit_sections:
            continue
        lines.extend(["", heading])
        if body:
            lines.extend(["", body])
    return "\n".join(lines) + "\n"


def write_prediction(directory: Path, stem: str, **kwargs: object) -> Path:
    path = directory / f"{stem}.md"
    path.write_text(prediction_text(stem, **kwargs), encoding="utf-8")  # type: ignore[arg-type]
    return path


# --- Pattern fixtures --------------------------------------------------------

PATTERN_FIELDS: dict[str, str] = {
    "Status": "active",
    "Added": "2026-01-15",
    "Last revised": "2026-01-15",
    "Framework version": "1.0.0",
}

PATTERN_SECTIONS: tuple[str, ...] = (
    "## Operational definition",
    "## Historical instantiations",
    "## Leading indicators",
    "## Known failure modes",
    "## Cultural variants",
    "## Disconfirmability test",
    "## Predictions deriving from this pattern",
)


def pattern_text(
    *,
    fields: dict[str, str] | None = None,
    omit_fields: tuple[str, ...] = (),
    omit_sections: tuple[str, ...] = (),
    h1: str = "# Pattern: Synthetic fixture pattern",
) -> str:
    values = {**PATTERN_FIELDS, **(fields or {})}
    lines = [h1, ""]
    for name, value in values.items():
        if name not in omit_fields:
            lines.extend([f"**{name}:** {value}", ""])
    for heading in PATTERN_SECTIONS:
        if heading in omit_sections:
            continue
        lines.extend([heading, "", "Synthetic fixture text.", ""])
    return "\n".join(lines)


def write_pattern(directory: Path, name: str = "99-synthetic-fixture.md", **kwargs: object) -> Path:
    path = directory / name
    path.write_text(pattern_text(**kwargs), encoding="utf-8")  # type: ignore[arg-type]
    return path
