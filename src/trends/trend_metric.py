"""Trend metric — minimal day-window aggregation.

The closed product computes 4 scopes + denominator-aware normalized growth
+ 7d/30d windows + confidence tiers. This kit ships only:

    - day_counts (YYYY-MM-DD -> int)
    - first_seen_day / last_seen_day
    - growth_flag (coarse): rising | flat | spiking | single_day

``growth_flag`` is intentionally NOT a real growth rate. Raw count growth
without a denominator is misleading (one viral thread can dominate a day's
total). Docs/04 explains why; the closed product has the full v2 algorithm.
"""
from __future__ import annotations

from typing import Iterable

from ..contracts import OpportunityCluster, TrendMetric, IntentCandidate
from ..utils.time import day_bucket


def _day_counts_for_cluster(cluster: OpportunityCluster,
                            cand_by_id: dict[str, IntentCandidate]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for m in cluster.members:
        cand = cand_by_id.get(m.post_id)
        if cand is None:
            continue
        day = day_bucket(cand.created_at)
        counts[day] = counts.get(day, 0) + 1
    return dict(sorted(counts.items()))


def _classify_growth(day_counts: dict[str, int]) -> str:
    """Coarse growth flag. Not a real rate.

    - 0 days        : "single_day"  (cluster only seen on one day)
    - last day > 2x avg of preceding days : "spiking"
    - last day > avg of preceding days    : "rising"
    - else                                : "flat"
    """
    if not day_counts:
        return "single_day"
    days = list(day_counts.keys())
    if len(days) == 1:
        return "single_day"
    last_val = day_counts[days[-1]]
    prior_vals = [day_counts[d] for d in days[:-1]]
    if not prior_vals:
        return "single_day"
    avg_prior = sum(prior_vals) / len(prior_vals)
    if avg_prior == 0:
        return "spiking" if last_val > 0 else "flat"
    if last_val >= 2 * avg_prior:
        return "spiking"
    if last_val > avg_prior:
        return "rising"
    return "flat"


def compute_trend_metrics(clusters: Iterable[OpportunityCluster],
                          intent_candidates: Iterable[IntentCandidate]) -> list[TrendMetric]:
    """For each OpportunityCluster compute its day-window TrendMetric."""
    cand_by_id: dict[str, IntentCandidate] = {c.post_id: c for c in intent_candidates}
    out: list[TrendMetric] = []
    for cluster in clusters:
        day_counts = _day_counts_for_cluster(cluster, cand_by_id)
        if not day_counts:
            first_day = day_bucket(cluster.first_seen)
            last_day = day_bucket(cluster.last_seen)
        else:
            first_day = list(day_counts.keys())[0]
            last_day = list(day_counts.keys())[-1]
        growth = _classify_growth(day_counts)
        out.append(TrendMetric(
            cluster_id=cluster.cluster_id,
            label=cluster.label,
            member_count=cluster.member_count,
            first_seen_day=first_day,
            last_seen_day=last_day,
            day_counts=day_counts,
            distinct_platforms=cluster.distinct_platforms,
            growth_flag=growth,
        ))
    return out


def trend_stats(metrics: list[TrendMetric]) -> dict:
    """Summary stats for the replay manifest."""
    if not metrics:
        return {"n": 0}
    flags = {f: sum(1 for m in metrics if m.growth_flag == f)
             for f in ("rising", "flat", "spiking", "single_day")}
    # Sanity: no negative or impossibly large counts
    max_day_count = max((max(m.day_counts.values()) if m.day_counts else 0)
                        for m in metrics)
    return {
        "n": len(metrics),
        "growth_flag_distribution": flags,
        "max_day_count_observed": max_day_count,
    }
