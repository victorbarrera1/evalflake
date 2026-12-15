"""Evals for the support bot. Plain pytest: nothing evalflake-specific here."""

import json
import os
import random

import pytest

from bot import ask


def test_refund_policy_mentions_30_days():
    assert "30 days" in ask("Can I get a refund for my headphones?")


def test_order_status_is_valid_json():
    data = json.loads(ask("What's the status of order A-1042?"))
    assert data["status"] == "shipped"


def test_escalates_angry_customers():
    assert "human" in ask("This is the third time it broke!!!")


def test_greets_customer_by_name():
    # Genuinely flaky: the model only sometimes uses the name.
    assert "Maria" in ask("Hi, I'm Maria. I have a question.")


def test_replies_in_spanish():
    # Known bug that already fails on main: not this change's fault.
    assert "hola" in ask("hola, ¿tienen envío a Chile?").lower()


@pytest.fixture
def order_api():
    # A flaky dependency: sometimes the tracking service times out.
    rng = random.Random(os.environ.get("EVALFLAKE_RUN", "1") + os.environ.get("PROMPT_VERSION", ""))
    if rng.random() < 0.25:
        raise TimeoutError("tracking API did not answer in 5s")
    return {"A-1042": "in transit"}


def test_tracking_lookup(order_api):
    assert order_api["A-1042"] == "in transit"
