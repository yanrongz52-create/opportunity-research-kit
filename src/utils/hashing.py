"""Content-hash utility used for de-duplication.

Repo-aware hashing for code-issue platforms: an issue number alone is not
unique across repositories, so the hash of a code_issue post mixes the
repo identifier in.  This mirrors a real lesson from the closed product
(blind hashing once caused cross-repo issue collisions before being fixed).
"""
from __future__ import annotations

import hashlib

from .text import normalize_text


def content_hash(*,
                 platform: str,
                 body: str | None,
                 repo: str | None = None,
                 title: str | None = None) -> str:
    """Stable SHA-256 of (platform, normalized body, optional repo, optional title).

    code_issue platforms MUST pass `repo` so the hash is repo-aware. Other
    platforms can omit `repo`. Title is folded in for app reviews where a
    short body may collide.
    """
    parts: list[str] = [
        f"platform={platform}",
        f"body={normalize_text(body)}",
    ]
    if repo:
        parts.append(f"repo={normalize_text(repo)}")
    if title:
        parts.append(f"title={normalize_text(title)}")
    joined = "\n".join(parts).encode("utf-8")
    return hashlib.sha256(joined).hexdigest()
