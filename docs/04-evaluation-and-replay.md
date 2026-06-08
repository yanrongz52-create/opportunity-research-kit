# 04 · Evaluation and Replay

> Why one run isn't enough, and what the `ReplayManifest` is for.

---

## 4.1 The problem with "I ran it, it looks fine"

Pain-point pipelines fail silently. Symptoms aren't always obvious:

- A quality-gate lexicon tweak drops 8% more posts than intended → the
  affected cluster shrinks → the trend metric flips from `rising` to
  `flat` → the analyst concludes the pain "is fading" when in fact it
  was a regression in *our* filter.
- An LLM upgrade changes the intent classifier's behaviour on one
  phrase ("happy to pay" → was `willingness_to_pay`, now `pain`) → a
  monetisation signal vanishes.
- A duplicate-detection change uses `(platform, external_id)` instead of
  repo-aware `content_hash` → two different issues with id `7` in
  different repos collide → the cluster member_count silently drops by
  one.

None of these crash the pipeline. None show up as warnings. They
*just look fine*.

---

## 4.2 The replay discipline

Every full pipeline run emits a `ReplayManifest` containing:

- `run_id` — a unique id for this run
- `started_at` / `finished_at` — UTC ISO-8601
- `fixture_path` — what we ingested
- `counts` — every stage's output count + per-stage stats
- `invariants` — pass/fail for every safety property (5 in this kit)
- `warnings` — soft issues that didn't crash but matter
- `notes` — free-form

The discipline is:

1. **Same fixture + same code → identical counts.** Period. If you ran
   the pipeline yesterday and again today and the counts moved, *something
   changed*. Either the fixture, the code, or the environment.
2. **Treat the manifest as a regression test artifact.** Check it into
   git. Diff it after every meaningful change. Surprises are bugs until
   proven otherwise.
3. **Golden counts pin the contract.** `fixtures/toy_expected_outputs.json`
   is the golden file. `tests/test_pipeline_e2e.py` reads it and fails
   if any stage's count drifts. To intentionally change behaviour:
   - update the gate / classifier / threshold
   - run the pipeline
   - inspect the new counts
   - update the golden file
   - commit the golden file + code change together with a clear message
4. **Invariants are loud.** A failed invariant is not a warning — it is
   a non-zero exit code and a failed test.

This is the same discipline the closed product uses for daily promote
runs (the source product has 7 invariants verified in a strict-equality
contract over the public tables; this kit ships 5 generic ones).

---

## 4.3 Why `growth_flag` is coarse on purpose

The `TrendMetric.growth_flag` field is one of:
- `single_day` — observed on exactly one calendar day
- `flat` — last day count <= average of prior days
- `rising` — last day > average of prior, < 2× of prior
- `spiking` — last day >= 2× average of prior

This is intentionally coarse. A real growth *rate* needs a denominator:

> "Cluster X went from 5 to 15 posts day-over-day" is interesting only
> if the total corpus *didn't* triple that day.

The closed product computes denominator-aware normalized growth across
multiple corpus scopes (overall and stability-filtered variants) with
7-day and 30-day windows, plus a confidence tier per metric row. That
math requires:

- a *much* longer history than a toy fixture provides
- a curated set of "stable" sources whose volume you trust
- a denominator data set that updates daily

None of those live in this kit. Shipping a fake growth rate would be
worse than no growth rate at all. So this kit ships only the flag and
documents the gap honestly.

---

## 4.4 Why "running once is not enough"

Three reasons:

### a) Quiet regressions

Without a stored manifest and a golden expected file, a regression that
shifts counts by 5% is invisible. Replay turns that into a failing test.

### b) Time-aware analysis needs history

A trend over 5 days needs at least 5 days of *consistent* ingest. If
you reshape your collectors on day 3, days 1-2 are no longer comparable.
A replay manifest lets you spot "this run used a different collector
config" without having to dig through git history.

### c) LLM and embedding versions drift

Real systems use LLMs. LLMs change. Embedding models change. If the
embedding service silently upgrades from `v1` to `v1.1`, your cluster
boundaries shift and you have no way to attribute the change without a
manifest that records the model version per run. This kit doesn't ship
LLMs, but the manifest schema is built so it can carry a `model_version`
note when extended.

---

## 4.5 Suggested manifest discipline for downstream users

If you extend this kit with real collectors / LLMs:

1. Add `lexicon_version`, `embedding_model`, `classifier_version`, etc.
   into `ReplayManifest.notes` (or as new fields).
2. Add per-call audit (input hash + output hash) so an LLM regression is
   bisectable.
3. Persist the manifest into a database or object store, not just the
   filesystem — runs older than a week are usually the ones you need.
4. Diff manifests, not raw outputs. Diffing 10,000 JSONL lines won't
   reveal a 0.3% behavioural change; comparing two manifest count
   blocks will.

---

## 4.6 What this kit's tests guarantee

- `test_pipeline_e2e.py` — golden count regression test
- `test_invariants.py` — route invariant, repo-aware dedup, quality
  rules, clustering invariants, intent label whitelist
- `test_trends.py` — `growth_flag` enum, day_count sums, no absurd values

Together: a meaningful change is loud, an accidental change is loud,
and a contract violation is loud.
