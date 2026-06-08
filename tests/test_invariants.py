"""Pipeline invariant tests — protect critical safety properties.

These tests catch regressions in the *contract*, not just the counts.
For example, the route invariant (product_signal must not leak into
user_pain intents) is the kind of bug that doesn't change row counts
but would corrupt downstream analysis.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.contracts import (
    RawPost, QualityCandidate, IntentCandidate,
    INTENT_LABELS, ROUTES,
)
from src.gates.quality_gate import apply_quality_gate
from src.gates.intent_gate import apply_intent_gate
from src.clustering.token_overlap_cluster import cluster_candidates


def make_raw(post_id: str, *, body: str, route: str, kind: str = "forum",
             platform: str = "test_a", external_id: str | None = None,
             title: str | None = None, repo: str | None = None,
             created_at: str = "2026-05-01T00:00:00Z") -> RawPost:
    return RawPost(
        post_id=post_id,
        platform_kind=kind,
        platform_name=platform,
        external_id=external_id or post_id,
        title=title,
        body=body,
        author_hash=None,
        created_at=created_at,
        route=route,
        repo=repo,
    )


class RouteInvariantTest(unittest.TestCase):
    """product_signal must NEVER be labelled with a user-pain intent."""

    def test_product_signal_with_pain_phrasing_does_not_emit_pain(self):
        # Even when the body sounds pain-y, the route routes to comparison/none.
        raw = make_raw("ps1",
                       body="NotelyPro vs DocWise — also it's too slow and frustrating",
                       route="product_signal", kind="product_signal",
                       platform="signal_a", external_id="ps1")
        q = apply_quality_gate([raw])
        self.assertEqual(len(q), 1)
        intents = apply_intent_gate(q)
        self.assertEqual(len(intents), 1)
        self.assertIn(intents[0].intent, {"comparison", "none"},
                      f"product_signal must not emit user-pain intent, got {intents[0].intent}")

    def test_user_pain_with_pain_phrasing_emits_pain(self):
        raw = make_raw("up1",
                       body="My app is too slow and frustrating, crashes constantly!",
                       route="user_pain")
        q = apply_quality_gate([raw])
        intents = apply_intent_gate(q)
        self.assertEqual(intents[0].intent, "pain")


class DedupeInvariantTest(unittest.TestCase):
    """Quality gate must dedupe by content_hash (repo-aware for code_issue)."""

    def test_same_body_same_platform_deduped(self):
        raws = [
            make_raw("a", body="this is a duplicate body of meaningful length",
                     route="user_pain"),
            make_raw("b", body="this is a duplicate body of meaningful length",
                     route="user_pain"),
        ]
        q = apply_quality_gate(raws)
        self.assertEqual(len(q), 1, "duplicates should be collapsed")

    def test_same_issue_number_different_repo_NOT_deduped(self):
        """Repo-aware content_hash: issue #7 in repo X is NOT the same as #7 in repo Y."""
        raws = [
            make_raw("c1", body="pagination off by one in the search endpoint",
                     route="user_pain", kind="code_issue",
                     repo="acme/search-api", external_id="7"),
            make_raw("c2", body="pagination off by one in the search endpoint",
                     route="user_pain", kind="code_issue",
                     repo="acme/legacy-api", external_id="7"),
        ]
        q = apply_quality_gate(raws)
        self.assertEqual(len(q), 2,
                         "different repos must produce different content_hash "
                         "(repo-aware identity rule)")


class QualityGateRulesTest(unittest.TestCase):
    def test_drops_empty_body(self):
        raw = make_raw("e", body="", route="user_pain")
        self.assertEqual(len(apply_quality_gate([raw])), 0)

    def test_drops_short_body(self):
        raw = make_raw("s", body="+1", route="user_pain")
        self.assertEqual(len(apply_quality_gate([raw])), 0)

    def test_drops_obvious_ad(self):
        raw = make_raw("ad", body="Buy now! Use discount code MAY26 for 50% off!",
                       route="user_pain")
        self.assertEqual(len(apply_quality_gate([raw])), 0)

    def test_drops_obvious_bot(self):
        raw = make_raw("bt", body="I am a bot, beep boop, this thread has been archived",
                       route="user_pain")
        self.assertEqual(len(apply_quality_gate([raw])), 0)

    def test_keeps_long_genuine_pain(self):
        raw = make_raw("ok",
                       body="My app keeps crashing on long documents past 500 paragraphs, "
                            "frustrating because the feature set is otherwise great",
                       route="user_pain")
        self.assertEqual(len(apply_quality_gate([raw])), 1)


class ClusteringInvariantTest(unittest.TestCase):
    def test_no_dangling_members(self):
        raws = [
            make_raw("x1", body="app crashes constantly on long documents, very frustrating",
                     route="user_pain"),
            make_raw("x2", body="app crashes constantly on big docs, frustrating bug",
                     route="user_pain"),
            make_raw("x3", body="completely unrelated discussion of pricing tiers",
                     route="user_pain"),
        ]
        q = apply_quality_gate(raws)
        intents = apply_intent_gate(q)
        clusters = cluster_candidates(intents)
        all_ids = {c.post_id for c in intents}
        for cl in clusters:
            for m in cl.members:
                self.assertIn(m.post_id, all_ids,
                              "every cluster member must reference an IntentCandidate")
            self.assertGreaterEqual(len(cl.source_post_ids), 1,
                                    "every cluster must have at least one source")

    def test_actionable_count_conserved(self):
        # All actionable intents must end up in exactly one cluster
        raws = [
            make_raw(f"p{i}",
                     body=f"my app crashes constantly on long documents test variant {i}",
                     route="user_pain")
            for i in range(5)
        ]
        q = apply_quality_gate(raws)
        intents = apply_intent_gate(q)
        actionable = sum(1 for c in intents if c.intent != "none")
        clusters = cluster_candidates(intents)
        total_members = sum(c.member_count for c in clusters)
        self.assertEqual(total_members, actionable)


class IntentLabelTest(unittest.TestCase):
    def test_all_emitted_intent_labels_in_known_set(self):
        raws = [
            make_raw("a", body="i wish there was a bulk export feature for notes",
                     route="user_pain"),
            make_raw("b", body="i'd pay $10/month for a true offline-first option",
                     route="user_pain"),
            make_raw("c", body="my workaround is to manually export each note",
                     route="user_pain"),
            make_raw("d", body="switching from notion because of offline sync issues",
                     route="user_pain"),
            make_raw("e", body="postgres vs mysql for a small saas, comparison",
                     route="user_pain"),
        ]
        q = apply_quality_gate(raws)
        intents = apply_intent_gate(q)
        for c in intents:
            self.assertIn(c.intent, INTENT_LABELS)
        labels = {c.intent for c in intents}
        # at least 3 different intents should fire on this synthetic mix
        self.assertGreaterEqual(len(labels - {"none"}), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
