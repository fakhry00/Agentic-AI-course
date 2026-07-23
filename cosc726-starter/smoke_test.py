#!/usr/bin/env python3
"""COSC726 environment smoke test.

One command that answers a single question: is this machine ready to work?

    python smoke_test.py

A WARN is not a disaster - it tells you what to repair or report before you
leave the lab. Anything reported as FAIL will also fail CI.
"""

from __future__ import annotations

import importlib.util
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IN_COLAB = importlib.util.find_spec("google.colab") is not None

REQUIRED_PATHS = [
    "requirements.txt",
    "pyproject.toml",
    ".env.example",
    ".github/workflows/ci.yml",
    "tests",
    "week01/COSC726_W01_hello_agent_mock.py",
]


def _result(ok: bool, label: str, detail: str = "", *, warn_only: bool = False) -> bool:
    if ok:
        status = "PASS"
    else:
        status = "WARN" if warn_only else "FAIL"
    line = f"{status:<4} · {label}"
    if detail:
        line += f"  ({detail})"
    print(line)
    return ok or warn_only


def check_python() -> bool:
    ok = sys.version_info >= (3, 11)
    return _result(ok, "Python 3.11+", platform.python_version())


def check_isolation() -> bool:
    if IN_COLAB:
        return _result(True, "Isolated runtime", "Google Colab (managed)")
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    hint = "" if in_venv else "create one: python -m venv .venv"
    return _result(in_venv, "Virtual environment active", hint, warn_only=True)


def check_git() -> bool:
    if shutil.which("git") is None:
        return _result(False, "Git on PATH", "install Git", warn_only=True)
    _result(True, "Git on PATH")
    try:
        name = subprocess.run(
            ["git", "config", "user.name"], capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        name = ""
    return _result(
        bool(name),
        "Git identity configured",
        name or 'git config --global user.name "Your Name"',
        warn_only=True,
    )


def check_layout() -> bool:
    missing = [p for p in REQUIRED_PATHS if not (ROOT / p).exists()]
    return _result(
        not missing,
        "Repository layout intact",
        "" if not missing else f"missing: {', '.join(missing)}",
    )


def check_dependencies() -> bool:
    ok = True
    for module, package in (("pytest", "pytest"), ("ruff", "ruff")):
        found = importlib.util.find_spec(module) is not None or shutil.which(package)
        ok &= _result(
            bool(found),
            f"{package} installed",
            "" if found else "python -m pip install -r requirements.txt",
        )
    return ok


def check_secrets_hygiene() -> bool:
    """A committed .env is the most damaging beginner mistake - catch it early."""
    gitignore = ROOT / ".gitignore"
    ignored = gitignore.exists() and ".env" in gitignore.read_text(encoding="utf-8")
    return _result(ignored, ".env is git-ignored", "" if ignored else "add .env to .gitignore")


def main() -> int:
    print("=" * 68)
    print(" COSC726 · environment smoke test")
    print("=" * 68)

    results = [
        check_python(),
        check_isolation(),
        check_git(),
        check_layout(),
        check_dependencies(),
        check_secrets_hygiene(),
    ]

    print("-" * 68)
    if all(results):
        print("ALL CHECKS PASSED")
        print("Next: python week01/COSC726_W01_hello_agent_mock.py --self-test")
        return 0
    print("SOME CHECKS FAILED — fix them, or report them to a demonstrator today.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
