"""Readers for eval result files.

Supported inputs:

* **JUnit XML**: pytest ``--junitxml``, DeepEval (it runs on pytest),
  promptfoo ``--output results.junit.xml`` and most other test runners.
* **JSON / JSONL**: one record per case execution, with an id and a status.
"""

from __future__ import annotations

import glob
import json
import os
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator

from .model import Outcome, ResultSet

# pytest-repeat ids look like ``test_x[2-5]`` or ``test_x[param-2-5]``.
_REPEAT_SUFFIX = re.compile(r"(\[|-)\d+-\d+\]$")

_ID_KEYS = ("id", "case", "name", "test", "description")
_PASS_WORDS = {"pass", "passed", "ok", "success", "true"}
_FAIL_WORDS = {"fail", "failed", "failure", "false"}
_ERROR_WORDS = {"error", "errored", "crash", "timeout"}
_SKIP_WORDS = {"skip", "skipped"}


class ParseError(ValueError):
    """Raised when a result file cannot be understood."""


def normalize_case_id(case_id: str) -> str:
    """Strip repeat counters so that repeated executions share one id."""
    case_id = case_id.strip()

    def _replace(match: re.Match[str]) -> str:
        return "]" if match.group(1) == "-" else ""

    return _REPEAT_SUFFIX.sub(_replace, case_id)


def parse_junit(path: str) -> ResultSet:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise ParseError(f"{path}: not valid XML ({exc})") from exc
    return ResultSet.from_outcomes(_junit_outcomes(root))


def _junit_outcomes(root: ET.Element) -> Iterator[tuple[str, Outcome]]:
    for case in root.iter("testcase"):
        name = case.get("name") or ""
        classname = case.get("classname") or ""
        case_id = f"{classname}::{name}" if classname else name
        children = {child.tag for child in case}
        if "error" in children:
            outcome = Outcome.ERROR
        elif "failure" in children:
            outcome = Outcome.FAIL
        elif "skipped" in children:
            outcome = Outcome.SKIP
        else:
            outcome = Outcome.PASS
        yield normalize_case_id(case_id), outcome


def parse_json(path: str) -> ResultSet:
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    records: list[dict]
    stripped = text.lstrip()
    if path.endswith(".jsonl") or (stripped.startswith("{") and "\n{" in stripped):
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("results", data.get("cases", data))
            if isinstance(data, dict):  # promptfoo nests results.results
                data = data.get("results", [])
        if not isinstance(data, list):
            raise ParseError(f"{path}: expected a list of records")
        records = data
    return ResultSet.from_outcomes(_json_outcome(path, rec) for rec in records)


def _json_outcome(path: str, record: dict) -> tuple[str, Outcome]:
    if not isinstance(record, dict):
        raise ParseError(f"{path}: every record must be an object")
    case_id = None
    for key in _ID_KEYS:
        if record.get(key) not in (None, ""):
            case_id = str(record[key])
            break
    if case_id is None and "testIdx" in record:
        case_id = f"prompt{record.get('promptIdx', 0)}:test{record['testIdx']}"
    if case_id is None:
        raise ParseError(f"{path}: record has no id ({', '.join(_ID_KEYS)}): {record!r}")
    return normalize_case_id(case_id), _json_status(path, record)


def _json_status(path: str, record: dict) -> Outcome:
    if "status" in record or "outcome" in record:
        word = str(record.get("status", record.get("outcome"))).lower()
        if word in _PASS_WORDS:
            return Outcome.PASS
        if word in _FAIL_WORDS:
            return Outcome.FAIL
        if word in _ERROR_WORDS:
            return Outcome.ERROR
        if word in _SKIP_WORDS:
            return Outcome.SKIP
        raise ParseError(f"{path}: unknown status {word!r}")
    if record.get("error"):
        return Outcome.ERROR
    for key in ("passed", "success", "pass"):
        if key in record:
            return Outcome.PASS if record[key] else Outcome.FAIL
    raise ParseError(f"{path}: record has no status/passed/success field: {record!r}")


def parse_file(path: str) -> ResultSet:
    lowered = path.lower()
    if lowered.endswith(".xml"):
        return parse_junit(path)
    if lowered.endswith((".json", ".jsonl")):
        return parse_json(path)
    raise ParseError(f"{path}: unsupported file type (use .xml, .json or .jsonl)")


def expand_paths(patterns: Iterable[str]) -> list[str]:
    """Expand globs and directories into a sorted list of result files."""
    found: list[str] = []
    for pattern in patterns:
        if os.path.isdir(pattern):
            for name in sorted(os.listdir(pattern)):
                if name.lower().endswith((".xml", ".json", ".jsonl")):
                    found.append(os.path.join(pattern, name))
            continue
        matches = sorted(glob.glob(pattern))
        if not matches and os.path.exists(pattern):
            matches = [pattern]
        found.extend(matches)
    return found


def load(patterns: Iterable[str]) -> ResultSet:
    """Load and merge every result file matched by ``patterns``."""
    paths = expand_paths(patterns)
    if not paths:
        raise ParseError(f"no result files matched: {' '.join(patterns)}")
    merged = ResultSet()
    for path in paths:
        merged.merge(parse_file(path))
    return merged
