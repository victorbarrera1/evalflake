"""Render a :class:`Comparison` as terminal text, Markdown or JSON."""

from __future__ import annotations

import json
import os
import sys
from typing import TextIO

from .compare import CaseResult, Comparison, Verdict
from .model import CaseStats, ResultSet

_COLORS = {
    Verdict.REGRESSION: "31;1",
    Verdict.ERROR: "35",
    Verdict.INCONCLUSIVE: "33",
    Verdict.NEW: "36",
    Verdict.IMPROVED: "32",
    Verdict.FLAKY: "33",
    Verdict.STILL_FAILING: "90",
    Verdict.REMOVED: "90",
    Verdict.STABLE: "32",
}

_ICONS = {
    Verdict.REGRESSION: "✗",
    Verdict.ERROR: "!",
    Verdict.INCONCLUSIVE: "?",
    Verdict.NEW: "+",
    Verdict.IMPROVED: "↑",
    Verdict.FLAKY: "~",
    Verdict.STILL_FAILING: "·",
    Verdict.REMOVED: "-",
    Verdict.STABLE: "✓",
}

_EXPLAIN = {
    Verdict.REGRESSION: "pass rate dropped and the drop is statistically significant",
    Verdict.ERROR: "could not run on head (errors are not counted as failures)",
    Verdict.INCONCLUSIVE: "dropped, but not enough runs to tell it from noise",
    Verdict.NEW: "only present on head",
    Verdict.IMPROVED: "pass rate went up significantly",
    Verdict.FLAKY: "noisy on at least one side, no significant change",
    Verdict.STILL_FAILING: "already failing on base, not caused by this change",
    Verdict.REMOVED: "only present on base",
    Verdict.STABLE: "passed every run on both sides",
}


