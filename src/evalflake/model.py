"""Core data model: per-case outcome counts collected from one or more eval runs."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from enum import Enum


class Outcome(str, Enum):
    """Result of a single execution of a single eval case."""

    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"  # the case could not run (timeout, 401, crash in setup...)
    SKIP = "skip"


@dataclass
class CaseStats:
    """How often one eval case passed, failed or could not run."""

    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0

    def add(self, outcome: Outcome) -> None:
        if outcome is Outcome.PASS:
            self.passed += 1
        elif outcome is Outcome.FAIL:
            self.failed += 1
        elif outcome is Outcome.ERROR:
            self.errors += 1
        else:
            self.skipped += 1

    def merge(self, other: CaseStats) -> None:
        self.passed += other.passed
        self.failed += other.failed
        self.errors += other.errors
        self.skipped += other.skipped

    @property
    def valid(self) -> int:
        """Runs that produced an answer we can grade (errors and skips excluded)."""
        return self.passed + self.failed

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors + self.skipped

    @property
    def pass_rate(self) -> float | None:
        if self.valid == 0:
            return None
        return self.passed / self.valid

    def label(self) -> str:
        """Compact human label such as ``4/5`` or ``3/4 (+1 err)``."""
        text = f"{self.passed}/{self.valid}" if self.valid else "-"
        if self.errors:
            text += f" (+{self.errors} err)"
        return text


@dataclass
class ResultSet:
    """Aggregated outcomes for every case seen on one side (base or head)."""

    cases: dict[str, CaseStats] = field(default_factory=dict)
    runs: int = 0  # number of result files that were merged in

    def record(self, case_id: str, outcome: Outcome) -> None:
        self.cases.setdefault(case_id, CaseStats()).add(outcome)

    def merge(self, other: ResultSet) -> None:
        for case_id, stats in other.cases.items():
            self.cases.setdefault(case_id, CaseStats()).merge(stats)
        self.runs += other.runs

    def __iter__(self) -> Iterator[tuple[str, CaseStats]]:
        return iter(sorted(self.cases.items()))

    def __len__(self) -> int:
        return len(self.cases)

    @classmethod
    def from_outcomes(cls, outcomes: Iterable[tuple[str, Outcome]], runs: int = 1) -> ResultSet:
        result = cls(runs=runs)
        for case_id, outcome in outcomes:
            result.record(case_id, outcome)
        return result
