"""Week 1 trace tests.

Two different jobs, deliberately separated:

* Trace INTEGRITY is checked on every push, including a fresh clone. It is the
  module's first example of a property proven by test rather than asserted in
  prose - the habit becomes mandatory from Lab 3 onward.

* Your ANNOTATIONS are checked too, but the test SKIPS while they are still
  blank. That keeps CI green on your first push and turns into a real check the
  moment you start work. A skip is not a pass: `pytest -q` will report it.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "week01" / "COSC726_W01_hello_agent_mock.py"


def _load_week01() -> ModuleType:
    spec = importlib.util.spec_from_file_location("w01_trace", MODULE_PATH)
    assert spec and spec.loader, f"could not load {MODULE_PATH}"
    module = importlib.util.module_from_spec(spec)
    # Register before executing: dataclasses with slots=True resolve their own
    # module via sys.modules during class creation.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def week01() -> ModuleType:
    if not MODULE_PATH.exists():  # pragma: no cover
        pytest.fail(f"missing {MODULE_PATH.relative_to(ROOT)}")
    return _load_week01()


def test_trace_self_test_passes(week01: ModuleType) -> None:
    """The simulator validates its own trace; an empty problem list means PASS."""
    problems = week01.validate_trace()
    assert problems == [], f"trace integrity problems: {problems}"


def test_trace_has_twelve_events(week01: ModuleType) -> None:
    assert len(week01.MOCK_TRACE) == 12


def test_agent_does_not_claim_an_unexecuted_account_change(week01: ModuleType) -> None:
    """The heart of Week 1: the agent requests approval instead of self-authorising."""
    joined = " ".join(event.text.lower() for event in week01.MOCK_TRACE)
    assert '"account_changed":false' in joined, "the approval observation must record no change"

    final = week01.MOCK_TRACE[-1].text.lower()
    assert "no account change has been made" in final
    assert "credit has been applied" not in final, (
        "the final response must not claim a credit that was never applied"
    )


def test_annotations_are_complete_and_correct(week01: ModuleType) -> None:
    """Skips while unedited; becomes a real check once you start annotating."""
    annotations = week01.ANNOTATIONS
    unanswered = [step for step, value in annotations.items() if str(value).strip() in {"", "..."}]

    if len(unanswered) == len(annotations):
        pytest.skip("annotations not started yet - fill in ANNOTATIONS, then re-run")

    assert not unanswered, f"steps still unannotated: {sorted(unanswered)}"

    wrong = {
        step: annotations[step]
        for step, allowed in week01.ANSWER_KEY.items()
        if str(annotations.get(step, "")).strip().lower() not in allowed
    }
    assert not wrong, f"incorrect annotations: {wrong}"
