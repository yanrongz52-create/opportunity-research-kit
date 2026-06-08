# 05 · Local Demo

> Standard-library only. No `pip install`. No `npm install`. Works in
> ~3 seconds on a laptop.

---

## 5.1 Prerequisites

- Python 3.10 or newer (uses `dataclasses`, `typing` 3.10+ syntax)
- That's it. No third-party packages.

To verify:

```bash
python --version    # → Python 3.10.x or newer
```

---

## 5.2 Run the full pipeline

From the `opportunity-research-kit/` directory:

```bash
python -m src.replay.run_toy_pipeline
```

You should see progress lines and a final summary that ends with:

```
invariants_all_pass: True
```

The pipeline writes outputs to `examples/output/`:

```
examples/output/
├── raw_posts.snapshot.json           # everything that was ingested
├── quality_candidates.json           # what survived the quality gate
├── intent_candidates.json            # labelled with intent
├── opportunity_clusters.json         # grouped into opportunities
├── trend_metrics.json                # day-window counts per cluster
└── replay_manifest.json              # the audit record (READ THIS)
```

---

## 5.3 Inspect the manifest

```bash
cat examples/output/replay_manifest.json
```

What to look at:

- `counts.raw_posts` — should be 67 with the bundled fixture
- `counts.quality_candidates` — should be 55
- `counts.actionable_intent_candidates` — should be 50
- `counts.opportunity_clusters` — should be 30
- `invariants.*` — every value should be `true`
- `warnings` — should be an empty list on a clean run

---

## 5.4 Run the test suite

```bash
python -m unittest discover tests -v
```

Expected output ends with:

```
Ran 21 tests in ~0.05s

OK
```

The 21 tests cover:
- end-to-end golden counts + manifest shape (3 tests)
- I2 invariant real-check, not a tautology (3 tests)
- route invariant + repo-aware dedup (4 tests)
- quality-gate boundary rules (5 tests)
- clustering invariants (2 tests)
- intent label whitelist (1 test)
- trend metric edge cases (3 tests)

---

## 5.5 Modify the fixture and re-run

To add a few synthetic posts of your own:

1. Open `fixtures/toy_raw_posts.jsonl`.
2. Append valid lines — see `docs/02-data-contracts.md` for the
   `RawPost` schema.
3. Re-run the pipeline. The counts will differ.
4. **`tests/test_pipeline_e2e.py` will now fail** because the golden
   file no longer matches.
5. If that's intentional, regenerate the golden:

   ```bash
   python -c "
   import json
   from pathlib import Path
   from src.replay.run_toy_pipeline import run_pipeline
   m = run_pipeline(quiet=True)
   golden = {
     '_note': 'updated after fixture change',
     'fixture': 'fixtures/toy_raw_posts.jsonl',
     'expected_counts': {
       k: m.counts[k] for k in ('raw_posts', 'quality_candidates',
         'intent_candidates', 'actionable_intent_candidates',
         'opportunity_clusters', 'trend_metrics')
     },
     'expected_invariants_all_pass': True,
   }
   Path('fixtures/toy_expected_outputs.json').write_text(
     json.dumps(golden, ensure_ascii=False, indent=2), encoding='utf-8')
   print('golden file updated')
   "
   ```

6. Re-run tests to verify they pass with the new golden.

This intentional friction is *the point* of the golden discipline (see
`docs/04-evaluation-and-replay.md`).

---

## 5.6 Run on your own data (advanced)

If you want to bring your own data:

1. Build a JSONL file matching the `RawPost` contract
   (`docs/02-data-contracts.md` §2.1).
2. Ensure: every post has a `route` (`user_pain` or `product_signal`),
   every `code_issue` carries a `repo`, every `created_at` is ISO-8601 UTC.
3. Provide a separate platform manifest if you want platform-window
   validation (see §2.2).
4. Point the runner at it:

   ```bash
   python -m src.replay.run_toy_pipeline \
       --fixture /path/to/your.jsonl \
       --output-dir /path/to/output
   ```

5. **Read `docs/06-safety-and-redaction.md` first** if you're using real
   community data. The kit deliberately has zero abuse-prevention
   tooling for source lists, scraping ToS, or user-identifier hashing —
   those are your responsibility downstream.

---

## 5.7 Common issues

| Symptom | Likely cause |
|---|---|
| `ImportError: cannot import name 'X'` | Running from a directory other than `opportunity-research-kit/`. Always run from the repo root. |
| `KeyError: missing field 'X'` | Fixture line is malformed. The loader reports the line number. |
| `ValueError: code_issue must carry a non-empty 'repo' field` | A code_issue post in your fixture lacks `repo` (repo-aware identity is mandatory). |
| Tests fail with `Count mismatch on '...'` | You changed the pipeline behaviour. Either revert, or regenerate the golden file (see §5.5). |
| `AssertionError: route invariant violated` | A `product_signal` post somehow got a user-pain intent label. This is the route-invariant guard firing — fix the underlying cause, don't suppress. |
