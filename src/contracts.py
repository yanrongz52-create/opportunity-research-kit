"""Public data contracts for opportunity-research-kit.

Each stage of the pipeline emits a typed dataclass. The field names are
intentionally generic; they do not expose internal table names from the
closed product. See ``docs/02-data-contracts.md`` for the full spec.

Stages:
    RawPost              → ingest
    PlatformManifest     → describes a fixture batch
    QualityCandidate     → after quality gate
    IntentCandidate      → after intent gate
    OpportunityCluster   → after clustering
    TrendMetric          → after trend computation
    ReplayManifest       → audit record of a full pipeline run
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


# Allowed platform "kind" categories. Generic taxonomy — does NOT reveal the
# specific platforms collected by the closed product.
PLATFORM_KINDS = frozenset({"forum", "code_issue", "app_review", "product_signal"})

# Allowed route values. Critical safety invariant: product_signal posts must
# never propagate into the user_pain route.  Mirrors the real product's
# product-signal route-isolation rule.
ROUTES = frozenset({"user_pain", "product_signal"})

# Allowed intent labels. Intentionally a small, generic set; the closed
# product uses a much richer rubric that is product IP.
INTENT_LABELS = frozenset({
    "pain",                  # explicit pain or frustration
    "need",                  # explicit unmet need or feature request
    "workaround",            # user describing a hack / temporary fix
    "willingness_to_pay",    # any signal of willingness to pay
    "migration",             # migrating away from X / looking for replacement
    "comparison",            # comparing two or more tools
    "none",                  # no actionable intent
})


@dataclass
class RawPost:
    """A single ingested post or comment.

    The collector contract: a post is uniquely identified by
    (platform, external_id, repo?). The collector also records the original
    publish/update time as ``created_at`` in ISO-8601 UTC.
    """
    post_id: str            # local id assigned by the ingest layer (uuid or seq)
    platform_kind: str      # one of PLATFORM_KINDS
    platform_name: str      # short opaque identifier (e.g. "forum_a"); NOT a real platform name
    external_id: str        # the platform's own id; opaque string
    title: Optional[str]
    body: str
    author_hash: Optional[str]    # never raw username — caller hashes
    created_at: str         # ISO-8601 UTC
    route: str              # one of ROUTES
    repo: Optional[str] = None    # required when platform_kind == "code_issue"
    lang: Optional[str] = None    # "en" / "zh" / "mixed" / None
    raw_score: Optional[int] = None  # original platform score (upvotes/reactions)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PlatformManifest:
    """Description of a fixture batch (or a real platform's contract).

    Fields documented here mirror the versioned-contract discipline used in
    the closed product without exposing the real platform list. The closed
    product additionally enforces per-platform time-window audits.
    """
    platform_name: str
    platform_kind: str
    window_start: str           # ISO-8601 UTC inclusive
    window_end: str             # ISO-8601 UTC exclusive
    expected_route: str         # user_pain | product_signal
    description: str = ""
    notes: list[str] = field(default_factory=list)


@dataclass
class QualityCandidate:
    """A RawPost that survived the quality gate.

    The closed product's quality gate uses a 130-signal-word dictionary and
    platform-specific weights. This kit uses only generic boundary rules
    (length / ads / bots) — the dictionary and weights are NOT included.
    """
    post_id: str
    platform_kind: str
    route: str
    body: str
    title: Optional[str]
    created_at: str
    quality_score: float        # 0.0–1.0 generic score (length-norm + boundary checks)
    quality_reason: str         # short tag explaining why it passed
    char_count: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class IntentCandidate:
    """A QualityCandidate that has been labelled with an intent."""
    post_id: str
    platform_kind: str
    route: str
    body: str
    title: Optional[str]
    created_at: str
    intent: str                 # one of INTENT_LABELS
    intent_confidence: float    # 0.0–1.0 generic rule-based score
    intent_signals: list[str] = field(default_factory=list)
    # Tokens kept on the candidate so clustering doesn't tokenize twice.
    tokens: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ClusterMember:
    """A single post inside an OpportunityCluster, with its similarity to centroid."""
    post_id: str
    similarity: float
    role: str                   # "primary" | "related"


@dataclass
class OpportunityCluster:
    """A group of similar IntentCandidates representing one opportunity."""
    cluster_id: str
    label: str                  # short generic label derived from top tokens
    member_count: int
    members: list[ClusterMember]
    centroid_tokens: list[str]
    first_seen: str             # earliest created_at among members
    last_seen: str              # latest created_at among members
    distinct_platforms: int
    distinct_routes: int
    # Provenance for every cluster member — used by docs/04 to argue why
    # a single LLM-generated cluster summary needs at least one source.
    source_post_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["members"] = [asdict(m) for m in self.members]
        return d


@dataclass
class TrendMetric:
    """Time-window aggregation for one cluster.

    The closed product's trend metric layer has 4 scopes + denominator +
    normalized growth + 7d/30d windows + confidence tiers. This kit ships
    only a minimal day-count + first-seen / last-seen view.  ``growth_flag``
    is a coarse 'rising' | 'flat' | 'spiking' tag, NOT a real growth rate.
    """
    cluster_id: str
    label: str
    member_count: int
    first_seen_day: str
    last_seen_day: str
    day_counts: dict           # YYYY-MM-DD -> int
    distinct_platforms: int
    growth_flag: str            # "rising" | "flat" | "spiking" | "single_day"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ReplayManifest:
    """End-of-run audit record. Mirrors the closed product's discipline of
    emitting a manifest after every replay run so future re-runs can verify
    identical behaviour without diffing every artifact.
    """
    run_id: str
    started_at: str
    finished_at: str
    fixture_path: str
    counts: dict                # {raw, quality, intent, cluster, trend}
    invariants: dict            # boolean / counter invariants verified
    warnings: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


__all__ = [
    "PLATFORM_KINDS", "ROUTES", "INTENT_LABELS",
    "RawPost", "PlatformManifest",
    "QualityCandidate", "IntentCandidate",
    "ClusterMember", "OpportunityCluster",
    "TrendMetric", "ReplayManifest",
]
