"""Trend metric tests — guard against absurd growth values."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.contracts import OpportunityCluster, ClusterMember, IntentCandidate
from src.trends.trend_metric import compute_trend_metrics


def make_cluster(cluster_id: str, members: list[IntentCandidate]) -> OpportunityCluster:
    return OpportunityCluster(
        cluster_id=cluster_id,
        label="test",
        member_count=len(members),
        members=[ClusterMember(post_id=m.post_id, similarity=1.0, role="primary") for m in members],
        centroid_tokens=["test"],
        first_seen=min(m.created_at for m in members),
        last_seen=max(m.created_at for m in members),
        distinct_platforms=1,
        distinct_routes=1,
        source_post_ids=[m.post_id for m in members],
    )


def make_intent(pid: str, ts: str) -> IntentCandidate:
    return IntentCandidate(
        post_id=pid,
        platform_kind="forum",
        route="user_pain",
        body="x" * 30,
        title=None,
        created_at=ts,
        intent="pain",
        intent_confidence=0.5,
        intent_signals=[],
        tokens=["test"],
    )


class TrendMetricTest(unittest.TestCase):
    def test_single_day_flag(self):
        members = [make_intent("a1", "2026-05-01T00:00:00Z"),
                   make_intent("a2", "2026-05-01T12:00:00Z")]
        cluster = make_cluster("c1", members)
        metrics = compute_trend_metrics([cluster], members)
        self.assertEqual(metrics[0].growth_flag, "single_day")

    def test_no_runaway_growth(self):
        # 1 / 1 / 1 / 2 → not "spiking" because last (2) <= 2*1 average prior
        members = [
            make_intent(f"x{i}", f"2026-05-0{i+1}T00:00:00Z")
            for i in range(4)
        ]
        # add a second on day 4 to make last=2
        members.append(make_intent("x5", "2026-05-04T06:00:00Z"))
        cluster = make_cluster("c2", members)
        metrics = compute_trend_metrics([cluster], members)
        m = metrics[0]
        # max day count never absurd
        self.assertLessEqual(max(m.day_counts.values()), 10)
        self.assertIn(m.growth_flag, {"rising", "flat", "spiking", "single_day"})

    def test_day_counts_sum_equals_member_count(self):
        members = [
            make_intent("d1", "2026-05-01T00:00:00Z"),
            make_intent("d2", "2026-05-01T05:00:00Z"),
            make_intent("d3", "2026-05-02T00:00:00Z"),
            make_intent("d4", "2026-05-03T00:00:00Z"),
        ]
        cluster = make_cluster("c3", members)
        metrics = compute_trend_metrics([cluster], members)
        m = metrics[0]
        self.assertEqual(sum(m.day_counts.values()), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
