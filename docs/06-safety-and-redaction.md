# 06 · Safety and Redaction

> What was deliberately removed from the closed product before publishing
> this kit, and why.

---

## 6.1 Position statement

This kit is the public, sanitised counterpart of a private SaaS-style
product. The private product is much larger and is *not* shipped here.
This document explains what was kept out and the reasoning behind each
decision, so contributors understand the line.

A short version: **the kit owns the method, the closed product owns the
data, the prompts, the weights, the source lists, and the UI.**

---

## 6.2 What was redacted (and why)

### Real raw data

- **Why redacted**: every real post belongs to a third-party platform
  with its own Terms of Service. Some platforms permit research use,
  some don't, some require attribution, some require deletion on
  request. We can't satisfy all of those simultaneously in a public
  repo.
- **What's shipped instead**: `fixtures/toy_raw_posts.jsonl` — 67
  fully fictional posts (English + Chinese mixed) with synthetic
  authors, opaque platform names (`forum_a`, `code_a`, `app_a`,
  `signal_a`), and contrived but realistic body text.

### Production prompts

- **Why redacted**: the production prompts encode the closed product's
  *opinion* about what is and isn't a high-value pain point. That's the
  business logic. Open-sourcing it has zero educational value (anyone
  can write a classification prompt) and gives competitors a copy of
  the moat for free.
- **What's shipped instead**: rule-based intent classification with
  short lexicons — small enough to fit on screen, transparent enough to
  modify. A real deployment is expected to swap in its own classifier.

### Production scoring weights

- **Why redacted**: the closed product has a 130-signal-word quality
  lexicon, per-platform weights, and a 0–9 LLM score. The lexicon + the
  weights are the moat.
- **What's shipped instead**: a length-normalized stand-in score in
  `quality_gate.py`. The shape of the contract (`quality_score`,
  `quality_reason`) is identical so production code can plug in.

### Curated community / repo / app lists

- **Why redacted**: real lists tell competitors which communities, which
  code-hosting repos, which app-store entries the closed product watches.
  Some platforms also explicitly forbid publishing curated lists derived
  from their data.
- **What's shipped instead**: `fixtures/toy_platform_manifest.json`
  with opaque names. Bring your own list.

### Complete frontend dashboard

- **Why redacted**: the live dashboard is a Next.js application with
  18+ React components, three separate views (Opportunities / Trends /
  Reports / Search), a search-research workspace, citation rendering, a
  progress panel, and a full Tailwind theme. Open-sourcing it would
  produce a one-click competitor clone.
- **What's shipped instead**: nothing UI-related. The kit is
  pipeline-only.

### Search-research agent + planner + writer

- **Why redacted**: the closed product has a search-research agent with
  a 7-decision orchestrator gate (`ready_to_write`,
  `needs_clarification`, `needs_authoritative_sources`, etc.), a
  five-tier authority classification, a cite-or-explain writer
  contract, and a follow-up router. The agent's overall *shape* is
  documented at architectural level in the closed product's docs, but
  the prompts and judge rules are IP.
- **What's shipped instead**: nothing. The kit deliberately stops at
  trend metrics, because shipping a "fake" research agent without the
  real prompts would be misleading.

### Scheduler / production deployment

- **Why redacted**: the closed product has a scheduler hardening pack
  built from a real 7-day production trial that surfaced several
  reliability blockers (process-timeout handling, identity-resolution
  edge cases, classifier guard skips). The fixes are interesting, but the scheduler
  itself is opinion-laden and tightly coupled to the closed product's
  table layout.
- **What's shipped instead**: the `ReplayManifest` is the orchestration
  primitive. Cron / systemd / Airflow integration is left to the reader.

### Real `.env` / API keys / database credentials

- **Why redacted**: obvious. The kit's `.gitignore` blocks `.env`,
  `*.key`, `*.pem`, and a few other patterns at three different layers
  to make accidental commits hard.
- **What's shipped instead**: no environment file at all. The kit needs
  no secrets.

### Internal task documentation

- **Why redacted**: the closed product has internal architecture docs,
  decision logs, blocker registers, and per-iteration evaluation
  reports. These are useful for the team but reveal too much about the
  shape of the live system (e.g. exact platform names, exact LLM
  provider slot numbers, exact product-signal boundary rules).
- **What's shipped instead**: these six docs (`01..06`), written from
  scratch for the kit, with no platform-specific names or version
  numbers leaked.

---

## 6.3 How to extend without leaking

If you fork this kit and add real data / real collectors / real prompts:

1. **Never commit raw posts.** Even sanitised samples accumulate into a
   dataset over time. Use a separate private repo or storage bucket.
2. **Never commit your community / repo / app list.** The list itself
   is competitive intelligence, even if the items are individually
   public.
3. **Never commit production prompts in plain text in a public repo.**
   Use a private fork, a secrets manager, or a config file path that
   resolves only at runtime.
4. **Hash author identifiers before they enter `RawPost`.** The kit's
   `author_hash` field name signals this is expected upstream — don't
   put raw usernames there.
5. **Audit your dedupe identity rule.** If you target code-issue
   platforms with cross-repo issue numbers (GitHub, GitLab), make sure
   your `content_hash` includes the repo. This is the
   `tests/test_invariants.py::DedupeInvariantTest` rule — keep it
   green.
6. **Respect platform ToS.** Each platform has different rules about
   crawling, attribution, and re-publication. The kit does not pretend
   to know your jurisdiction's enforcement rules — that's on you.
7. **Watch for prompt-injection risk.** If you feed body text from
   forums or app reviews into an LLM, attackers can plant instructions
   in posts. The closed product handles this via a tier-aware filter +
   cite-or-explain validator. None of that is in this kit.

---

## 6.4 Three-layer accident-prevention

The kit ships these three layers to make accidental leakage hard:

1. **`.gitignore`** — blocks `.env*`, `*.key`, `*.pem`, `secrets/`,
   `*.sql.gz`, `*.snapshot`, `real_*.json`, `real_*.jsonl`,
   `real_*.csv`, `production_*.*`, `*_production.*`.
2. **Generic naming convention** — every contract field, platform name,
   and class name in this kit is generic. The closed product's internal
   table and column names are kept private; the kit's contracts use
   intentionally abstract terms like `RawPost`, `OpportunityCluster`,
   `TrendMetric`.
3. **Zero-secrets-by-design** — the kit needs no API keys, no DB
   credentials, no LLM access to run. If you ever find yourself adding
   a secret to make a test pass, stop: tests should not require
   production credentials.

---

## 6.5 The line, summarised

| Public (in this kit) | Private (NOT in this kit) |
|---|---|
| Contracts (`RawPost`, `OpportunityCluster`, …) | Real schema names |
| Pipeline shape (5 stages) | Real LLM prompts |
| Toy lexicons | 130-signal-word production lexicon |
| Toy dataset (67 fictional posts) | Real corpus |
| Generic invariants (5) | Production invariants (7+ in closed product) |
| Token-overlap clustering | SBERT centroid clustering |
| `growth_flag` (4 values) | Denominator-aware normalized growth, 4 scopes |
| Replay manifest contract | Production promote contract (strict-equality + sidecar + rollback) |
| Apache-2.0 license | Closed source |
| Empty-state dashboard screenshots | Live Next.js dashboard |
