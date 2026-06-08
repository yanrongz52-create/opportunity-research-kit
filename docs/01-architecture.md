# 01 · Architecture

> The whole story on one page. For deeper drill-down see 02-data-contracts,
> 03-pipeline, and 04-evaluation-and-replay.

## 1. The problem this kit addresses

Communities (forums, code issues, app reviews, product-launch feeds)
generate enormous volumes of unstructured posts. Two failure modes are
common:

1. **Keyword listening tools** (Brand24-style) tell you *where* something
   was mentioned but not whether the underlying need is recurring,
   monetisable, or already solved.
2. **General research agents** (web-only) answer queries but have no
   community memory — they cannot tell you "this same pain has surfaced
   seven times in two weeks across three platforms."

What you need is a pipeline that turns *noise* into *signal*: posts →
filtered candidates → labelled intents → opportunity clusters → trend.

## 2. Design principles

- **Routes are sacred.** A post that arrives on the `product_signal`
  route must never be promoted into the `user_pain` analysis pool. The
  intent gate enforces this; tests enforce that the intent gate enforces
  this. Mixing routes is the most common silent bug in this class of
  pipeline, so the test is loud.
- **Identity is repo-aware.** A code-issue with id `7` in repo
  `acme/search-api` is *not* the same artifact as a code-issue with id
  `7` in repo `acme/legacy-api`. The content_hash mixes the repo in.
- **Every stage emits a typed contract.** Each transformation produces a
  dataclass with a stable shape (see 02). The next stage only knows the
  contract, not the previous stage's internals.
- **Manifests, not diffs.** Every full pipeline run emits a
  `ReplayManifest` with run_id, timestamps, counts, and verified
  invariants. Re-running the same fixture on the same code must produce
  identical counts; if it doesn't, the change was significant and
  deserves an audit.
- **No silent fallbacks.** Tests fail loud, the pipeline runner returns
  a non-zero exit code if any invariant fails, and warnings are written
  into the manifest.

## 3. The five stages

```
            ┌──────────────────────────────────────────────────────┐
            │  STAGE 1 — INGEST                                    │
fixtures   →│  fixture_loader.load_fixture(jsonl)                  │
            │  validates: schema, platform_kind, route, repo-rule  │
            │  output: list[RawPost]                               │
            └──────────────────────────────────────────────────────┘
                                ↓
            ┌──────────────────────────────────────────────────────┐
            │  STAGE 2 — QUALITY GATE                              │
            │  apply_quality_gate(raw)                             │
            │  drops: empty, too-short, ads, bots, duplicates      │
            │  output: list[QualityCandidate]                      │
            └──────────────────────────────────────────────────────┘
                                ↓
            ┌──────────────────────────────────────────────────────┐
            │  STAGE 3 — INTENT GATE                               │
            │  apply_intent_gate(quality)                          │
            │  labels: pain | need | workaround | wtp | migration  │
            │          | comparison | none                         │
            │  ENFORCES ROUTE INVARIANT                            │
            │  output: list[IntentCandidate]                       │
            └──────────────────────────────────────────────────────┘
                                ↓
            ┌──────────────────────────────────────────────────────┐
            │  STAGE 4 — CLUSTERING                                │
            │  cluster_candidates(intents)                         │
            │  online token-overlap → primary / related            │
            │  output: list[OpportunityCluster]                    │
            └──────────────────────────────────────────────────────┘
                                ↓
            ┌──────────────────────────────────────────────────────┐
            │  STAGE 5 — TREND METRIC                              │
            │  compute_trend_metrics(clusters, intents)            │
            │  day-window counts + first/last seen + growth flag   │
            │  output: list[TrendMetric]                           │
            └──────────────────────────────────────────────────────┘
                                ↓
            ┌──────────────────────────────────────────────────────┐
            │  REPLAY MANIFEST                                     │
            │  run_id, started_at, finished_at, counts, invariants,│
            │  warnings, notes                                     │
            └──────────────────────────────────────────────────────┘
```

## 4. Module layout

```
src/
├── contracts.py            # all typed contracts (single source of truth)
├── utils/
│   ├── text.py             # normalize, tokenize, jaccard, is_short
│   ├── time.py             # parse_ts, day_bucket, in_window
│   └── hashing.py          # content_hash (repo-aware)
├── collectors/
│   └── fixture_loader.py   # the only "collector" in this kit
├── gates/
│   ├── quality_gate.py     # boundary rules + dedupe
│   └── intent_gate.py      # lexicon classification + route invariant
├── clustering/
│   └── token_overlap_cluster.py
├── trends/
│   └── trend_metric.py     # day-window aggregation
└── replay/
    └── run_toy_pipeline.py # orchestrator + invariant verification
```

## 5. What this kit deliberately does NOT do

- Connect to any external service (no community APIs, no code-hosting APIs, no search/research APIs)
- Call any LLM or embedding API
- Read or write any database
- Implement SBERT semantic similarity
- Implement a real growth rate (only `growth_flag`)
- Ship production-tuned scoring weights or lexicons

For the closed product that does all of these, see the README §7.

## 6. How to extend safely

The intended extension pattern is: keep the contracts in `contracts.py`
identical, swap implementations behind them.

- Replace `apply_quality_gate` with one that uses your private lexicon.
- Replace `apply_intent_gate` with an LLM-backed classifier (still
  returning `IntentCandidate` instances).
- Replace `cluster_candidates` with SBERT centroid clustering (still
  returning `OpportunityCluster` instances).
- Add a new collector (network-aware) that returns `RawPost` instances.

If the contracts stay stable, the existing tests continue to guard
against contract drift — including the route invariant, repo-aware
identity, and "every cluster has a source" rule.

## 7. Origin

This kit is the public, sanitised reference for a private product. The
private product owns the real data, production prompts, scoring weights,
curated source lists, and the live dashboard. **This kit owns the
method.** See `docs/06-safety-and-redaction.md` for the redaction story.
