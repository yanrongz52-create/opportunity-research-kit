"""Intent gate — generic lexicon-based intent classification.

The closed product's intent gate uses a much richer rule set + LLM scoring.
Here we ship a tiny, transparent rule set that demonstrates the *shape* of
intent classification:

    - pain                  : explicit complaint phrasing
    - need                  : explicit unmet need or feature request
    - workaround            : user describes a hack / temporary fix
    - willingness_to_pay    : willingness to pay signal
    - migration             : looking to migrate from one tool to another
    - comparison            : comparing two or more tools
    - none                  : no actionable intent

CRITICAL ROUTE INVARIANT: product_signal posts are NEVER classified into a
user-pain intent.  Mirrors the real product's product-signal route-isolation
rule.  If a future contributor weakens this, tests will fail.
"""
from __future__ import annotations

import re
from typing import Iterable

from ..contracts import QualityCandidate, IntentCandidate, INTENT_LABELS
from ..utils.text import normalize_text, tokenize


# Each lexicon is intentionally generic and English+Chinese. The closed
# product's lexicons are much larger and platform-specific; those are IP.
_PAIN_PATTERNS = [
    (re.compile(r"\b(too\s+slow|laggy|frustrat\w+|annoying|breaks?\s+for\s+me)\b", re.I), "pain_en"),
    (re.compile(r"\b(crash\w+|broken|fails?\s+constantly)\b", re.I), "pain_break"),
    (re.compile(r"(卡|慢|崩溃|崩|烦|讨厌|难用)", re.I), "pain_zh"),
]
_NEED_PATTERNS = [
    (re.compile(r"\b(i\s+wish|i\s+need|wish\s+there\s+was|please\s+add)\b", re.I), "need_en"),
    (re.compile(r"\b(missing\s+feature|no\s+way\s+to)\b", re.I), "need_missing"),
    (re.compile(r"(希望.{0,4}(能|可以)|缺.{0,2}(功能|选项)|没.{0,2}办法)", re.I), "need_zh"),
]
_WORKAROUND_PATTERNS = [
    (re.compile(r"\b(workaround|hack|temporary\s+fix|use\s+\w+\s+instead)\b", re.I), "wa_en"),
    (re.compile(r"(临时方案|绕过|手动操作|workaround)", re.I), "wa_zh"),
]
_WTP_PATTERNS = [
    (re.compile(r"\b(i'?d\s+pay|happy\s+to\s+pay|worth\s+\$\d+|willing\s+to\s+pay)\b", re.I), "wtp_en"),
    (re.compile(r"(愿意付费|愿意花钱|要钱也行|值这个价)", re.I), "wtp_zh"),
]
_MIGRATION_PATTERNS = [
    (re.compile(r"\b(switching\s+from|moving\s+away\s+from|leaving\s+\w+\s+for)\b", re.I), "mig_en"),
    (re.compile(r"(从.{1,8}迁移|换掉|不再用)", re.I), "mig_zh"),
]
_COMPARISON_PATTERNS = [
    (re.compile(r"\b(\w+\s+vs\.?\s+\w+|compared\s+to\s+\w+)\b", re.I), "cmp_en"),
    (re.compile(r"(.{1,8}对比.{1,8}|.{1,8}和.{1,8}哪个)", re.I), "cmp_zh"),
]


# Intent priority: pain > need > workaround > willingness_to_pay > migration > comparison > none.
# product_signal route can only emit comparison / none — never pain / need
# (that's user-pain territory).
_USER_PAIN_INTENT_ORDER = [
    ("pain", _PAIN_PATTERNS),
    ("need", _NEED_PATTERNS),
    ("workaround", _WORKAROUND_PATTERNS),
    ("willingness_to_pay", _WTP_PATTERNS),
    ("migration", _MIGRATION_PATTERNS),
    ("comparison", _COMPARISON_PATTERNS),
]
_PRODUCT_SIGNAL_INTENT_ORDER = [
    ("comparison", _COMPARISON_PATTERNS),
]


def _classify(body: str, *, allowed: list) -> tuple[str, float, list[str]]:
    """Returns (intent, confidence, signals) for `body` against `allowed`."""
    text = normalize_text(body)
    if not text:
        return ("none", 0.0, [])
    matched_signals: list[str] = []
    for label, patterns in allowed:
        for rx, tag in patterns:
            if rx.search(text):
                matched_signals.append(tag)
                # First match wins: labels are tried in priority order, so a
                # single matched signal determines the label. Fixed rule-based
                # confidence — a real classifier would return a learned score.
                conf = 0.55
                return (label, conf, matched_signals)
    return ("none", 0.0, [])


def apply_intent_gate(quality_candidates: Iterable[QualityCandidate]) -> list[IntentCandidate]:
    """Run intent classification on every QualityCandidate.

    Enforces the route invariant: product_signal candidates are only ever
    labelled with comparison or none. user_pain candidates can take any
    label in INTENT_LABELS minus the product_signal-only constraints.
    """
    out: list[IntentCandidate] = []
    for q in quality_candidates:
        if q.route == "product_signal":
            allowed = _PRODUCT_SIGNAL_INTENT_ORDER
        else:
            allowed = _USER_PAIN_INTENT_ORDER

        intent, confidence, signals = _classify(q.body, allowed=allowed)
        assert intent in INTENT_LABELS, f"intent_gate produced unknown label: {intent}"

        # ROUTE INVARIANT — fail fast if a future change weakens it.
        if q.route == "product_signal" and intent in (
                "pain", "need", "workaround", "willingness_to_pay", "migration"):
            raise AssertionError(
                f"route invariant violated: product_signal post {q.post_id} got intent={intent}"
            )

        tokens = tokenize(q.body)
        out.append(IntentCandidate(
            post_id=q.post_id,
            platform_kind=q.platform_kind,
            route=q.route,
            body=q.body,
            title=q.title,
            created_at=q.created_at,
            intent=intent,
            intent_confidence=round(confidence, 3),
            intent_signals=signals,
            tokens=tokens,
        ))
    return out


def intent_gate_stats(intent_candidates: list[IntentCandidate]) -> dict:
    """Summary stats for the replay manifest."""
    by_intent: dict[str, int] = {}
    by_route_intent: dict[str, dict[str, int]] = {}
    for c in intent_candidates:
        by_intent[c.intent] = by_intent.get(c.intent, 0) + 1
        by_route_intent.setdefault(c.route, {})
        by_route_intent[c.route][c.intent] = by_route_intent[c.route].get(c.intent, 0) + 1
    actionable = sum(1 for c in intent_candidates if c.intent != "none")
    return {
        "total": len(intent_candidates),
        "actionable": actionable,
        "by_intent": by_intent,
        "by_route_intent": by_route_intent,
    }
