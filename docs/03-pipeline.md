# 03 · Pipeline Stages

> Each stage explained: what it does, why it exists, and what would happen
> without it.

---

## Stage 1 — Ingest (`src/collectors/fixture_loader.py`)

**What it does**: reads a JSONL file of `RawPost` records from disk and
validates each record against the contract.

**Why it exists**: the rest of the pipeline assumes well-shaped input.
Catching schema errors at ingest (rather than three stages later) keeps
the failure surface small.

**Without it**, a missing field or wrong `platform_kind` would silently
crash the clustering stage with a confusing `KeyError`. The fixture
loader fails loud with the line number of the bad record.

**Closed-product version**: real collectors hit live endpoints with
per-platform retry / rate-limit / time-window logic. None of that is in
this kit because each platform's collector embeds curated source lists
and ToS handling that are product IP.

---

## Stage 2 — Quality Gate (`src/gates/quality_gate.py`)

**What it does**: drops noise that's obviously not analysis-grade.

| Rule | Drops |
|---|---|
| Length | Bodies whose normalized form has fewer than 10 characters |
| Ad patterns | "Buy now", "Discount code", "Click here", "限时优惠", "加微信", "私聊" |
| Bot patterns | "[bot]", "I am a bot", "beep boop", "automated message" |
| Dedupe | Same `content_hash` (repo-aware for code_issue) seen twice |

**Why it exists**: pain-point mining is brutally sensitive to noise. A
+1 reply, a spam comment, or a duplicate post will inflate cluster sizes
and trick the trend metric into thinking a topic is hot.

**Without it**, you would see giant clusters dominated by "+1" /
"还行" / spam posts. We've watched this happen on day-1 of real systems.

**Closed-product version**: 130-signal-word lexicon with per-platform
weights. Production users plug their own lexicon into `config/` (not
shipped here).

**Repo-aware content_hash matters**. Issue `#7` exists in both
`acme/search-api` and `acme/legacy-api` (see the fixture). They have the
same external_id but are different artifacts. The hash mixes the repo
in. `tests/test_invariants.py::DedupeInvariantTest` enforces this.

---

## Stage 3 — Intent Gate (`src/gates/intent_gate.py`)

**What it does**: labels each `QualityCandidate` with one of:

| Label | Triggered by |
|---|---|
| `pain` | "too slow", "frustrating", "crashes", "卡", "崩溃" |
| `need` | "i wish", "i need", "missing feature", "希望", "缺功能" |
| `workaround` | "workaround", "temporary fix", "临时方案", "绕过" |
| `willingness_to_pay` | "i'd pay", "happy to pay", "愿意付费", "值这个价" |
| `migration` | "switching from", "moving away from", "从X迁移", "换掉" |
| `comparison` | "X vs Y", "compared to X", "对比", "和X哪个" |
| `none` | nothing matched |

**Why it exists**: clustering all candidates together — regardless of
why they were posted — produces clusters that are topical but not
*actionable*. A "pain" cluster about laggy editors and a "comparison"
cluster between two editors are interesting for very different reasons.

**Critical safety property — the route invariant**: when
`route == "product_signal"`, only `comparison` and `none` are allowed.
Why? Because `product_signal` posts are about new product launches,
pricing changes, competitor releases — they're observational, not
user-pain. If they mix into the user-pain pool, every downstream
analysis is corrupted.

This is enforced *twice*:
1. `apply_intent_gate` itself raises `AssertionError` on violation.
2. `tests/test_invariants.py::RouteInvariantTest` blocks any regression.

The closed product has the same invariant under a different name in its
own private vocabulary. It was learned the hard way.

---

## Stage 4 — Clustering (`src/clustering/token_overlap_cluster.py`)

**What it does**: groups similar `IntentCandidate`s into
`OpportunityCluster`s.

Algorithm (online, single-pass):

1. Skip candidates whose intent is `none`.
2. For each remaining candidate, compute Jaccard similarity against
   every existing cluster's centroid.
3. If best similarity >= `PRIMARY_THRESHOLD` (0.18), absorb as
   `primary` and union centroid with candidate tokens.
4. Else if best similarity >= `RELATED_THRESHOLD` (0.10), absorb as
   `related` (centroid unchanged).
5. Else open a new cluster.

**Why it exists**: an opportunity is *recurring*, not individual.
Without clustering, "Notion offline sync is broken" appears as 5 separate
posts and your trend metric thinks 5 different complaints landed when
in fact it's one cluster of size 5.

**Without it**, the trend metric would over-count. We measured this
explicitly in tests.

**Closed-product version**: SBERT centroids with three calibrated
similarity thresholds (primary / related / weak tiers). Token overlap is the
dependency-free stand-in.

**Why two thresholds instead of one**: a candidate that is *kinda*
related shouldn't pull the centroid toward itself, but it's still useful
to show as a cluster member with `role="related"`. Production calls this
"primary vs related supporting evidence."

---

## Stage 5 — Trend Metric (`src/trends/trend_metric.py`)

**What it does**: per cluster, computes `day_counts`, `first_seen_day`,
`last_seen_day`, and a coarse `growth_flag` (`rising` / `flat` /
`spiking` / `single_day`).

**Why `growth_flag` and not a real growth rate**: a raw growth rate
without a denominator is misleading. If the corpus tripled in volume on
day N, every cluster will look like it's growing 3×. Production solves
this with denominator-aware normalized growth across multiple scopes;
that algorithm is too heavy for this kit, and adding it to the kit
without the denominator data would be dishonest.

See `docs/04-evaluation-and-replay.md` for the longer discussion.

---

## Putting it together

`src/replay/run_toy_pipeline.py` orchestrates all five stages, writes
each stage's output to `examples/output/`, verifies the invariants, and
emits the `ReplayManifest`.

To run:

```bash
python -m src.replay.run_toy_pipeline
```

Expected end-state with the bundled toy fixture (67 posts):

| Counter | Expected |
|---|---|
| `raw_posts` | 67 |
| `quality_candidates` | 55 |
| `intent_candidates` | 55 |
| `actionable_intent_candidates` | 50 |
| `opportunity_clusters` | 30 |
| `trend_metrics` | 30 |

All five invariants must pass. If any count drifts after a change, the
golden test in `tests/test_pipeline_e2e.py` will fail and force a
conscious update of `fixtures/toy_expected_outputs.json`.
