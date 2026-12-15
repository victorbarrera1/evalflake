import json
import sys

import pytest

from evalflake import __version__
from evalflake.cli import main
from evalflake.runner import build_command, run_many

GOOD = [("refund", "pass"), ("format", "pass"), ("old", "fail")]
BAD = [("refund", "pass"), ("format", "fail"), ("old", "fail")]


def test_compare_exits_1_on_regression(write_runs, capsys):
    base = write_runs("base", [GOOD] * 5)
    head = write_runs("head", [BAD] * 5)
    assert main(["compare", "--base", base, "--head", head]) == 1
    out = capsys.readouterr().out
    assert "test_bot::format" in out and "regression" in out


def test_compare_exits_0_when_only_old_failures(write_runs):
    base = write_runs("base", [GOOD] * 3)
    head = write_runs("head", [GOOD] * 3)
    assert main(["compare", "--base", base, "--head", head]) == 0


def test_compare_writes_reports_and_step_summary(write_runs, tmp_path, monkeypatch, capsys):
    base = write_runs("base", [GOOD] * 5)
    head = write_runs("head", [BAD] * 5)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    code = main(
        [
            "compare",
            "--base",
            base,
            "--head",
            head,
            "--format",
            "json",
            "--markdown",
            str(md),
            "--json",
            str(js),
        ]
    )
    assert code == 1
    assert json.loads(capsys.readouterr().out)["counts"]["regression"] == 1
    assert md.read_text(encoding="utf-8").startswith("### ❌")
    assert json.loads(js.read_text(encoding="utf-8"))["naive_failures"] == 2
    assert summary.read_text(encoding="utf-8") == md.read_text(encoding="utf-8")


def test_compare_markdown_to_stdout_and_custom_fail_on(write_runs, capsys):
    base = write_runs("base", [GOOD])
    head = write_runs("head", [BAD])
    code = main(
        [
            "compare",
            "--base",
            base,
            "--head",
            head,
            "--format",
            "markdown",
            "--fail-on",
            "inconclusive",
            "--no-step-summary",
        ]
    )
    assert code == 1
    assert "inconclusive" in capsys.readouterr().out


def test_compare_usage_errors(tmp_path, capsys):
    assert main(["compare", "--base", str(tmp_path / "nope"), "--head", str(tmp_path)]) == 2
    assert "no result files matched" in capsys.readouterr().err


def test_bad_fail_on(write_runs):
    base = write_runs("base", [GOOD])
    assert main(["compare", "--base", base, "--head", base, "--fail-on", "nope"]) == 2


def test_audit(write_runs, capsys):
    folder = write_runs("runs", [GOOD, BAD, GOOD])
    assert main(["audit", folder]) == 0
    assert "flaky (67%)" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out


SCRIPT = (
    "import os, sys; out = sys.argv[1]; n = os.environ['EVALFLAKE_RUN'];"
    "open(out, 'w', encoding='utf-8').write('<testsuite><testcase name=\"run' + n + '\"/></testsuite>')"
)


def test_run_command(tmp_path, capsys):
    out = tmp_path / "runs"
    code = main(["run", "-n", "3", "-o", str(out), "-q", "--", sys.executable, "-c", SCRIPT, "{out}"])
    assert code == 0
    assert sorted(p.name for p in out.iterdir()) == ["run-1.xml", "run-2.xml", "run-3.xml"]
    assert 'name="run2"' in (out / "run-2.xml").read_text(encoding="utf-8")


def test_run_reports_missing_output(tmp_path, capsys):
    code = main(["run", "-n", "2", "-o", str(tmp_path), "-q", "--", sys.executable, "-c", "pass", "{out}"])
    assert code == 2
    assert "wrote no" in capsys.readouterr().err


def test_run_needs_a_command_and_placeholder(tmp_path):
    assert main(["run", "-o", str(tmp_path)]) == 2
    assert main(["run", "-o", str(tmp_path), "--", "echo", "hi"]) == 2


def test_run_many_validates_runs(tmp_path):
    with pytest.raises(ValueError):
        run_many(["x", "{out}"], 0, str(tmp_path))


def test_build_command():
    assert build_command(["a", "--x={out}", "{i}"], "f.xml", 3) == ["a", "--x=f.xml", "3"]


def test_main_switches_non_utf8_streams_to_utf8(monkeypatch, tmp_path):
    import io

    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stream)
    base = tmp_path / "r.jsonl"
    base.write_text('{"id": "a", "status": "pass"}\n', encoding="utf-8")
    assert main(["compare", "--base", str(base), "--head", str(base), "--no-step-summary"]) == 0
    stream.flush()
    assert "No significant regressions" in raw.getvalue().decode("utf-8")
