"""Repository hygiene tests.

These pass on a fresh clone, and keep passing all term. They exist so that the
habits the module cares about - pinned dependencies, secret hygiene, a stable
layout - are enforced by a machine rather than by nagging.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_required_files_exist() -> None:
    for relative in [
        "README.md",
        "requirements.txt",
        "pyproject.toml",
        ".gitignore",
        ".env.example",
        "MEMO_TEMPLATE.md",
        ".github/workflows/ci.yml",
        "week01/COSC726_W01_hello_agent_mock.py",
    ]:
        assert (ROOT / relative).exists(), f"missing required file: {relative}"


def test_week_folders_exist() -> None:
    for week in range(1, 13):
        folder = ROOT / f"week{week:02d}"
        assert folder.is_dir(), f"missing folder: {folder.name}"


def test_requirements_are_pinned() -> None:
    """Every dependency must use '==' so a marker can reproduce your environment."""
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    requirements = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert requirements, "requirements.txt lists no dependencies"
    for requirement in requirements:
        assert "==" in requirement, (
            f"dependency {requirement!r} is not pinned. Reproducibility needs "
            f"exact versions, e.g. package==1.2.3"
        )


def test_env_is_git_ignored() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in ignored, ".env must be listed in .gitignore"


def test_no_env_file_committed() -> None:
    """A committed .env is the most damaging beginner mistake."""
    try:
        tracked = subprocess.run(
            ["git", "ls-files"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
    except OSError:  # pragma: no cover - git absent (e.g. a plain zip download)
        pytest.skip("git is not available in this environment")
    assert ".env" not in tracked, (
        "A .env file is committed. Remove it from git, rotate any key it held, "
        "and use .env.example instead."
    )


def test_env_example_holds_no_real_looking_secrets() -> None:
    """Placeholders only - catches a key pasted into the example by accident."""
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    suspicious = re.findall(r"=\s*(sk-[A-Za-z0-9_\-]{16,}|[A-Za-z0-9_\-]{40,})\s*$", text, re.M)
    assert not suspicious, f"'.env.example' appears to contain a real secret: {suspicious}"
