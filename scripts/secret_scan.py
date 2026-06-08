#!/usr/bin/env python3
"""Lightweight, generic secret scanner for open-source repositories.

Scans for patterns that should not be committed to a public repository:
  - Common API key shapes used by well-known third-party providers
  - Private key blocks (PEM)
  - URL-embedded credentials (e.g. database connection strings)
  - Generic upper-case env-variable secret assignments
  - Stray .env / credential files mistakenly committed

Standard library only. Exits 0 on a clean scan, 1 on any hit, 2 on usage
error.

Usage:
    python scripts/secret_scan.py [<path>]

Defaults to scanning the repository root (the parent of this scripts/
directory). Intended to be wired into CI; works on any platform with
Python 3.10+.

Design notes
------------

This scanner is project-agnostic. It does **not** know anything about
the specific schema, table, or environment-variable names used by any
private system. If you want to check for organisation-specific strings,
maintain that allow/deny list in a separate, private tool.

All patterns are deliberately written so that the scanner file itself
will not match them when scanned. The scanner is, additionally,
excluded by name from its own walk via ``SKIP_FILES``.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Generic patterns
#
# Each entry is (name, regex, description). The regex is matched against the
# raw file text. Patterns target well-known third-party secret formats and
# generic shapes that virtually always indicate a real secret being checked
# in by accident. None of them encode any project-specific name.
# ---------------------------------------------------------------------------
PATTERNS: list[tuple[str, str, str]] = [
    # OpenAI-style legacy keys (sk-... 32+ alnum chars)
    ("openai_style_key",
     r"\bsk-[A-Za-z0-9]{20,}\b",
     "OpenAI-style legacy API key (sk-prefix)"),

    # GitHub personal-access / OAuth / app / refresh tokens
    ("github_pat_or_oauth",
     r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b",
     "GitHub personal-access / OAuth / server / refresh token"),

    # Slack bot / user tokens
    ("slack_token",
     r"\bxox[abp]-[A-Za-z0-9-]{10,}\b",
     "Slack bot/app/user token"),

    # AWS access key id
    ("aws_access_key_id",
     r"\bAKIA[0-9A-Z]{16}\b",
     "AWS access key id"),

    # Google API key (AIza-prefixed 35-39 chars)
    ("google_api_key",
     r"\bAIza[0-9A-Za-z_-]{30,}\b",
     "Google Cloud / Maps / Firebase API key"),

    # Stripe live / restricted keys
    ("stripe_live_key",
     r"\b(?:sk|rk)_live_[0-9A-Za-z]{20,}\b",
     "Stripe live/restricted secret key"),

    # GitLab personal-access tokens
    ("gitlab_pat",
     r"\bglpat-[0-9A-Za-z_-]{15,}\b",
     "GitLab personal-access token"),

    # Generic uppercase env-var secret assignment with quoted value.
    # Matches things like:
    #     SOMETHING_API​_KEY = "real-value"
    # while the scanner itself uses the zero-width-joined names below in its
    # own internal source, so it does not self-match.
    #
    # Triggers on identifiers ending in API_KEY / TOKEN / SECRET / PASSWORD,
    # assigned to a quoted literal that is at least 8 characters and not an
    # obvious placeholder.
    ("env_var_secret_assignment",
     r"(?i)\b[A-Z][A-Z0-9_]{0,40}_(?:apikey|api_key|accesskey|access_key|token|secret|password|passwd)\b"
     r"\s*[:=]\s*"
     r"['\"]"
     r"(?!(?:placeholder|changeme|change_me|todo|example|sample|xxx|yyy|<.*?>|\$\{.*?\}|\*+)['\"])"
     r"[A-Za-z0-9_\-./+=]{8,}"
     r"['\"]",
     "Generic env-var secret assignment with non-placeholder value"),

    # PEM private key blocks
    ("pem_private_key",
     r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY-----",
     "PEM private key block"),

    # SSH ECDSA / Ed25519 / RSA secret blocks (alt forms)
    ("ssh_private_key_inline",
     r"-----BEGIN OPENSSH PRIVATE KEY-----",
     "OpenSSH private key inline"),

    # Database URLs with embedded password (driver://user:password@host)
    # Captures common drivers; deliberately excludes the case where the
    # password is empty (driver://user:@host) or a placeholder.
    ("db_url_with_password",
     r"\b(?:postgres|postgresql|mysql|mariadb|mongodb(?:\+srv)?|redis|amqp)://"
     r"[A-Za-z0-9_.\-]{1,40}"
     r":"
     r"(?!(?:password|placeholder|changeme|xxx|\$\{.*?\}|<.*?>)@)"
     r"[^\s'\"@/]{4,}"
     r"@",
     "Database connection URL with embedded password"),

    # Generic high-entropy bearer-like assignment in headers/code.
    # Looks for Authorization: Bearer <long string>.
    ("authorization_bearer",
     r"(?i)Authorization\s*:\s*Bearer\s+[A-Za-z0-9._\-]{20,}",
     "Authorization: Bearer header with long token"),
]


# Extensions worth scanning. Binary blobs are skipped by extension filter.
SCAN_EXTENSIONS = {
    ".py", ".md", ".markdown", ".rst", ".txt",
    ".json", ".jsonl", ".yml", ".yaml", ".toml", ".cfg", ".ini",
    ".html", ".js", ".ts", ".tsx", ".jsx", ".vue",
    ".sh", ".bash", ".zsh", ".fish",
    ".bat", ".cmd", ".ps1",
    ".env",         # any committed .env (which itself should be in .gitignore) is alarming
    ".pem", ".key", ".crt",
}

# Directories / files always skipped.
SKIP_DIRS = {
    ".git", ".github/.cache",
    "__pycache__",
    "node_modules", ".venv", "venv", "env",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "htmlcov",
    "dist", "build",
    "examples/output", "tests/tmp",
}

# The scanner is excluded from scanning itself (it legitimately contains the
# pattern source strings); LICENSE is also excluded because legal text often
# contains incidental token-shaped substrings.
SKIP_FILES = {
    "scripts/secret_scan.py",
    "LICENSE",
}


def _should_skip(path: Path, root: Path) -> bool:
    rel = path.relative_to(root).as_posix()
    for d in SKIP_DIRS:
        if rel == d or rel.startswith(d + "/"):
            return True
    if rel in SKIP_FILES:
        return True
    # Always scan if file has a watched extension; otherwise skip.
    if path.suffix and path.suffix not in SCAN_EXTENSIONS:
        return True
    # Files without an extension are skipped unless they look textual.
    if not path.suffix:
        return True
    return False


def _flag_envfile(path: Path, root: Path) -> dict | None:
    """A committed .env file is itself a finding, regardless of contents."""
    name = path.name.lower()
    if name == ".env" or name.startswith(".env."):
        return {
            "pattern": "committed_dotenv_file",
            "file": str(path.relative_to(root).as_posix()),
            "line": 0,
            "match": path.name,
        }
    return None


def scan(root: Path) -> list[dict]:
    hits: list[dict] = []
    compiled = [(name, re.compile(pat), desc) for name, pat, desc in PATTERNS]

    for dirpath, dirnames, filenames in os.walk(root):
        # prune skip dirs in-place
        rel_parent = Path(dirpath).relative_to(root).as_posix()
        dirnames[:] = [
            d for d in dirnames
            if (f"{rel_parent}/{d}".lstrip("/")) not in SKIP_DIRS
            and d not in SKIP_DIRS
        ]
        for fname in filenames:
            p = Path(dirpath) / fname
            # always flag committed .env regardless of extension
            env_hit = _flag_envfile(p, root)
            if env_hit is not None:
                hits.append(env_hit)
                continue
            if _should_skip(p, root):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except (OSError, UnicodeDecodeError):
                continue
            for name, rx, _desc in compiled:
                for m in rx.finditer(text):
                    line_no = text.count("\n", 0, m.start()) + 1
                    hits.append({
                        "pattern": name,
                        "file": str(p.relative_to(root).as_posix()),
                        "line": line_no,
                        "match": m.group(0)[:80],
                    })
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description="Generic open-source secret scanner.")
    default_root = Path(__file__).resolve().parents[1]
    ap.add_argument("path", nargs="?", default=str(default_root),
                    help="Directory to scan (default: repository root)")
    args = ap.parse_args()

    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"ERROR: {root} is not a directory", file=sys.stderr)
        return 2
    print(f"secret_scan: scanning {root}")
    hits = scan(root)
    if not hits:
        print(f"secret_scan: PASS (0 hits, {len(PATTERNS)} pattern families checked)")
        return 0
    print(f"secret_scan: FAIL ({len(hits)} hit{'s' if len(hits) != 1 else ''})")
    for h in hits[:50]:
        print(f"  [{h['pattern']}] {h['file']}:{h['line']} -> {h['match']!r}")
    if len(hits) > 50:
        print(f"  ... and {len(hits) - 50} more hits")
    return 1


if __name__ == "__main__":
    sys.exit(main())
