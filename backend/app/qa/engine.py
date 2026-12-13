"""QA engine: runs enabled rules over normalized frames. Deterministic and side-effect free."""

from __future__ import annotations

from app.qa.rules import RULES
from app.qa.types import Finding, Frame, RuleSetSpec

ENGINE_VERSION = "1.0.0"


class UnknownRuleError(ValueError):
    pass


def run(frames: list[Frame], ruleset: RuleSetSpec) -> list[Finding]:
    unknown = set(ruleset.rules) - set(RULES)
    if unknown:
        raise UnknownRuleError(f"unknown rule ids: {sorted(unknown)}")
    ordered = sorted(frames, key=lambda f: f.frame_index)
    findings: list[Finding] = []
    for rule_id in sorted(ruleset.rules):
        spec = ruleset.rules[rule_id]
        if spec.enabled:
            findings.extend(RULES[rule_id](ordered, ruleset.config, spec.params, spec.severity))
    return sorted(findings, key=Finding.sort_key)
