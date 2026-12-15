# Example: support bot

A customer-support bot with six pytest evals and two system prompts:

- `prompts/v1.txt`: the prompt on `main`.
- `prompts/v2.txt`: a "simplified" prompt that silently drops the JSON instruction.

`bot.py` talks to `SimulatedLLM`, a stand-in model with seeded randomness, so the demo runs offline, for free and with the same result everywhere. The evals include the usual suspects: a flaky check, a bug that already fails on `main`, and a dependency that sometimes times out.

```bash
pip install git+https://github.com/victorbarrera1/evalflake pytest   # or `pip install . pytest` from the repo root
./demo.sh
```

Expected verdict: one real regression (`test_order_status_is_valid_json`), while a strict any-failure gate would have flagged four cases.
