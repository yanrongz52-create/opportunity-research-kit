"""Token-overlap clustering.

This is a deliberately simple online clustering algorithm — no SBERT, no
embeddings, no LLM. The point is to be readable and dependency-free, so the
*shape* of cluster output is unambiguous. The closed product uses SBERT
centroids with three calibrated thresholds (primary / related / weak
tiers); this kit ships one threshold and one role boundary.

Algorithm:
    1. Skip candidates whose intent is 'none' (no actionable signal).
    2. For each remaining candidate, compute the best Jaccard similarity
       against existing cluster centroids.
    3. If best similarity >= PRIMARY_THRESHOLD, add as 'primary' and update
       centroid with running union.
    4. Else if best similarity >= RELATED_THRESHOLD, add as 'related'
       (does not change the centroid).
    5. Else open a new cluster with this candidate as the seed.

Cluster labels are derived from the most common centroid tokens — a
generic, transparent rule.  Production replaces this with LLM-generated
labels that are gated by accepted evidence (out of scope here).
"""
from __future__ import annotations

from collections import Counter
from typing import Iterable

from ..contracts import (
    IntentCandidate, OpportunityCluster, ClusterMember,
)
from ..utils.text import jaccard_similarity


PRIMARY_THRESHOLD = 0.18      # token-overlap is coarser than SBERT, so threshold is lower
RELATED_THRESHOLD = 0.10
MAX_LABEL_TOKENS = 4


def _label_from_tokens(tokens: list[str]) -> str:
    """Pick top tokens by frequency as a cluster label."""
    if not tokens:
        return "unlabelled_cluster"
    counts = Counter(tokens)
    common = [tok for tok, _ in counts.most_common(MAX_LABEL_TOKENS)]
    return " / ".join(common) if common else "unlabelled_cluster"


def _new_cluster(seed: IntentCandidate, idx: int) -> dict:
    """Mutable cluster state used during the online pass."""
    return {
        "cluster_id": f"opp_{idx:03d}",
        "centroid_tokens": list(set(seed.tokens)),
        "members": [(seed, "primary", 1.0)],
        "first_seen": seed.created_at,
        "last_seen": seed.created_at,
        "platforms": {seed.platform_kind},
        "routes": {seed.route},
    }


def _absorb(cluster: dict, cand: IntentCandidate, sim: float, role: str) -> None:
    cluster["members"].append((cand, role, sim))
    if role == "primary":
        # union centroid with cand tokens (set-style)
        merged = set(cluster["centroid_tokens"]) | set(cand.tokens)
        cluster["centroid_tokens"] = list(merged)
    if cand.created_at < cluster["first_seen"]:
        cluster["first_seen"] = cand.created_at
    if cand.created_at > cluster["last_seen"]:
        cluster["last_seen"] = cand.created_at
    cluster["platforms"].add(cand.platform_kind)
    cluster["routes"].add(cand.route)


def cluster_candidates(candidates: Iterable[IntentCandidate]) -> list[OpportunityCluster]:
    """Run online token-overlap clustering on actionable IntentCandidates.

    Returns a list of OpportunityCluster sorted by member_count desc.
    Candidates whose intent is 'none' are excluded.
    """
    actionable = [c for c in candidates if c.intent != "none"]
    # Determinism: stable order = (created_at asc, post_id asc)
    actionable.sort(key=lambda c: (c.created_at, c.post_id))

    clusters: list[dict] = []
    for cand in actionable:
        if not cand.tokens:
            continue
        best_idx = -1
        best_sim = -1.0
        for i, c in enumerate(clusters):
            sim = jaccard_similarity(cand.tokens, c["centroid_tokens"])
            if sim > best_sim:
                best_sim = sim
                best_idx = i
        if best_idx >= 0 and best_sim >= PRIMARY_THRESHOLD:
            _absorb(clusters[best_idx], cand, best_sim, "primary")
        elif best_idx >= 0 and best_sim >= RELATED_THRESHOLD:
            _absorb(clusters[best_idx], cand, best_sim, "related")
        else:
            clusters.append(_new_cluster(cand, idx=len(clusters)))

    # Materialize to OpportunityCluster contract
    out: list[OpportunityCluster] = []
    for c in clusters:
        members = [
            ClusterMember(post_id=m[0].post_id, similarity=round(m[2], 3), role=m[1])
            for m in c["members"]
        ]
        source_ids = [m[0].post_id for m in c["members"]]
        label = _label_from_tokens(c["centroid_tokens"])
        out.append(OpportunityCluster(
            cluster_id=c["cluster_id"],
            label=label,
            member_count=len(members),
            members=members,
            centroid_tokens=sorted(c["centroid_tokens"])[:30],  # cap for readability
            first_seen=c["first_seen"],
            last_seen=c["last_seen"],
            distinct_platforms=len(c["platforms"]),
            distinct_routes=len(c["routes"]),
            source_post_ids=source_ids,
        ))
    # Sort: larger clusters first; tie-break by cluster_id for determinism
    out.sort(key=lambda c: (-c.member_count, c.cluster_id))
    # Re-id so the largest is opp_001 etc.
    for i, cluster in enumerate(out, start=1):
        new_id = f"opp_{i:03d}"
        # Need to rewrite cluster_id in the dataclass; create a copy.
        # OpportunityCluster is a regular dataclass, so we can mutate directly.
        cluster.cluster_id = new_id
    return out


def clustering_stats(clusters: list[OpportunityCluster]) -> dict:
    """Summary stats for the replay manifest."""
    if not clusters:
        return {"n_clusters": 0, "total_members": 0, "avg_members": 0.0}
    member_counts = [c.member_count for c in clusters]
    return {
        "n_clusters": len(clusters),
        "total_members": sum(member_counts),
        "avg_members": round(sum(member_counts) / len(clusters), 2),
        "max_members": max(member_counts),
        "min_members": min(member_counts),
        "n_multi_platform_clusters": sum(1 for c in clusters if c.distinct_platforms > 1),
    }
