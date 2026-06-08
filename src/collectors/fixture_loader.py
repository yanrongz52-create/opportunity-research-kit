"""Fixture loader — the only 'collector' this kit ships.

It reads JSONL fixtures from disk. No network calls. The closed product
implements real collectors for each platform; those are deliberately not in
this kit because they require curated source lists and platform-specific
ToS handling that are product IP.

This file is therefore named ``fixture_loader`` rather than after any
specific platform — the message is: bring your own ingest, this kit
handles the rest.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from ..contracts import RawPost, PlatformManifest, PLATFORM_KINDS, ROUTES


def load_fixture(path: str | Path) -> list[RawPost]:
    """Read a JSONL file into a list of RawPost.

    Validates every record:
      - required fields present
      - platform_kind in PLATFORM_KINDS
      - route in ROUTES
      - code_issue must carry a non-empty repo (mirrors the closed product's
        repo-aware identity rule)
    Bad records raise ValueError with the offending line number.
    """
    p = Path(path)
    posts: list[RawPost] = []
    with p.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"fixture line {lineno}: invalid JSON: {e}") from e
            try:
                post = _validate_and_construct(obj, lineno)
            except (KeyError, ValueError) as e:
                raise ValueError(f"fixture line {lineno}: {e}") from e
            posts.append(post)
    return posts


def load_manifest(path: str | Path) -> list[PlatformManifest]:
    """Load a JSON file describing the fixture's platform manifests."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    out: list[PlatformManifest] = []
    for entry in data.get("platforms", []):
        out.append(PlatformManifest(
            platform_name=entry["platform_name"],
            platform_kind=entry["platform_kind"],
            window_start=entry["window_start"],
            window_end=entry["window_end"],
            expected_route=entry["expected_route"],
            description=entry.get("description", ""),
            notes=list(entry.get("notes", [])),
        ))
    return out


def stream_fixture(path: str | Path) -> Iterator[RawPost]:
    """Generator version for very large fixtures (not used by the toy demo)."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            yield _validate_and_construct(obj, lineno)


def _validate_and_construct(obj: dict, lineno: int) -> RawPost:
    for key in ("post_id", "platform_kind", "platform_name", "external_id",
                "body", "created_at", "route"):
        if key not in obj:
            raise KeyError(f"missing field '{key}'")
    if obj["platform_kind"] not in PLATFORM_KINDS:
        raise ValueError(f"unknown platform_kind '{obj['platform_kind']}'")
    if obj["route"] not in ROUTES:
        raise ValueError(f"unknown route '{obj['route']}'")
    if obj["platform_kind"] == "code_issue":
        repo = obj.get("repo")
        if not repo:
            raise ValueError("code_issue must carry a non-empty 'repo' field "
                             "(repo-aware identity rule)")
    return RawPost(
        post_id=str(obj["post_id"]),
        platform_kind=obj["platform_kind"],
        platform_name=obj["platform_name"],
        external_id=str(obj["external_id"]),
        title=obj.get("title"),
        body=obj["body"],
        author_hash=obj.get("author_hash"),
        created_at=obj["created_at"],
        route=obj["route"],
        repo=obj.get("repo"),
        lang=obj.get("lang"),
        raw_score=obj.get("raw_score"),
    )
