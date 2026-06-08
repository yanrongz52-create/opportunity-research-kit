# Security Policy

This project is a reference implementation. It ships **no secrets**, **no
real data**, and **no scraping endpoints**. That said, here is how to
report security concerns and how the project keeps itself clean.

## Reporting a vulnerability

If you discover a security issue in the kit itself — for example, a
code-injection risk in the rule lexicons, a path-traversal in the
fixture loader, or a way to leak data through the manifest — please
**do not open a public issue**. Instead:

1. Open a draft GitHub security advisory on the repository's "Security"
   tab, OR
2. Email the maintainer listed in the GitHub profile / repository
   metadata.

Please include:
- A minimal reproduction (preferably a failing test against the toy
  fixture).
- The expected vs observed behaviour.
- Any constraints on disclosure timing on your side.

A reasonable maintainer response window is **14 days**.

## What is **not** a security issue here

- The kit deliberately accepts arbitrary text in `RawPost.body`. Users
  putting their own data through the pipeline are responsible for
  treating that text as untrusted upstream.
- The kit deliberately does **not** call any LLM, embedding API, or
  external service. If you wire one in via a fork, the security
  posture of that integration is your responsibility.
- The kit deliberately uses Python's standard library only. There are
  no third-party dependencies to track CVEs against.

## Project-side commitments (no real data, ever)

To make accidental data leakage difficult, the kit ships three layered
defences:

1. **`.gitignore`** blocks `.env*`, `*.key`, `*.pem`, `secrets/`,
   `*.sql.gz`, `*.snapshot`, `real_*.{json,jsonl,csv}`,
   `production_*.*`, `*_production.*`, `*.sqlite*`, `examples/output/`.
2. **CI secret-scan job** runs `scripts/secret_scan.py` on every push
   and PR. The scanner is standard library only and fails the build on
   any of: common third-party API key shapes (`sk-…`, `ghp_…`/`gho_…`,
   `xox…`, `AKIA…`, `AIza…`, `sk_live_…`, `glpat-…`), generic
   `UPPER_CASE_*_KEY/TOKEN/SECRET/PASSWORD = "…"` assignments with a
   non-placeholder value, PEM / OpenSSH private-key blocks, database
   URLs with an embedded password, `Authorization: Bearer …` headers,
   and any committed `.env*` file. It checks 12 generic pattern
   families; it does **not** ship organisation-specific name lists (see
   the note at the top of `scripts/secret_scan.py`).
3. **Hygiene CI job** rejects any commit that contains `__pycache__`,
   `*.pyc`, or non-empty `examples/output/` / `tests/tmp/` trees.

## Redaction principles

Even outside CI, the kit's content discipline is:

- All `platform_name` values in fixtures are opaque (`forum_a`,
  `code_a`, …). No real platform names.
- All `author_hash` values are opaque tokens. No real usernames.
- All bodies in fixtures are fully fabricated.
- Internal table / column names from the originating private codebase
  do **not** appear in source, documentation, or fixtures.
- The kit needs **no environment variables** to run. If a future
  contribution requires one, please document it explicitly and add it
  to the secret-scanner's known-name list as a refusal pattern (not as
  an example).

## If you accidentally committed a secret

1. Treat it as already public. Rotate the credential immediately.
2. Open an advisory or contact the maintainer so a force-push history
   rewrite (if the leak is recent) can be coordinated.
3. Do not just delete the file in a follow-up commit — git history
   keeps it visible.

Thank you for keeping the project safe.
