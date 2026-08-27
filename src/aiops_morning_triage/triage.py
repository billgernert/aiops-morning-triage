"""Isolate collectors, correlate in code, and preserve freshness and citations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Protocol


SEVERITY = {"info": 0, "warning": 1, "critical": 2}


@dataclass(frozen=True)
class Finding:
    source: str
    key: str
    severity: str
    summary: str
    observed_at: datetime


@dataclass(frozen=True)
class Correlated:
    key: str
    severity: str
    summaries: tuple[str, ...]
    citations: tuple[str, ...]


@dataclass(frozen=True)
class SourceState:
    source: str
    status: str
    newest: datetime | None


@dataclass(frozen=True)
class TriageResult:
    findings: tuple[Correlated, ...]
    sources: tuple[SourceState, ...]
    model_note: str | None


class Collector(Protocol):
    name: str
    def collect(self) -> Iterable[Finding]: ...


class EscalationModel(Protocol):
    def summarize(self, findings: tuple[Correlated, ...]) -> str: ...


def _correlate(findings: list[Finding]) -> tuple[Correlated, ...]:
    grouped: dict[str, list[Finding]] = {}
    for finding in findings:
        if finding.severity not in SEVERITY or not finding.key or not finding.source:
            continue
        grouped.setdefault(finding.key, []).append(finding)
    results = []
    for key, rows in grouped.items():
        severity = max(rows, key=lambda row: SEVERITY[row.severity]).severity
        results.append(Correlated(
            key,
            severity,
            tuple(sorted({row.summary for row in rows})),
            tuple(sorted({row.source for row in rows})),
        ))
    return tuple(sorted(results, key=lambda row: (-SEVERITY[row.severity], row.key)))


def collect_and_triage(
    collectors: Iterable[Collector],
    model: EscalationModel | None = None,
    now: datetime | None = None,
    freshness: timedelta = timedelta(hours=26),
) -> TriageResult:
    instant = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    all_findings = []
    states = []
    for collector in collectors:
        try:
            rows = list(collector.collect())
        except Exception:
            states.append(SourceState(collector.name, "failed", None))
            continue
        valid = [row for row in rows if isinstance(row, Finding)]
        newest = max((row.observed_at.astimezone(timezone.utc) for row in valid), default=None)
        status = "missing" if newest is None else "stale" if instant - newest > freshness else "current"
        states.append(SourceState(collector.name, status, newest))
        all_findings.extend(valid)
    correlated = _correlate(all_findings)
    note = None
    hard_cases = tuple(row for row in correlated if row.severity == "critical" and len(row.citations) > 1)
    if hard_cases and model is not None:
        try:
            note = model.summarize(hard_cases).strip() or None
        except Exception:
            note = "Model escalation failed. The deterministic findings remain available."
    return TriageResult(correlated, tuple(sorted(states, key=lambda row: row.source)), note)


def render(result: TriageResult) -> str:
    lines = ["Morning triage"]
    for state in result.sources:
        lines.append("source %s: %s" % (state.source, state.status))
    for finding in result.findings:
        lines.append("[%s] %s" % (finding.severity.upper(), finding.key))
        lines.extend("  %s" % summary for summary in finding.summaries)
        lines.append("  sources: %s" % ", ".join(finding.citations))
    if result.model_note:
        lines.append("model note: %s" % result.model_note)
    return "\n".join(lines) + "\n"
