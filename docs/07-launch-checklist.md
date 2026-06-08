# 07 · Launch Checklist

> Use this before publishing this repository (or any fork) to a public
> GitHub remote. The checklist is intentionally pessimistic — every item
> should be **passing**, not "probably fine".

---

## Cleanliness

- [ ] No `__pycache__` directories anywhere under tracked paths
- [ ] No `*.pyc` files anywhere under tracked paths
- [ ] `examples/output/` is empty (or absent)
- [ ] `tests/tmp/` is empty (or absent)
- [ ] No `.env*` file is present
- [ ] No `*.sqlite*` / `*.dump` / `*.sql.gz` / `*.snapshot` file is present
- [ ] No `node_modules/` / `.venv/` / `venv/` directory is committed

Verify:

```bash
find . \( -name '__pycache__' -o -name '*.pyc' \) -print
find examples/output -type f 2>/dev/null
find tests/tmp -mindepth 1 -type d 2>/dev/null
find . -name '.env*' -type f 2>/dev/null
```

All four commands should print nothing.

---

## Secret / private-reference scan

- [ ] `python scripts/secret_scan.py` returns exit code 0 ("PASS")
- [ ] Reviewed the scanner's pattern list (`scripts/secret_scan.py`,
      `PATTERNS` constant) — if you added any new collectors or
      providers in your fork, add their secret-name patterns there.

---

## Pipeline

- [ ] `python -m src.replay.run_toy_pipeline --quiet` exits with code 0
- [ ] The generated `examples/output/replay_manifest.json` has all five
      invariants pass (`I1` through `I5`)
- [ ] Counts in the manifest match `fixtures/toy_expected_outputs.json`

---

## Tests

- [ ] `python -m unittest discover tests -v` exits with code 0
- [ ] All 21 tests pass
- [ ] No `PermissionError` / no `tests/tmp/` residue after the run

---

## Documentation

- [ ] `README.md` "Expected outcome" counts match the actual pipeline
      output
- [ ] `README.md` boundaries section is present (§11)
- [ ] `LICENSE` is present (Apache-2.0)
- [ ] `CONTRIBUTING.md` is present
- [ ] `SECURITY.md` is present
- [ ] `docs/01..08` are present
- [ ] No internal company names, internal table names, internal
      repository names, or absolute local paths in any file outside
      `LICENSE` and `scripts/secret_scan.py` (the scanner legitimately
      contains the pattern strings)

---

## CI

- [ ] `.github/workflows/ci.yml` is present
- [ ] CI runs three jobs:
  - `pipeline-and-tests` (matrix: Linux + Windows × Python 3.10/3.11/3.12)
  - `secret-scan` (standard library, no third-party dependencies)
  - `hygiene` (rejects `__pycache__` / `*.pyc` / `examples/output/`)
- [ ] CI has been observed green at least once on the `main` branch

---

## Repository metadata

- [ ] Repository description set on GitHub (~70 chars: "Reference
      implementation: turn noisy community data into product
      opportunity signal")
- [ ] Topics added: `opportunity-discovery`, `pain-point-mining`,
      `python`, `pipeline`, `reference-implementation`, `apache-2.0`
- [ ] Default branch is `main`
- [ ] "Issues" and "Discussions" enabled or disabled deliberately
- [ ] If private repo first: switch to public only after the above
      items pass

---

## First-tag release notes

When tagging `v0.1.0`:

- Mention this is a **reference implementation, not a hosted product**
- Link to `docs/06-safety-and-redaction.md` and `SECURITY.md`
- Mention the standard-library-only constraint
- Mention the toy dataset is fictional

---

## Recommended first-publish workflow (manual, do not automate)

Once every item above has been ticked off **locally**, the actual
publication is short. The list below assumes you are creating a brand
new public repository — not pushing into an existing one.

### Final local checks (run in this order)

```bash
# 1. Pipeline + tests + scanner all green
python -m src.replay.run_toy_pipeline --quiet
python -m unittest discover tests -v
python scripts/secret_scan.py

# 2. File hygiene: each of these commands must print nothing
find . -name '__pycache__' -type d 2>/dev/null
find . -name '*.pyc' 2>/dev/null
find examples/output -type f 2>/dev/null
find tests/tmp -mindepth 1 -type d 2>/dev/null
find . -name '.env*' -type f 2>/dev/null
```

### Initialise git (fresh init, not from any monorepo)

```bash
# From inside the repository directory
git init
git status                       # sanity-check what will be committed
git add .
git status                       # confirm again before the commit
git commit -m "Initial public release (v0.1.0)"
git tag v0.1.0
```

### Create the public repository and push

Either use the GitHub web UI (recommended for first time), or:

```bash
gh repo create opportunity-research-kit \
    --public \
    --description "Reference implementation: turn noisy community data into product opportunity signal" \
    --source=. \
    --remote=origin \
    --push
git push --tags
```

If you prefer manual remote setup:

```bash
git remote add origin git@github.com:<your-handle>/opportunity-research-kit.git
git branch -M main
git push -u origin main
git push --tags
```

### After the first push

1. Open the GitHub repository "Actions" tab and confirm the CI run is green.
2. Add repository topics: `opportunity-discovery`, `pain-point-mining`,
   `python`, `pipeline`, `reference-implementation`, `apache-2.0`.
3. Pin a short description in the repository sidebar.
4. (Optional) Add 2–3 anonymised screenshots under `docs/screenshots/`
   and reference them from the README.
5. Link the public repository from any portfolio site / résumé / blog post.

---

## Things to NEVER upload (hard rules)

Even when adding follow-up commits later, the repository must never
contain any of:

- `.env`, `.env.*`, `*.key`, `*.pem` or any other credential files
- Real raw posts collected from any live platform
- Production prompts copied from any other system
- Curated source / community / repository / app lists from any other system
- Any closed-source UI code
- Private internal reports, planning docs, decision logs
- Deployment scripts, server IPs, reverse-proxy or pg-tuning configs
- API keys, OAuth tokens, database passwords (in any form)

If you're unsure, run `python scripts/secret_scan.py` again before pushing.

---

## Common pitfalls

- Running tests once locally leaves `examples/output/replay_manifest.json`
  behind; commit only after cleaning.
- Stale `.idea/` / `.vscode/` may accidentally include local paths;
  `.gitignore` lists them but check `git status` before pushing.
- A `git clone` of this repo into a personal monorepo can mis-tag PR
  authorship — recommended to keep this kit in its own repo with a
  clean `git init`.
