#!/usr/bin/env python3
"""COSC726 Week 2 - LLM foundations - INSTRUCTOR REFERENCE.

This module is deliberately offline and uses only the Python standard library.
It teaches a normalized model-client interface without claiming that provider
APIs are identical. The tokenizers and sampler are transparent teaching tools,
not production implementations.

Run:
    python COSC726_W02_llm_foundations_SOLUTION.py --demo
    python COSC726_W02_llm_foundations_SOLUTION.py --self-test
    python COSC726_W02_llm_foundations_SOLUTION.py --json
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import uuid
from dataclasses import asdict, dataclass, field
from typing import Literal, Protocol, Sequence

Role = Literal["developer", "system", "user", "assistant", "tool"]
VALID_ROLES = {"developer", "system", "user", "assistant", "tool"}


@dataclass(frozen=True)
class Message:
    role: Role
    content: str

    def __post_init__(self) -> None:
        if self.role not in VALID_ROLES:
            raise ValueError(f"Unsupported role: {self.role!r}")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("Message content must be a non-empty string.")


# ---------------------------------------------------------------------------
# Teaching tokenizers. These are intentionally simple and visibly different.
# Exact production counts require the target model's tokenizer/count endpoint.
# ---------------------------------------------------------------------------
_UNIT_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def tokenize(text: str, scheme: str = "subword") -> list[str]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if scheme == "subword":
        pieces: list[str] = []
        for unit in _UNIT_RE.findall(text):
            if unit.isalnum() or unit.replace("_", "").isalnum():
                pieces.extend(unit[i:i + 4] for i in range(0, len(unit), 4))
            else:
                pieces.append(unit)
        return pieces
    if scheme == "byteish":
        raw = text.encode("utf-8")
        return [raw[i:i + 3].hex() for i in range(0, len(raw), 3)]
    raise ValueError("scheme must be 'subword' or 'byteish'")


def count_tokens(text: str, scheme: str = "subword") -> int:
    """Return the count produced by the selected *teaching* tokenizer."""
    return len(tokenize(text, scheme))


def estimate_message_tokens(messages: Sequence[Message], scheme: str = "subword") -> int:
    # Small transparent overhead for role labels and separators. This is not a
    # provider billing formula; it is a stable classroom budget.
    return 1 + sum(2 + count_tokens(m.role, scheme) + count_tokens(m.content, scheme)
                   for m in messages)


class ContextOverflowError(ValueError):
    pass


@dataclass
class ContextPlan:
    visible: list[Message]
    dropped: list[Message]
    input_tokens: int
    input_budget: int
    context_limit: int
    reserved_output_tokens: int
    strategy: str


def prepare_context(
    messages: Sequence[Message],
    context_limit: int,
    reserved_output_tokens: int,
    strategy: Literal["error", "drop_oldest"] = "error",
    scheme: str = "subword",
) -> ContextPlan:
    """Fit messages into an explicit input budget.

    Instruction messages (developer/system) are pinned. Overflow either raises
    a clear error or removes the oldest non-instruction messages one at a time.
    Every removal is returned in `dropped` for auditability.
    """
    if context_limit <= 0:
        raise ValueError("context_limit must be positive")
    if reserved_output_tokens < 0:
        raise ValueError("reserved_output_tokens cannot be negative")
    input_budget = context_limit - reserved_output_tokens
    if input_budget <= 0:
        raise ContextOverflowError("No input budget remains after reserving output tokens.")
    if strategy not in {"error", "drop_oldest"}:
        raise ValueError("strategy must be 'error' or 'drop_oldest'")

    visible = list(messages)
    total = estimate_message_tokens(visible, scheme)
    if total <= input_budget:
        return ContextPlan(visible, [], total, input_budget, context_limit,
                           reserved_output_tokens, strategy)
    if strategy == "error":
        raise ContextOverflowError(
            f"Request needs {total} teaching tokens but input budget is {input_budget}."
        )

    dropped: list[Message] = []
    while estimate_message_tokens(visible, scheme) > input_budget:
        removable = next((i for i, m in enumerate(visible)
                          if m.role not in {"developer", "system"}), None)
        if removable is None:
            raise ContextOverflowError("Pinned instructions alone exceed the input budget.")
        dropped.append(visible.pop(removable))
        if not visible:
            raise ContextOverflowError("No message can fit the input budget.")

    total = estimate_message_tokens(visible, scheme)
    return ContextPlan(visible, dropped, total, input_budget, context_limit,
                       reserved_output_tokens, strategy)


def sample_next(logits: dict[str, float], temperature: float, rng: random.Random) -> str:
    """Transparent classroom sampler: argmax at <=0, softmax sampling otherwise."""
    if not logits:
        raise ValueError("logits must not be empty")
    if temperature <= 0:
        return max(sorted(logits), key=lambda token: logits[token])
    scaled = {token: score / temperature for token, score in logits.items()}
    max_score = max(scaled.values())
    weights = {token: math.exp(score - max_score) for token, score in scaled.items()}
    total = sum(weights.values())
    threshold = rng.random()
    cumulative = 0.0
    for token in sorted(weights):
        cumulative += weights[token] / total
        if threshold <= cumulative:
            return token
    return sorted(weights)[-1]


@dataclass
class Usage:
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int = 0
    reasoning_tokens: int = 0
    tool_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return (self.input_tokens + self.output_tokens + self.reasoning_tokens
                + self.tool_tokens)


@dataclass
class ModelResponse:
    text: str
    model: str
    request_id: str
    finish_reason: str
    usage: Usage
    evidence_ids: list[str] = field(default_factory=list)
    abstained: bool = False
    context_plan: ContextPlan | None = None


class ModelClient(Protocol):
    def generate(self, messages: Sequence[Message], **kwargs) -> ModelResponse: ...


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    answer: str


KNOWLEDGE = {
    "capital of france": Evidence("kb:france-capital", "The capital of France is Paris."),
    "who wrote hamlet": Evidence("kb:hamlet-author", "Hamlet was written by William Shakespeare."),
    "boiling point of water": Evidence(
        "kb:water-boiling", "Water boils at 100 °C at standard atmospheric pressure."
    ),
}
GREETING_LOGITS = {"Hello": 3.0, "Hi": 2.4, "Hey": 1.6, "Greetings": 0.8}


class MockModelClient:
    """A normalized offline model client for teaching, not a provider emulator."""

    model = "course-mock-2026-07"

    def __init__(self, context_limit: int = 160, seed: int = 7) -> None:
        self.context_limit = context_limit
        self.rng = random.Random(seed)

    def generate(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_output_tokens: int = 32,
        context_strategy: Literal["error", "drop_oldest"] = "error",
        require_evidence: bool = False,
    ) -> ModelResponse:
        plan = prepare_context(messages, self.context_limit, max_output_tokens,
                               context_strategy)
        text, evidence_ids, abstained = self._answer(plan.visible, temperature,
                                                     require_evidence)
        output_tokens = min(count_tokens(text), max_output_tokens)
        finish_reason = "completed" if count_tokens(text) <= max_output_tokens else "max_output_tokens"
        return ModelResponse(
            text=text,
            model=self.model,
            request_id=f"req_{uuid.uuid4().hex[:12]}",
            finish_reason=finish_reason,
            usage=Usage(input_tokens=plan.input_tokens, output_tokens=output_tokens),
            evidence_ids=evidence_ids,
            abstained=abstained,
            context_plan=plan,
        )

    def _answer(self, messages: Sequence[Message], temperature: float,
                require_evidence: bool) -> tuple[str, list[str], bool]:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        lowered = last_user.lower().strip().rstrip("?")

        if lowered in {"hi", "hello", "hey"} or lowered.startswith(("hi ", "hello ", "hey ")):
            opener = sample_next(GREETING_LOGITS, temperature, self.rng)
            return f"{opener}! How can I help?", [], False

        if "what is my name" in lowered:
            for message in reversed(messages):
                match = re.search(r"\bmy name is\s+([\w'-]+)", message.content, re.I)
                if match:
                    return f"Your name is {match.group(1)}.", ["conversation:user-stated-name"], False
            if require_evidence:
                return "I cannot determine your name from the available context.", [], True

        for key, evidence in KNOWLEDGE.items():
            if key in lowered:
                return evidence.answer, [evidence.evidence_id], False

        if require_evidence:
            return "I cannot answer from the supplied evidence.", [], True

        invented = (f"{last_user.strip().rstrip('?')}? Certainly — the answer is 42, "
                    "reported by the Institute of Plausible Facts in 1962.")
        return invented, [], False


class ConversationManager:
    """Client-side state: stores messages and resends the relevant history."""

    def __init__(self) -> None:
        self._conversations: dict[str, list[Message]] = {}

    def start(self, instructions: str = "You are a concise assistant.") -> str:
        conversation_id = f"conv_{uuid.uuid4().hex[:10]}"
        self._conversations[conversation_id] = [Message("developer", instructions)]
        return conversation_id

    def send(self, client: ModelClient, conversation_id: str, user_text: str,
             **kwargs) -> ModelResponse:
        if conversation_id not in self._conversations:
            raise KeyError(f"Unknown conversation: {conversation_id}")
        history = self._conversations[conversation_id]
        history.append(Message("user", user_text))
        response = client.generate(history, **kwargs)
        history.append(Message("assistant", response.text))
        return response

    def history(self, conversation_id: str) -> list[Message]:
        return list(self._conversations[conversation_id])


def demo_tokens() -> dict:
    samples = {
        "English": "Agentic AI needs explicit context management.",
        "Arabic": "الذكاء الاصطناعي القائم على الوكلاء",
        "Identifier": "order A-1043 / customer_id=8271",
        "JSON": '{"status":"delayed","eta":"Friday"}',
    }
    rows = []
    for label, text in samples.items():
        rows.append({
            "label": label,
            "text": text,
            "subword_count": count_tokens(text, "subword"),
            "byteish_count": count_tokens(text, "byteish"),
            "subword_pieces": tokenize(text, "subword"),
        })
    return {"title": "Tokenization is model-specific", "rows": rows}


def demo_context() -> dict:
    messages = [
        Message("developer", "Be concise and use only the supplied context."),
        Message("user", "My name is Sam and my favourite colour is teal."),
        Message("assistant", "Understood."),
        Message("user", "I am planning a trip to Japan in spring."),
        Message("assistant", "Noted."),
        Message("user", "What is my name?"),
    ]
    error_text = ""
    try:
        prepare_context(messages, context_limit=42, reserved_output_tokens=12,
                        strategy="error")
    except ContextOverflowError as exc:
        error_text = str(exc)
    plan = prepare_context(messages, context_limit=42, reserved_output_tokens=12,
                           strategy="drop_oldest")
    return {
        "title": "Context loss must be explicit",
        "error_strategy": error_text,
        "input_budget": plan.input_budget,
        "input_tokens": plan.input_tokens,
        "dropped": [asdict(m) for m in plan.dropped],
        "visible": [asdict(m) for m in plan.visible],
    }


def demo_sampling() -> dict:
    greedy = [sample_next(GREETING_LOGITS, 0.0, random.Random(seed)) for seed in range(8)]
    varied = [sample_next(GREETING_LOGITS, 1.2, random.Random(seed)) for seed in range(8)]
    return {
        "title": "Temperature changes the toy sampler",
        "temperature_0": greedy,
        "temperature_1_2": varied,
        "caveat": "Production repeatability also depends on model/version, provider, and full request state.",
    }


def demo_state() -> dict:
    client = MockModelClient(context_limit=160)
    bare = client.generate([Message("user", "What is my name?")], require_evidence=True)
    manager = ConversationManager()
    cid = manager.start()
    manager.send(client, cid, "My name is Sam.")
    remembered = manager.send(client, cid, "What is my name?", require_evidence=True)
    return {
        "title": "Model call vs conversation state",
        "bare_call": bare.text,
        "stateful_call": remembered.text,
        "history_is_stored_by": "ConversationManager (the client application)",
        "history_length": len(manager.history(cid)),
    }


def demo_grounding() -> dict:
    client = MockModelClient()
    question = "What is the airspeed of a Glalvian sky-eel?"
    free = client.generate([Message("user", question)], require_evidence=False)
    grounded = client.generate([Message("user", question)], require_evidence=True)
    known = client.generate([Message("user", "Who wrote Hamlet?")], require_evidence=True)
    return {
        "title": "Unsupported generation vs evidence",
        "unsupported": {"text": free.text, "evidence_ids": free.evidence_ids, "abstained": free.abstained},
        "evidence_required": {"text": grounded.text, "evidence_ids": grounded.evidence_ids, "abstained": grounded.abstained},
        "known": {"text": known.text, "evidence_ids": known.evidence_ids, "abstained": known.abstained},
    }


def demo_telemetry() -> dict:
    client = MockModelClient()
    response = client.generate([
        Message("developer", "Answer concisely."),
        Message("user", "What is the capital of France?"),
    ], require_evidence=True)
    return {
        "title": "Normalized telemetry",
        "model": response.model,
        "request_id": response.request_id,
        "finish_reason": response.finish_reason,
        "usage": asdict(response.usage) | {"total_tokens": response.usage.total_tokens},
        "evidence_ids": response.evidence_ids,
        "text": response.text,
    }


def all_demos() -> list[dict]:
    return [demo_tokens(), demo_context(), demo_sampling(), demo_state(),
            demo_grounding(), demo_telemetry()]


def print_demos() -> None:
    for section in all_demos():
        print("\n" + "=" * 78)
        print(section["title"])
        print("=" * 78)
        print(json.dumps(section, ensure_ascii=False, indent=2))
    print("\nWeek 2 principle: measure the model interface; do not treat it as a magic box.")


def self_test() -> None:
    assert count_tokens("agentic", "subword") == len(tokenize("agentic", "subword"))
    assert count_tokens("الذكاء", "byteish") > 0

    messages = [Message("developer", "Rules"), Message("user", "A" * 80)]
    try:
        prepare_context(messages, 20, 5, "error")
    except ContextOverflowError:
        pass
    else:
        raise AssertionError("Expected an overflow error")

    plan = prepare_context([
        Message("developer", "Rules"), Message("user", "old " * 20),
        Message("user", "new")
    ], 25, 5, "drop_oldest")
    assert plan.dropped and plan.visible[0].role == "developer"

    assert len({sample_next(GREETING_LOGITS, 0.0, random.Random(i)) for i in range(8)}) == 1
    assert len({sample_next(GREETING_LOGITS, 1.2, random.Random(i)) for i in range(30)}) > 1

    client = MockModelClient()
    known = client.generate([Message("user", "Who wrote Hamlet?")], require_evidence=True)
    assert known.evidence_ids and not known.abstained
    unknown = client.generate([Message("user", "What is a Glalvian sky-eel?")], require_evidence=True)
    assert unknown.abstained and not unknown.evidence_ids

    manager = ConversationManager()
    cid = manager.start()
    manager.send(client, cid, "My name is Sam.")
    recalled = manager.send(client, cid, "What is my name?", require_evidence=True)
    assert "Sam" in recalled.text
    assert recalled.usage.total_tokens >= recalled.usage.input_tokens
    print("ALL SELF-TESTS PASSED")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="COSC726 Week 2 LLM foundations lab")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="run the human-readable demonstrations")
    group.add_argument("--self-test", action="store_true", help="run automated checks")
    group.add_argument("--json", action="store_true", help="emit all demonstrations as JSON")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
    elif args.json:
        print(json.dumps(all_demos(), ensure_ascii=False, indent=2))
    else:
        print_demos()
    return 0


if __name__ == "__main__":
    sys.exit(main())
