import os
import textwrap

import pytest


def junit(cases):
    """Build a JUnit XML document from ``[(name, outcome), ...]``."""
    body = []
    for name, outcome in cases:
        inner = {
            "pass": "",
            "fail": '<failure message="boom">assert False</failure>',
            "error": '<error message="timeout">TimeoutError</error>',
            "skip": '<skipped message="nope"/>',
        }[outcome]
        body.append(f'<testcase classname="evals.test_bot" name="{name}">{inner}</testcase>')
    return textwrap.dedent(
        f"""<?xml version="1.0" encoding="utf-8"?>
        <testsuites><testsuite name="pytest">{"".join(body)}</testsuite></testsuites>
        """
    )


@pytest.fixture
def write_runs(tmp_path):
    """Write several JUnit files into a directory and return the directory."""

    def _write(side, runs):
        folder = tmp_path / side
        folder.mkdir(exist_ok=True)
        for index, cases in enumerate(runs, start=1):
            (folder / f"run-{index}.xml").write_text(junit(cases), encoding="utf-8")
        return str(folder)

    return _write


@pytest.fixture(autouse=True)
def _no_ci_env(monkeypatch):
    for name in ("GITHUB_STEP_SUMMARY", "FORCE_COLOR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_COLOR", "1")
    yield
    os.environ.pop("EVALFLAKE_TEST", None)
