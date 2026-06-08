# examples/

This directory holds pipeline run artifacts.

After running `python -m src.replay.run_toy_pipeline`, you will find:

```
examples/output/
├── raw_posts.snapshot.json         # what was ingested
├── quality_candidates.json         # what survived the quality gate
├── intent_candidates.json          # labelled with intent
├── opportunity_clusters.json       # grouped into opportunities
├── trend_metrics.json              # per-cluster day window counts
└── replay_manifest.json            # the audit record (run_id, counts, invariants, warnings)
```

These files are regenerated on every run; they're meant as inspection aids
and to feed the regression test in `tests/test_pipeline_e2e.py`.

## How to read the outputs

The most useful file is `replay_manifest.json`. Key fields:

```json
{
  "run_id": "toy-20260604T...-abcdef",
  "counts": {
    "raw_posts": 67,
    "quality_candidates": 55,
    "intent_candidates": 55,
    "actionable_intent_candidates": 50,
    "opportunity_clusters": 30,
    "trend_metrics": 30
  },
  "invariants": {
    "I1_no_product_signal_in_user_pain_intents": true,
    "I2_quality_le_raw": true,
    "I3_every_cluster_has_sources": true,
    "I4_no_dangling_cluster_members": true,
    "I5_cluster_members_equal_actionable": true
  },
  "warnings": []
}
```

If any invariant is `false`, the pipeline exit code is non-zero and the
warning list explains what happened. See `docs/04-evaluation-and-replay.md`
for the full discipline.
