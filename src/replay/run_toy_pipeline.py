"""End-to-end toy pipeline runner.

Run with:

    python -m src.replay.run_toy_pipeline

Reads ``fixtures/toy_raw_posts.jsonl`` (+ optional manifest), runs the full
pipeline, writes outputs under ``examples/output/``, and emits a
``replay_manifest.json`` with counts and invariants.

No network. No database. No LLM. Pure standard library.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

# When invoked as ``python -m src.replay.run_toy_pipeline`` from the repo
# root, the package import below resolves correctly.
from ..collectors.fixture_loader import load_fixture, load_manifest
from ..gates.quality_gate import apply_quality_gate, quality_gate_stats
from ..gates.intent_gate import apply_intent_gate, intent_gate_stats
from ..clustering.token_overlap_cluster import cluster_candidates, clustering_stats
from ..trends.trend_metric import compute_trend_metrics, trend_stats
from ..contracts import ReplayManifest
from ..utils.time import now_utc_iso


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURE = REPO_ROOT / "fixtures" / "toy_raw_posts.jsonl"
DEFAULT_MANIFEST_FIXTURE = REPO_ROOT / "fixtures" / "toy_platform_manifest.json"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "examples" / "output"


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)


def _verify_invariants(raw_count: int, quality, intents, clusters) -> tuple[dict, list[str]]:
    """Boolean / counter invariants verified at the end of every run."""
    invariants: dict = {}
    warnings: list[str] = []

    # I1 — route invariant: product_signal candidates must never carry a
    # user-pain intent label.
    bad = [c for c in intents
           if c.route == "product_signal"
           and c.intent in ("pain", "need", "workaround", "willingness_to_pay", "migration")]
    invariants["I1_no_product_signal_in_user_pain_intents"] = (len(bad) == 0)
    if bad:
        warnings.append(f"route invariant violated for {len(bad)} candidates")

    # I2 — quality dedupe: number of QualityCandidates must not exceed raw count.
    # A quality_count > raw_count would mean the gate is fabricating rows,
    # which should be impossible. This is a real check (was a tautology before).
    invariants["I2_quality_le_raw"] = (len(quality) <= raw_count)
    if len(quality) > raw_count:
        warnings.append(
            f"I2 violated: quality_count={len(quality)} > raw_count={raw_count}"
        )

    # I3 — every cluster has at least one source_post_id
    no_src = [c for c in clusters if not c.source_post_ids]
    invariants["I3_every_cluster_has_sources"] = (len(no_src) == 0)
    if no_src:
        warnings.append(f"{len(no_src)} clusters missing source_post_ids")

    # I4 — every member.post_id refers to an actual IntentCandidate
    intent_ids = {c.post_id for c in intents}
    dangling = []
    for cluster in clusters:
        for m in cluster.members:
            if m.post_id not in intent_ids:
                dangling.append((cluster.cluster_id, m.post_id))
    invariants["I4_no_dangling_cluster_members"] = (len(dangling) == 0)
    if dangling:
        warnings.append(f"{len(dangling)} dangling cluster members")

    # I5 — actionable count matches: sum of cluster members == #intents with intent != none
    actionable = sum(1 for c in intents if c.intent != "none")
    cluster_total = sum(c.member_count for c in clusters)
    invariants["I5_cluster_members_equal_actionable"] = (cluster_total == actionable)
    if cluster_total != actionable:
        warnings.append(f"cluster total {cluster_total} != actionable {actionable}")

    return invariants, warnings


def run_pipeline(*,
                 fixture_path: str | Path = DEFAULT_FIXTURE,
                 output_dir: str | Path = DEFAULT_OUTPUT_DIR,
                 manifest_path: str | Path | None = DEFAULT_MANIFEST_FIXTURE,
                 quiet: bool = False) -> ReplayManifest:
    """Run the full pipeline against the given fixture.

    Returns the ReplayManifest. Writes all stage outputs to ``output_dir``.
    """
    run_id = f"toy-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    started = now_utc_iso()

    fixture_path = Path(fixture_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    log = (lambda *a, **k: None) if quiet else print

    log(f"[{run_id}] fixture={fixture_path}")
    raw_posts = load_fixture(fixture_path)
    log(f"[{run_id}] loaded {len(raw_posts)} raw posts")

    quality = apply_quality_gate(raw_posts)
    log(f"[{run_id}] quality gate: {len(quality)} survived")

    intents = apply_intent_gate(quality)
    log(f"[{run_id}] intent gate: {sum(1 for c in intents if c.intent != 'none')} actionable / {len(intents)} total")

    clusters = cluster_candidates(intents)
    log(f"[{run_id}] clustering: {len(clusters)} opportunity clusters")

    trends = compute_trend_metrics(clusters, intents)
    log(f"[{run_id}] trend metrics: {len(trends)} entries")

    # Persist outputs
    _write_json(output_dir / "raw_posts.snapshot.json",
                [p.to_dict() for p in raw_posts])
    _write_json(output_dir / "quality_candidates.json",
                [q.to_dict() for q in quality])
    _write_json(output_dir / "intent_candidates.json",
                [c.to_dict() for c in intents])
    _write_json(output_dir / "opportunity_clusters.json",
                [c.to_dict() for c in clusters])
    _write_json(output_dir / "trend_metrics.json",
                [t.to_dict() for t in trends])

    invariants, warnings = _verify_invariants(len(raw_posts), quality, intents, clusters)

    counts = {
        "raw_posts": len(raw_posts),
        "quality_candidates": len(quality),
        "intent_candidates": len(intents),
        "actionable_intent_candidates": sum(1 for c in intents if c.intent != "none"),
        "opportunity_clusters": len(clusters),
        "trend_metrics": len(trends),
        "quality_gate_stats": quality_gate_stats(len(raw_posts), quality),
        "intent_gate_stats": intent_gate_stats(intents),
        "clustering_stats": clustering_stats(clusters),
        "trend_stats": trend_stats(trends),
    }

    manifest = ReplayManifest(
        run_id=run_id,
        started_at=started,
        finished_at=now_utc_iso(),
        fixture_path=str(fixture_path),
        counts=counts,
        invariants=invariants,
        warnings=warnings,
        notes="toy pipeline run — no network, no DB, no LLM",
    )
    _write_json(output_dir / "replay_manifest.json", asdict(manifest))
    log(f"[{run_id}] manifest written to {output_dir / 'replay_manifest.json'}")
    return manifest


def main():
    ap = argparse.ArgumentParser(description="Run the toy opportunity research pipeline.")
    ap.add_argument("--fixture", default=str(DEFAULT_FIXTURE),
                    help=f"Path to RawPost JSONL fixture (default: {DEFAULT_FIXTURE})")
    ap.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR),
                    help=f"Where to write stage outputs (default: {DEFAULT_OUTPUT_DIR})")
    ap.add_argument("--quiet", action="store_true", help="Suppress progress prints")
    args = ap.parse_args()

    manifest = run_pipeline(
        fixture_path=args.fixture,
        output_dir=args.output_dir,
        quiet=args.quiet,
    )
    if not args.quiet:
        print("\n=== Replay Manifest ===")
        print(json.dumps(asdict(manifest)["counts"], ensure_ascii=False, indent=2))
        print(f"invariants_all_pass: {all(manifest.invariants.values())}")
    return 0 if all(manifest.invariants.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