def use_color(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(stream, "isatty") and stream.isatty()


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def _paint(text: str, code: str, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _stats(stats: CaseStats | None) -> str:
    return "—" if stats is None else stats.label()


def _detail(case: CaseResult) -> str:
    parts: list[str] = []
    if case.p_value is not None and case.verdict in (Verdict.REGRESSION, Verdict.IMPROVED):
        parts.append(f"p={case.p_value:.3g}")
    if case.verdict is Verdict.INCONCLUSIVE:
        if case.suggest_runs:
            parts.append(f"needs ~{case.suggest_runs} runs/side to decide")
        else:
            parts.append("drop too small to confirm cheaply")
    return ", ".join(parts)


def overall_line(result: ResultSet) -> str:
    passed = sum(s.passed for _, s in result)
    valid = sum(s.valid for _, s in result)
    errors = sum(s.errors for _, s in result)
    if not valid:
        return "no gradable runs"
    text = f"{passed / valid:.1%} pass ({passed}/{valid})"
    if errors:
        text += f", {errors} could not run"
    return text


def _display_names(ids: list[str]) -> dict[str, str]:
    """Drop the module path every case shares, so long ids stay readable."""
    prefix = os.path.commonprefix(ids) if len(ids) > 1 else ""
    module_part = prefix.split("::")[0]
    cut = max(module_part.rfind("."), module_part.rfind("/"))
    if cut < 0:
        return {i: i for i in ids}
    return {i: i[cut + 1 :] for i in ids}


def render_text(
    cmp: Comparison, base: ResultSet, head: ResultSet, color: bool = False, show_stable: bool = False
) -> str:
    names = _display_names([c.case_id for c in cmp.cases])
    shown, hidden = [], 0
    for case in cmp.cases:
        quiet = case.verdict is Verdict.STABLE and not (case.head and case.head.errors)
        if quiet and not show_stable:
            hidden += 1
        else:
            shown.append(case)
    width = min(max([len(names[c.case_id]) for c in shown] + [4]), 60)
    bw = max([len(_stats(c.base)) for c in shown] + [4])
    hw = max([len(_stats(c.head)) for c in shown] + [4])

    lines = [
        f"evalflake · base: {_plural(cmp.base_runs, 'run')} · head: {_plural(cmp.head_runs, 'run')}"
        f" · alpha={cmp.alpha}",
        "",
    ]
    if shown:
        lines.append(f"  {'case':<{width}}  {'base':>{bw}}  {'head':>{hw}}  verdict")
    for case in shown:
        name = names[case.case_id]
        name = name if len(name) <= width else "…" + name[-(width - 1) :]
        verdict = _paint(f"{_ICONS[case.verdict]} {case.verdict.value}", _COLORS[case.verdict], color)
        detail = _detail(case)
        lines.append(
            f"  {name:<{width}}  {_stats(case.base):>{bw}}  {_stats(case.head):>{hw}}  {verdict}"
            + (f"  {detail}" if detail else "")
        )
    if hidden:
        lines.append(_paint(f"  … {_plural(hidden, 'stable case')} hidden (--show-stable)", "90", color))
    lines.append("")
    lines.append(f"  base  {overall_line(base)}")
    lines.append(f"  head  {overall_line(head)}")
    lines.append("")
    for sentence in _summary(cmp, color):
        lines.append("  " + sentence)
    return "\n".join(lines)


def _summary(cmp: Comparison, color: bool = False) -> list[str]:
    """Headline plus how a naive any-failure gate would have judged the change."""
    regressions = cmp.counts.get(Verdict.REGRESSION, 0)
    if regressions:
        headline = _paint(f"{_plural(regressions, 'real regression')}.", "31;1", color)
    else:
        headline = _paint("No significant regressions.", "32;1", color)
    naive = cmp.naive_failures
    if not naive:
        return [headline]
    noise = max(naive - regressions, 0)
    return [
        headline,
        f"A strict any-failure gate would have flagged {_plural(naive, 'case')};"
        f" {noise} of them {'looks' if noise == 1 else 'look'} like noise, flakiness or old failures.",
    ]


def render_markdown(cmp: Comparison, base: ResultSet, head: ResultSet) -> str:
    regressions = cmp.counts.get(Verdict.REGRESSION, 0)
    status = "❌" if regressions else "✅"
    summary = _summary(cmp)
    out = [f"### {status} evalflake: {summary[0]}", ""]
    if len(summary) > 1:
        out += [summary[1], ""]
    out.append(f"Base: {cmp.base_runs} run(s), {overall_line(base)}  ")
    out.append(f"Head: {cmp.head_runs} run(s), {overall_line(head)}")
    out.append("")
    rows = [c for c in cmp.cases if c.verdict is not Verdict.STABLE]
    if rows:
        out.append("| | Case | Base | Head | Verdict | Notes |")
        out.append("|---|---|---|---|---|---|")
        for case in rows:
            out.append(
                f"| {_ICONS[case.verdict]} | `{case.case_id}` | {_stats(case.base)} | "
                f"{_stats(case.head)} | **{case.verdict.value}** | {_detail(case)} |"
            )
        out.append("")
    stable = cmp.counts.get(Verdict.STABLE, 0)
    if stable:
        out.append(f"{_plural(stable, 'stable case')} not shown.")
        out.append("")
    out.append("<details><summary>What the verdicts mean</summary>")
    out.append("")
    for verdict, text in _EXPLAIN.items():
        out.append(f"- **{verdict.value}**: {text}")
    out.append("")
    out.append("</details>")
    return "\n".join(out) + "\n"


def render_json(cmp: Comparison) -> str:
    def stats(s: CaseStats | None) -> dict[str, int] | None:
        if s is None:
            return None
        return {"passed": s.passed, "failed": s.failed, "errors": s.errors, "skipped": s.skipped}

    payload = {
        "alpha": cmp.alpha,
        "base_runs": cmp.base_runs,
        "head_runs": cmp.head_runs,
        "counts": {v.value: n for v, n in cmp.counts.items()},
        "naive_failures": cmp.naive_failures,
        "cases": [
            {
                "id": c.case_id,
                "verdict": c.verdict.value,
                "base": stats(c.base),
                "head": stats(c.head),
                "p_value": c.p_value,
                "suggest_runs": c.suggest_runs,
            }
            for c in cmp.cases
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def render_audit(result: ResultSet, color: bool = False) -> str:
    """Per-case stability report for a single set of runs."""
    names = _display_names(list(result.cases))
    width = min(max([len(n) for n in names.values()] + [4]), 60)
    sw = max([len(s.label()) for _, s in result] + [4])
    lines = [f"evalflake audit · {_plural(result.runs, 'run')} · {_plural(len(result), 'case')}", ""]
    counts = {"safe": 0, "flaky": 0, "failing": 0, "broken": 0, "errors": 0}
    for case_id, stats in result:
        rate = stats.pass_rate
        if rate is None:
            counts["broken"] += 1
            tag = _paint("! could not run", "35", color)
        elif rate == 0.0:
            counts["failing"] += 1
            tag = _paint("· always fails", "90", color)
        elif rate < 1.0:
            counts["flaky"] += 1
            tag = _paint(f"~ flaky ({rate:.0%})", "33", color)
        elif stats.errors:
            counts["errors"] += 1
            tag = _paint(f"! passes, but {_plural(stats.errors, 'run')} could not run", "35", color)
        else:
            counts["safe"] += 1
            tag = _paint("✓ safe to gate", "32", color)
        name = names[case_id]
        name = name if len(name) <= width else "…" + name[-(width - 1) :]
        lines.append(f"  {name:<{width}}  {stats.label():>{sw}}  {tag}")
    lines.append("")
    lines.append(
        f"  {counts['safe']} safe to gate · {counts['flaky']} flaky · {counts['failing']} always fail"
        f" · {counts['errors'] + counts['broken']} with errors"
    )
    if counts["flaky"]:
        lines.append("  Flaky cases belong in a trend report, not in a blocking gate.")
    return "\n".join(lines)


def write_step_summary(markdown: str) -> bool:
    """Append to the GitHub Actions job summary when running in Actions."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return False
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(markdown)
    return True


def stdout_color() -> bool:
    return use_color(sys.stdout)
