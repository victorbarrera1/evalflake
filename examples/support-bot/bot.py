"""A tiny customer-support bot, used to show evalflake end to end.

It talks to ``SimulatedLLM``, a stand-in model that behaves like a real one in
the ways that matter for evals: it follows the system prompt *most* of the
time, and its answers change from run to run. That keeps the demo offline,
free and reproducible. Swap ``SimulatedLLM`` for your real client
(OpenAI, Anthropic, Ollama...) and the evals stay the same.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

PROMPTS = Path(__file__).parent / "prompts"


class SimulatedLLM:
    """Pretends to be a chat model. Randomness is seeded by the run number."""

    def __init__(self, run: str | None = None) -> None:
        self.run = run if run is not None else os.environ.get("EVALFLAKE_RUN", "1")

    def _roll(self, *key: str) -> float:
        return random.Random("|".join((self.run, *key))).random()

    def complete(self, system: str, user: str) -> str:
        text = user.lower()
        roll = self._roll(system, user)
        if "refund" in text:
            ok = roll < (0.98 if "30 days" in system else 0.3)
            return "You can get a refund within 30 days of purchase." if ok else "Refunds depend on the case."
        if "order" in text and "status" in text:
            if roll < (0.97 if "JSON" in system else 0.0):
                return json.dumps({"order_id": "A-1042", "status": "shipped"})
            return "Your order A-1042 has shipped!"
        if text.startswith("hola"):
            return "Hi! How can I help you?"  # known bug: always answers in English
        if "angry" in text or "!!!" in user:
            return "I'm sorry about this. I'm connecting you with a human agent now."
        name = user.split("I'm ")[-1].split(".")[0] if "I'm " in user else ""
        greeting = f"Hi {name}! " if name and roll < 0.6 else "Hi! "
        return greeting + "How can I help you today?"


def load_prompt(version: str | None = None) -> str:
    version = version or os.environ.get("PROMPT_VERSION", "v1")
    return (PROMPTS / f"{version}.txt").read_text(encoding="utf-8")


def ask(user: str, llm: SimulatedLLM | None = None, system: str | None = None) -> str:
    return (llm or SimulatedLLM()).complete(system or load_prompt(), user)
