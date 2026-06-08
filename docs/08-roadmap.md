# 08 · Roadmap

> What's planned for this kit, and — equally important — what is
> **deliberately not planned**. This kit has a small, defensible scope.

---

## Now (v0.1, current)

The published v0.1 ships:

- Five-stage toy pipeline (ingest → quality → intent → cluster → trend)
- Eight typed contracts (`contracts.py`)
- Repo-aware content hashing
- Route invariant (`product_signal` cannot leak into user-pain intents)
- Five run-time invariants verified into a replay manifest
- 67-post fictional toy fixture (en + zh + mixed)
- 21 unit tests (`unittest`, no third-party runner)
- Standard-library-only secret scanner
- GitHub Actions CI (Linux + Windows × Python 3.10 / 3.11 / 3.12)
- README + 8 docs + CONTRIBUTING + SECURITY + LICENSE (Apache-2.0)

If you can run `python -m src.replay.run_toy_pipeline` and get
`invariants_all_pass: True`, the kit is doing what v0.1 promises.

---

## Next (v0.2 — better clustering)

The current token-overlap clusterer is dependency-free but coarse. v0.2
goal:

- Add an `examples/clustering/` directory with **alternative cluster
  implementations** behind the same `OpportunityCluster` contract:
  - TF-IDF + cosine
  - Optional: SBERT (depends on `sentence-transformers`, lives outside
    `src/`)
- Add an A/B harness that runs both clusterers on the same fixture and
  reports cluster-count, mean-cluster-size, and merge stability metrics.
- No change to `src/` core. The point is to demonstrate the swap-in
  pattern.

---

## Next (v0.3 — embedding adapter interface)

Many production systems want to plug in their own embedding model. v0.3
goal:

- Define a tiny `EmbeddingProvider` protocol in `contracts.py`:
  - `embed(texts: list[str]) -> list[list[float]]`
- Add a `NullEmbeddingProvider` default that returns hashed token-set
  vectors (still dependency-free).
- Document how to plug an OpenAI / Cohere / local-SBERT provider
  behind that interface in a private fork — without changing `src/`.

The interface is the deliverable; no provider implementation ships
inside this repo.

---

## Next (v0.4 — evaluation harness)

Currently the kit verifies invariants but does not measure quality. v0.4
goal:

- Add an `evals/` directory with a small set of "graded fixtures"
  (synthetic posts labelled with ground-truth intent + ground-truth
  cluster membership).
- Add a harness that reports: per-intent precision/recall, cluster
  purity, route-invariant violations per 1000 posts.
- The harness lives in `evals/`, not `src/`.

---

## Possibly later

- **`contrib/` directory** with community-maintained adapters (real
  collectors, LLM-backed gates, etc.) — strictly outside `src/` and
  outside CI's "must stay dependency-free" guarantee.
- **An English-only and a Chinese-only fixture variant** for users who
  want monolingual demos.
- **A small "interpret a manifest" CLI** that diffs two manifests and
  highlights what changed (counts, invariants, warnings).

---

## Not planned (deliberately)

These are out of scope, and PRs that try to add them will be redirected:

- **Real platform scrapers.** No Reddit, HN, GitHub Issues, Google
  Play, ProductHunt, Discourse, Stack Overflow, or any other live-data
  collectors will be merged into `src/`. The kit's "bring your own
  ingest" model is intentional. Network-touching code does not belong
  in a reference architecture.
- **Real curated source lists.** The kit will never ship a list of
  "interesting subreddits", "relevant GitHub repos", "popular app
  stores" or any other community/source enumeration. Source lists are
  product knowledge, not method knowledge.
- **A hosted SaaS layer.** No multi-tenant code, no auth, no billing,
  no admin panel. If you want SaaS, fork.
- **A dashboard UI.** No React, no Vue, no Tailwind, no `next.config.js`.
- **Heavy ML in `src/`.** No `torch`, `transformers`, `sentence-transformers`,
  `numpy`, `pandas`, `scipy`, `sklearn` etc. in `src/`. Those can live
  in `examples/` or `contrib/`.
- **Auto-publish to PyPI.** The kit is a reference, not a library. We
  do not maintain a package release cadence.

---

## How the roadmap is decided

This roadmap is owned by the maintainer. Issue threads can influence
priorities, but the "Not planned" list is a hard boundary. If you need
something on that list, fork — Apache-2.0 lets you, and there is no
expectation that you upstream.

The roadmap dates are not promised. Items move when they move.
