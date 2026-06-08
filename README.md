# opportunity-research-kit

> Reference implementation for **turning noisy community data into product
> opportunity signal** — a small, self-contained, dependency-free Python
> pipeline that demonstrates the method.

> Status: **MVP draft, not yet published**. The kit ships with a toy dataset
> and a runnable pipeline. There is no hosted product, no real data, no
> production prompts, and no scraping endpoints. The full SaaS-style product
> this kit was extracted from is a separate, closed project.

---

## 1. What this is

`opportunity-research-kit` is a **reference architecture and runnable demo**
showing how to take messy community posts (forum threads, code-issue
comments, app reviews, product-signal posts) and turn them into clusters of
*product opportunities* — recurring unmet needs, workarounds, or pains that
indicate where someone might build a product.

It is the public, sanitised counterpart of a private product. The private
product owns the real data, the production prompts, the live dashboard, and
the curated source lists. **This repository owns the method.**

## 2. What this is *not*

- **Not a hosted product.** No signup, no API key issuance, no web app.
- **Not a drop-in pain-point analyzer.** The shipped gates and scoring rules
  are intentionally generic placeholders so the pipeline is teachable, not
  competitive.
- **Not an ETL platform.** General-purpose ETL projects already cover
  that. This kit focuses on what happens *after* you have the raw posts.
- **Not a scraping kit.** Collectors here read local fixture files. No
  network calls. No platform endpoints. You bring your own ingest.
- **Not affiliated with any third-party platform.** Collectors here
  read local fixture files; no platform endpoints are hit.

## 3. Why traditional approaches aren't enough

- **Keyword listening tools** surface mentions; they don't tell you
  whether a cluster represents a real unmet need.
- **General-purpose ETL platforms** move bytes; they don't understand
  intent.
- **Deep-research agents** query the web; they have no community memory
  and no opportunity sense.
- **Pain-point analysis SaaS** (closed) prove the demand exists; the
  open-source side is essentially empty.

## 4. The method (5 stages)

```
[ collectors ]     read raw posts (fixtures only in this kit)
       ↓
[ quality gate ]   drop noise: empty / too short / ads / bots / NSFW
       ↓
[ intent gate ]    classify pain / need / workaround / willingness_to_pay /
                   migration / comparison;  block route mixing (e.g. product
                   signal must not leak into user-pain pool)
       ↓
[ clustering ]     group similar candidates into opportunity clusters
                   (token-overlap centroid; no LLM, no SBERT in this kit)
       ↓
[ trend metric ]   compute first_seen / last_seen / day-window counts /
                   simple growth flag with denominator awareness
       ↓
[ replay ]         emit a manifest (run_id, timestamps, counts, warnings)
                   so a future run can verify identical behaviour
```

Each stage is its own module, each emits a typed contract, and the entire
pipeline is verifiable end-to-end against a fixed set of expected outputs.

## 5. Architecture (one screen)

```
                 ┌─────────────────────────────────────────────┐
                 │              opportunity-research-kit        │
                 ├─────────────────────────────────────────────┤
                 │ src/collectors/  read fixtures from disk     │
                 │ src/gates/       quality + intent rules      │
                 │ src/clustering/  token-overlap centroid      │
                 │ src/trends/      time-window aggregation     │
                 │ src/replay/      manifest + audit fields     │
                 │ src/utils/       hashing / text norm / time  │
                 ├─────────────────────────────────────────────┤
                 │ fixtures/        toy raw + manifest + golden │
                 │ tests/           unittest-based verification │
                 │ examples/output/ pipeline run artifacts      │
                 │ docs/            01..08 architecture + safety │
                 └─────────────────────────────────────────────┘
```

## 6. Quickstart (toy demo, ~3 seconds)

```bash
# Python 3.10+ standard library only — no pip install needed
cd opportunity-research-kit

# Run the full pipeline on the toy dataset
python -m src.replay.run_toy_pipeline

# Read the report
cat examples/output/replay_manifest.json

# Run the test suite
python -m unittest discover tests -v
```

Expected outcome (matches `fixtures/toy_expected_outputs.json`):

| Counter | Value |
|---|---|
| `raw_posts` ingested | **67** |
| `quality_candidates` (after noise/short/ad/bot/dedup) | **55** |
| `intent_candidates` | **55** |
| `actionable_intent_candidates` (intent != none) | **50** |
| `opportunity_clusters` | **30** |
| `trend_metrics` | **30** |
| Invariants pass | **5 / 5** |

The toy dataset is intentionally broad, so the dependency-free
token-overlap clustering creates many small clusters (30 from 50
actionable candidates). This is a teaching demo, not a production
clustering model — SBERT or LLM-based clustering would produce far
fewer, larger clusters. Swap the implementation behind the
`OpportunityCluster` contract when you graduate from the toy.

## 7. Relationship to the closed product

This kit was extracted from a closed, internally-used product that is *much*
larger. The closed product adds:

