"""Validation report structures and verdict logic (Document 4 §5, §7)."""

from __future__ import annotations

from dataclasses import dataclass, field


class Severity:
    HARD = "Hard"      # violation blocks the pipeline
    WARN = "Warn"      # surfaced but non-blocking (in development)
    METRIC = "Metric"  # a scored gate with a threshold


@dataclass
class RuleResult:
    rule_id: str
    layer: str
    severity: str
    passed: bool
    violations: int = 0
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id, "layer": self.layer, "severity": self.severity,
            "passed": bool(self.passed), "violations": int(self.violations), "detail": self.detail,
        }


def rule(rule_id: str, layer: str, severity: str, violations: int, detail: str = "") -> RuleResult:
    return RuleResult(rule_id, layer, severity, passed=(violations == 0),
                      violations=int(violations), detail=detail)


@dataclass
class ValidationReport:
    results: list[RuleResult] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    def add(self, *results: RuleResult) -> None:
        self.results.extend(results)

    @property
    def verdict(self) -> str:
        for r in self.results:
            if r.severity in (Severity.HARD, Severity.METRIC) and not r.passed:
                return "FAIL"
        return "PASS"

    def summary(self) -> dict:
        by_sev: dict[str, dict[str, int]] = {}
        for r in self.results:
            b = by_sev.setdefault(r.severity, {"passed": 0, "failed": 0})
            b["passed" if r.passed else "failed"] += 1
        failing = [r.rule_id for r in self.results if not r.passed]
        return {
            "verdict": self.verdict,
            "counts_by_severity": by_sev,
            "failing_rules": failing,
            "metrics": self.metrics,
            "rules": [r.to_dict() for r in self.results],
        }
