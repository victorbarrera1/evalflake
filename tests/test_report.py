import json

from evalflake.compare import compare
from evalflake.report import render_audit, render_json, render_markdown, render_text, use_color

from .test_compare import side


def _cmp():
    base = side({"good": (5, 0, 0), "bad": (5, 0, 0), "old": (0, 5, 0)})
    head = side({"good": (5, 0, 0), "bad": (0, 5, 0), "old": (0, 5, 0)})
    return compare(base, head), base, head


def test_text_report_hides_stable_and_names_the_regression():
    cmp, base, head = _cmp()
    text = render_text(cmp, base, head)
    assert "bad" in text and "regression" in text
    assert "1 stable case hidden" in text
    assert "1 real regression." in text
    assert "would have flagged 2 cases; 1 of them looks like noise" in text
    assert "\033[" not in text


def test_text_report_can_show_stable_and_color():
    cmp, base, head = _cmp()
    text = render_text(cmp, base, head, color=True, show_stable=True)
    assert "good" in text and "\033[" in text


def test_markdown_report():
    cmp, base, head = _cmp()
    md = render_markdown(cmp, base, head)
    assert md.startswith("### ❌ evalflake")
    assert "| ✗ | `bad` | 5/5 | 0/5 | **regression** |" in md
    assert "<details>" in md


def test_markdown_all_good():
    base = side({"a": (5, 0, 0)})
    md = render_markdown(compare(base, base), base, base)
    assert md.startswith("### ✅ evalflake: No significant regressions.")


def test_json_report():
    cmp, _, _ = _cmp()
    data = json.loads(render_json(cmp))
    assert data["counts"]["regression"] == 1
    assert data["cases"][0]["id"] == "bad"
    assert data["cases"][0]["base"] == {"passed": 5, "failed": 0, "errors": 0, "skipped": 0}


def test_audit_report():
    result = side(
        {"steady": (5, 0, 0), "coin": (3, 2, 0), "dead": (0, 5, 0), "down": (0, 0, 5), "blip": (4, 0, 1)}
    )
    text = render_audit(result)
    assert "1 safe to gate · 1 flaky · 1 always fail · 2 with errors" in text
    assert "passes, but 1 run could not run" in text


def test_use_color_respects_env(monkeypatch):
    class Tty:
        def isatty(self):
            return True

    monkeypatch.setenv("NO_COLOR", "1")
    assert not use_color(Tty())
    monkeypatch.delenv("NO_COLOR")
    assert use_color(Tty())
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert use_color(object())


def test_text_report_trims_shared_module_path_and_shows_error_cases():
    base = side({"pkg.evals.test_bot::a": (5, 0, 0), "pkg.evals.test_bot::b": (5, 0, 0)})
    head = side({"pkg.evals.test_bot::a": (5, 0, 0), "pkg.evals.test_bot::b": (3, 0, 2)})
    text = render_text(compare(base, head), base, head)
    assert "  test_bot::b " in text
    assert "pkg.evals" not in text
    assert "3/3 (+2 err)" in text