- Real collectors covering 7+ live platforms with curated source lists
- LLM-based scoring (production prompts and weights, not in this kit)
- SBERT-based semantic clustering with three-source separation
- A live Next.js dashboard with opportunities / trends / research reports
- A search-research agent (planner / retrieval / judge / writer / gate)
- A scheduler-hardening pack from a real 7-day production trial
- A deployment story (snapshot export + read-only portfolio mode)

None of those live in this repository. This kit is a *method demonstration*,
not a product clone.

## 8. What's intentionally missing (and why)

| Missing | Why |
|---|---|
| Real raw posts | Third-party platform ToS, user privacy, competitor risk |
| Real opportunity database | Data asset of the closed product |
| Production prompts / scoring weights | Product moat |
| Curated source lists | Risk of abuse, third-party ToS issues |
| Full dashboard UI | Product differentiation |
| Scheduler / cron registration | This kit is a reference, not an operator |
| LLM / semantic / web-search calls | Pipeline must run offline |

See [docs/06-safety-and-redaction.md](docs/06-safety-and-redaction.md) for the
full safety + redaction story.

## 9. Terminology (中英对照)

| English | 中文 | Meaning in this kit |
|---|---|---|
| Contract | 数据契约 | A typed dataclass defining the shape of stage output (e.g. `RawPost`, `OpportunityCluster`). Stages communicate only through contracts. |
| Quality Gate | 质量门 | First filter: drops empty / too-short / ad / bot / duplicate posts. |
| Intent Gate | 意图门 | Labels each remaining post with one of 7 generic intents (pain / need / workaround / willingness_to_pay / migration / comparison / none). Enforces the route invariant. |
| Invariant | 不变量 | A boolean property the pipeline must satisfy on every run (e.g. "no product_signal post got a user-pain label"). Failures are loud (non-zero exit code + failing test). |
| Replay Manifest | 可复跑清单 | End-of-run audit JSON: run_id, timestamps, counts per stage, invariants pass/fail, warnings. Diffing manifests catches silent regressions. |
| Toy Dataset | 玩具数据集 / 示例数据 | A fully fictional 67-post fixture, used to demonstrate the pipeline offline. Never use it as a stand-in for real data. |
| Secret Scan | 密钥扫描 | A CI step that fails the build if any API key pattern (`sk-…`, `ghp_…`, etc.) or private path appears in committed files. |
| CI | 持续集成 | GitHub Actions workflow that, on every push, runs the pipeline + tests + secret scan to prove the repo is clean. |

## 10. Docs index

| Path | What it covers |
|---|---|
| [`docs/01-architecture.md`](docs/01-architecture.md) | End-to-end architecture and design principles |
| [`docs/02-data-contracts.md`](docs/02-data-contracts.md) | Typed contracts for each stage (`RawPost`, `QualityCandidate`, …) |
| [`docs/03-pipeline.md`](docs/03-pipeline.md) | What each stage does and why |
| [`docs/04-evaluation-and-replay.md`](docs/04-evaluation-and-replay.md) | Why one run isn't enough; replay manifest contract |
| [`docs/05-local-demo.md`](docs/05-local-demo.md) | Running the toy demo step by step |
| [`docs/06-safety-and-redaction.md`](docs/06-safety-and-redaction.md) | What was redacted from the originating private product, and why |
| [`docs/07-launch-checklist.md`](docs/07-launch-checklist.md) | Pre-publication checklist |
| [`docs/08-roadmap.md`](docs/08-roadmap.md) | What's planned (and what's deliberately not) |

## 11. Explicit boundaries (what this kit does NOT contain)

Read this before assuming any capability beyond the toy demo:

- **No real data.** Every post in `fixtures/toy_raw_posts.jsonl` is
  fully fictional. There is no second, hidden, "real" dataset.
- **No production UI.** This is a pipeline-only kit. Any dashboard
  shown in external screenshots lives in a separate, private
  repository.
- **No production prompts.** The intent gate uses a tiny generic
  lexicon, not the much larger production lexicon from the originating
  private product.
- **No production scoring weights.** `quality_score` is a length-norm
  placeholder, not a real model.
- **No real source / community / repo / app lists.** Platform names
  in fixtures are deliberately opaque (`forum_a`, `code_a`, etc.).
- **No API keys, no `.env`, no database credentials.** The kit needs
  none to run.
- **No scrapers.** The "collector" reads a JSONL file from disk. You
  bring your own ingest.
- **No LLM calls, no embedding API calls, no network calls.** The
  kit runs entirely offline on the Python standard library.

## 12. License

[Apache License 2.0](LICENSE). Use freely, attribute the kit, build on top.
Patent grant included.

## 13. Status

**Ready for GitHub publication.** The kit runs end-to-end on a toy
dataset with 21/21 passing tests, ships with CI (see
`.github/workflows/ci.yml`), and has completed pre-publication
redaction and secret scanning. See
[`docs/06-safety-and-redaction.md`](docs/06-safety-and-redaction.md) for the redaction story.
