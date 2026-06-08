# Contributing to opportunity-research-kit

Thanks for your interest. This is a **reference implementation**, not a
production library, and the contribution model reflects that.

## Before you start

This repository ships a tiny, dependency-free Python pipeline:

- 5 stages: ingest → quality gate → intent gate → clustering → trend
- All contracts in `src/contracts.py`
- A toy dataset in `fixtures/`
- 21 unit tests (`unittest`, no external runner)
- CI that runs the pipeline + tests + a secret scan on every push

Before opening an issue or PR, please run the pipeline and tests locally:

```bash
python -m src.replay.run_toy_pipeline
python -m unittest discover tests -v
python scripts/secret_scan.py
```

If any of those fail on `main`, please open a bug report first.

## What we welcome

- Bug fixes in the kit's own code (especially around portability, edge
  cases in the existing rules, or unit-test gaps).
- Documentation clarifications, especially if you tried to follow the
  README / `docs/05-local-demo.md` and got stuck.
- Small improvements to the toy fixture (more diverse noise, more
  language coverage) **as long as the additions are 100% fictional**
  (see SECURITY.md).
- New tests that catch a regression you observed.
- A new "swap-in" implementation behind an existing contract — for
  example, an SBERT-based clustering implementation that returns
  `OpportunityCluster` instances. We won't merge it into `src/` unless
  it stays dependency-free, but a separate `examples/` directory or
  `contrib/` plug-in is welcome.

## What we will not accept

- **Real platform-scraping code.** This kit deliberately ships no
  network-touching collectors. PRs that add scrapers for Reddit,
  Hacker News, GitHub Issues, app stores, etc. will be closed.
  Bring-your-own-ingest is the design.
- **Real raw data.** No real posts, scraped or hand-collected, in
  fixtures or tests.
- **API keys, `.env` files, database credentials.** In any form,
  including "example" values that look real.
- **Curated source lists** (subreddit names, GitHub repo lists, app IDs,
  community names, etc.). Open-sourcing such lists may violate
  third-party platform Terms of Service.
- **Production prompts or scoring weights** copied from any other
  product. This kit's intentionally generic rules are the contribution
  surface for prompt-shaped work; if you want to ship your own
  high-quality prompt, do it in your own fork.
- **Heavyweight dependencies.** The kit stays on the Python standard
  library. PRs that add `numpy`, `pandas`, `scikit-learn`,
  `sentence-transformers`, etc. into `src/` will be redirected to
  `contrib/` or `examples/`.

## Pull-request flow

1. Open an issue first if your change is more than a typo. Briefly
   describe what you want to change and why.
2. Fork, branch, commit.
3. Run the three local commands listed above. All must pass.
4. Add or update a unit test where it makes sense.
5. Open the PR. Reference the issue.
6. CI will run on Linux + Windows × Python 3.10/3.11/3.12, plus a
   secret scan and a hygiene check.

## Code style

- Standard library only in `src/`.
- 4-space indent, type hints encouraged.
- Generic naming. No platform-specific or product-specific names.
- Keep gate logic transparent: a contributor should be able to read
  `gates/quality_gate.py` end to end in 30 seconds.

## License

By contributing you agree that your work is licensed under
[Apache-2.0](LICENSE), the same license as the rest of the kit.
