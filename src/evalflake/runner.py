"""Run an eval command several times and keep each run's result file."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass

PLACEHOLDER = "{out}"


@dataclass
class RunRecord:
    index: int
    output: str
    returncode: int
    produced: bool


def build_command(command: Sequence[str], output: str, index: int) -> list[str]:
    """Replace ``{out}`` and ``{i}`` in every argument."""
    return [arg.replace(PLACEHOLDER, output).replace("{i}", str(index)) for arg in command]


def run_many(
    command: Sequence[str], runs: int, out_dir: str, ext: str = "xml", quiet: bool = False
) -> list[RunRecord]:
    """Run ``command`` ``runs`` times.

    Each run gets its own output path substituted for ``{out}``, and the
    environment variable ``EVALFLAKE_RUN`` set to the run number (1-based),
    so eval code can seed or tag runs if it wants to.
    """
    if runs < 1:
        raise ValueError("runs must be at least 1")
    if not any(PLACEHOLDER in arg for arg in command):
        raise ValueError(
            f"the command must contain {PLACEHOLDER} where the result file should go, "
            "e.g. pytest evals --junitxml {out}"
        )
    os.makedirs(out_dir, exist_ok=True)
    records = []
    for index in range(1, runs + 1):
        output = os.path.join(out_dir, f"run-{index}.{ext}")
        if os.path.exists(output):
            os.remove(output)
        env = dict(os.environ, EVALFLAKE_RUN=str(index))
        if not quiet:
            print(f"evalflake: run {index}/{runs}", file=sys.stderr, flush=True)
        completed = subprocess.run(
            build_command(command, output, index),
            env=env,
            stdout=subprocess.DEVNULL if quiet else None,
            stderr=subprocess.DEVNULL if quiet else None,
            check=False,
        )
        records.append(RunRecord(index, output, completed.returncode, os.path.exists(output)))
    return records
