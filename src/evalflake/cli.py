"""Command line interface: ``evalflake compare | audit | run``."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .compare import compare, parse_fail_on
from .parsers import ParseError, load
from .report import (
    render_audit,
    render_json,
    render_markdown,
    render_text,
    stdout_color,
    write_step_summary,
)
from .runner import run_many

EXIT_OK = 0
EXIT_GATE = 1
EXIT_USAGE = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evalflake",
        description="Tell real LLM eval regressions apart from noise.",
    )
    parser.add_argument("--version", action="version", version=f"evalflake {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    cmp = sub.add_parser("compare", help="compare base runs with head runs and gate on real regressions")
    cmp.add_argument(
        "--base",
        nargs="+",
        required=True,
        metavar="PATH",
        help="result files, globs or directories from the base branch",
    )
    cmp.add_argument(
        "--head",
        nargs="+",
        required=True,
        metavar="PATH",
        help="result files, globs or directories from the change under test",
    )
    cmp.add_argument(
        "--alpha", type=float, default=0.05, help="significance level after Holm correction (default: 0.05)"
    )
    cmp.add_argument(
        "--fail-on",
        default="regression",
        help="comma separated verdicts that make the exit code 1 "
        "(default: regression; e.g. regression,error,inconclusive)",
    )
    cmp.add_argument(
        "--format",
        choices=["text", "markdown", "json"],
        default="text",
        help="what to print on stdout (default: text)",
    )
    cmp.add_argument("--markdown", metavar="FILE", help="also write a Markdown report (for PR comments)")
    cmp.add_argument("--json", metavar="FILE", help="also write a JSON report")
    cmp.add_argument("--show-stable", action="store_true", help="list stable cases too")
    cmp.add_argument(
        "--no-step-summary",
        action="store_true",
        help="do not append to $GITHUB_STEP_SUMMARY in GitHub Actions",
    )

    aud = sub.add_parser("audit", help="find which evals are stable enough to gate on")
    aud.add_argument("paths", nargs="+", metavar="PATH", help="result files, globs or directories")

    run = sub.add_parser("run", help="run an eval command N times, one result file per run")
    run.add_argument("-n", "--runs", type=int, default=5, help="number of runs (default: 5)")
    run.add_argument("-o", "--out", required=True, help="directory for the result files")
    run.add_argument("--ext", default="xml", help="result file extension (default: xml)")
    run.add_argument("-q", "--quiet", action="store_true", help="hide the command's own output")
    run.add_argument(
        "cmd", nargs=argparse.REMAINDER, help="command after --, with {out} where the result file goes"
    )
    return parser


def _cmd_compare(args: argparse.Namespace) -> int:
    fail_on = parse_fail_on(args.fail_on)
    base = load(args.base)
    head = load(args.head)
    result = compare(base, head, alpha=args.alpha)
    markdown = render_markdown(result, base, head)
    if args.format == "json":
        sys.stdout.write(render_json(result))
    elif args.format == "markdown":
        sys.stdout.write(markdown)
    else:
        print(render_text(result, base, head, color=stdout_color(), show_stable=args.show_stable))
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8") as handle:
            handle.write(markdown)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(render_json(result))
    if not args.no_step_summary:
        write_step_summary(markdown)
    return EXIT_GATE if result.should_fail(fail_on) else EXIT_OK


def _cmd_audit(args: argparse.Namespace) -> int:
    print(render_audit(load(args.paths), color=stdout_color()))
    return EXIT_OK


def _cmd_run(args: argparse.Namespace) -> int:
    command = list(args.cmd)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("evalflake run: give the command after --", file=sys.stderr)
        return EXIT_USAGE
    records = run_many(command, args.runs, args.out, ext=args.ext, quiet=args.quiet)
    missing = [r for r in records if not r.produced]
    for record in missing:
        print(
            f"evalflake: run {record.index} wrote no {record.output} (exit code {record.returncode})",
            file=sys.stderr,
        )
    done = len(records) - len(missing)
    print(f"evalflake: {done}/{len(records)} result file(s) in {args.out}", file=sys.stderr)
    return EXIT_USAGE if missing else EXIT_OK


def _utf8_streams() -> None:
    """Windows pipes default to cp1252, which cannot print the verdict icons."""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _utf8_streams()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            return _cmd_compare(args)
        if args.command == "audit":
            return _cmd_audit(args)
        return _cmd_run(args)
    except (ParseError, ValueError, OSError) as exc:
        print(f"evalflake: error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
