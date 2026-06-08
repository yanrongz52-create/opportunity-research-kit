"""Quality gate — generic boundary rules.

The closed product's quality gate uses a 130-signal-word lexicon and per-
platform weight tables. Those are product IP and are NOT shipped in this
kit.  What ships here is the *frame*:

    - empty / too short → drop
    - obvious ad pattern → drop
    - obvious bot signature → drop
    - dedup by content_hash
    - quality_score is a length-normalized rough score, not a real model

A real deployment is expected to replace the signal lists / weights /
classifier with its own (private) implementation while keeping the
``QualityCandidate`` contract intact.
"""
from __future__ import annotations

import re
from typing import Iterable

from ..contracts import RawPost, QualityCandidate
from ..utils.text import normalize_text, count_chars, is_short_text
from ..utils.hashing import content_hash


# Intentionally tiny, very obvious patterns.  A production deployment plugs
# its own lexicons in here.
_AD_PATTERNS = [
    re.compile(r"\bbuy\s+now\b", re.I),
    re.compile(r"\bdiscount\s+code\b", re.I),
    re.compile(r"\b50%\s+off\b", re.I),
    re.compile(r"\bclick\s+here\b", re.I),
    re.compile(r"\bsubscribe\s+to\s+my\s+channel\b", re.I),
    re.compile(r"限时优惠", re.I),
    re.compile(r"加微信", re.I),
    re.compile(r"私聊", re.I),
]

_BOT_PATTERNS = [
    re.compile(r"^\s*\[bot\]", re.I),
    re.compile(r"^I am a bot[, ]", re.I),
    re.compile(r"\bbeep\s+boop\b", re.I),
    re.compile(r"automated\s+message", re.I),
]


def _looks_like_ad(text: str) -> bool:
    return any(p.search(text) for p in _AD_PATTERNS)


def _looks_like_bot(text: str) -> bool:
    return any(p.search(text) for p in _BOT_PATTERNS)


def _author_looks_like_bot(post: RawPost) -> bool:
    # Author hashes are opaque, so we can only detect bots via body. Kept as
    # an extension point.
    return False


def apply_quality_gate(posts: Iterable[RawPost],
                       *,
                       min_chars: int = 10) -> list[QualityCandidate]:
    """Run all RawPost through the boundary rules.

    Returns the QualityCandidate list. Dedupes by content_hash; the *first*
    occurrence of a duplicate wins, all subsequent ones are dropped.
    """
    seen_hashes: set[str] = set()
    out: list[QualityCandidate] = []
    for post in posts:
        body = post.body or ""
        if is_short_text(body, min_chars=min_chars):
            continue
        if _looks_like_ad(body):
            continue
        if _looks_like_bot(body) or _author_looks_like_bot(post):
            continue

        h = content_hash(
            platform=post.platform_name,
            body=body,
            repo=post.repo,
            title=post.title,
        )
        if h in seen_hashes:
            continue
        seen_hashes.add(h)

        n_chars = count_chars(body)
        # length-normalized rough score: maps [10..400] → ~[0.10..1.0]
        score = min(1.0, max(0.10, n_chars / 400.0))
        reason = f"len_ok({n_chars}) clean_body"

        out.append(QualityCandidate(
            post_id=post.post_id,
            platform_kind=post.platform_kind,
            route=post.route,
            body=body,
            title=post.title,
            created_at=post.created_at,
            quality_score=round(score, 3),
            quality_reason=reason,
            char_count=n_chars,
        ))
    return out


def quality_gate_stats(raw_count: int,
                       quality_candidates: list[QualityCandidate]) -> dict:
    """Summary stats for the replay manifest."""
    by_route: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for q in quality_candidates:
        by_route[q.route] = by_route.get(q.route, 0) + 1
        by_kind[q.platform_kind] = by_kind.get(q.platform_kind, 0) + 1
    return {
        "raw": raw_count,
        "kept": len(quality_candidates),
        "dropped": raw_count - len(quality_candidates),
        "by_route": by_route,
        "by_kind": by_kind,
    }
