import json

import pytest

from evalflake.model import Outcome
from evalflake.parsers import ParseError, expand_paths, load, normalize_case_id, parse_file

from .conftest import junit


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("test_x[1-5]", "test_x"),
        ("test_x[gpt-4o-2-5]", "test_x[gpt-4o]"),
        ("test_x[case-a]", "test_x[case-a]"),
        ("test_x", "test_x"),
    ],
)
def test_normalize_strips_pytest_repeat_counters(raw, expected):
    assert normalize_case_id(raw) == expected


def test_junit_outcomes(tmp_path):
    path = tmp_path / "r.xml"
    path.write_text(junit([("a", "pass"), ("b", "fail"), ("c", "error"), ("d", "skip")]))
    result = parse_file(str(path))
    stats = dict(result)
    assert stats["evals.test_bot::a"].passed == 1
    assert stats["evals.test_bot::b"].failed == 1
    assert stats["evals.test_bot::c"].errors == 1
    assert stats["evals.test_bot::d"].skipped == 1


def test_junit_repeated_cases_are_merged(tmp_path):
    path = tmp_path / "r.xml"
    path.write_text(junit([("a[1-3]", "pass"), ("a[2-3]", "fail"), ("a[3-3]", "pass")]))
    stats = dict(parse_file(str(path)))
    assert stats["evals.test_bot::a"].label() == "2/3"


def test_invalid_xml(tmp_path):
    path = tmp_path / "bad.xml"
    path.write_text("<nope")
    with pytest.raises(ParseError):
        parse_file(str(path))


def test_jsonl_records(tmp_path):
    path = tmp_path / "r.jsonl"
    rows = [
        {"id": "refund", "status": "pass"},
        {"id": "refund", "passed": False},
        {"name": "tone", "success": True},
        {"case": "lookup", "error": "HTTP 401"},
        {"testIdx": 3, "promptIdx": 1, "success": True},
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows))
    stats = dict(parse_file(str(path)))
    assert stats["refund"].label() == "1/2"
    assert stats["tone"].passed == 1
    assert stats["lookup"].errors == 1
    assert stats["prompt1:test3"].passed == 1


def test_json_list_and_nested_results(tmp_path):
    flat = tmp_path / "a.json"
    flat.write_text(json.dumps([{"id": "x", "status": "fail"}]))
    nested = tmp_path / "b.json"
    nested.write_text(json.dumps({"results": {"results": [{"description": "y", "success": True}]}}))
    assert dict(parse_file(str(flat)))["x"].failed == 1
    assert dict(parse_file(str(nested)))["y"].passed == 1


@pytest.mark.parametrize(
    "record",
    [{"status": "pass"}, {"id": "x"}, {"id": "x", "status": "maybe"}],
)
def test_bad_json_records(tmp_path, record):
    path = tmp_path / "r.json"
    path.write_text(json.dumps([record]))
    with pytest.raises(ParseError):
        parse_file(str(path))


def test_unknown_extension(tmp_path):
    path = tmp_path / "r.txt"
    path.write_text("")
    with pytest.raises(ParseError):
        parse_file(str(path))


def test_load_directories_and_globs(write_runs):
    folder = write_runs("base", [[("a", "pass")], [("a", "fail")]])
    assert len(expand_paths([folder])) == 2
    merged = load([folder + "/*.xml"])
    assert merged.runs == 2
    assert dict(merged)["evals.test_bot::a"].label() == "1/2"


def test_load_nothing_matched(tmp_path):
    with pytest.raises(ParseError):
        load([str(tmp_path / "missing" / "*.xml")])


def test_outcome_values():
    assert {o.value for o in Outcome} == {"pass", "fail", "error", "skip"}
