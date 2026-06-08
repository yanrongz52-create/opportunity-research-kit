"""Text utilities — normalization, tokenization, similarity.

Standard library only. Works on mixed Chinese + English. No external NLP
dependencies. The closed product uses SBERT for semantic similarity; this
kit deliberately uses token overlap to stay dependency-free and teachable.
"""
from __future__ import annotations

import re
import unicodedata

# Stopwords kept intentionally minimal and generic. The closed product has a
# tuned, much larger stopword set per language and per platform; that is IP.
_STOPWORDS_EN = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "at", "for", "with", "and", "or", "but",
    "this", "that", "these", "those", "it", "its", "i", "we", "you",
    "they", "he", "she", "my", "your", "their", "our",
})
_STOPWORDS_ZH = frozenset({
    "的", "了", "在", "是", "我", "你", "他", "她", "它", "我们", "你们",
    "和", "也", "都", "就", "不", "没", "有", "这", "那", "一个", "什么",
    "怎么", "为什么", "可以", "可能", "应该", "需要",
})

# NUL byte removal — same defensive trick the closed product's collectors
# use (PG breaks on NUL in text columns). Kept here even though we don't
# hit a DB in this kit.
_NUL_RE = re.compile(r"\x00")


def normalize_text(text: str | None) -> str:
    """Lowercase, NFKC, strip control bytes. Empty input → empty string."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _NUL_RE.sub("", text)
    text = text.strip().lower()
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text)
    return text


# Word-character tokens for English; single CJK chars become 2-grams so a
# Chinese post like "翻译质量差" produces ["翻译", "译质", "质量", "量差"].
# This is a deliberate, simple approach — production code uses jieba / SBERT.
_EN_TOKEN_RE = re.compile(r"[a-z0-9]+", re.UNICODE)
_CJK_RE = re.compile(r"[一-鿿]")


def tokenize(text: str, *, min_len: int = 2) -> list[str]:
    """Tokenize a string into a list of tokens. Filters stopwords.

    English: word-character runs.
    Chinese: character bigrams (no jieba dependency).
    """
    norm = normalize_text(text)
    if not norm:
        return []
    tokens: list[str] = []
    # English/numeric tokens
    for tok in _EN_TOKEN_RE.findall(norm):
        if len(tok) < min_len:
            continue
        if tok in _STOPWORDS_EN:
            continue
        tokens.append(tok)
    # Chinese bigrams from the contiguous CJK runs
    for run_match in re.finditer(r"[一-鿿]+", norm):
        run = run_match.group(0)
        if len(run) < 2:
            continue
        for i in range(len(run) - 1):
            bigram = run[i:i + 2]
            if bigram in _STOPWORDS_ZH:
                continue
            tokens.append(bigram)
    return tokens


def jaccard_similarity(a: list[str], b: list[str]) -> float:
    """Jaccard = |A ∩ B| / |A ∪ B|. Returns 0.0 if either side is empty."""
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    inter = sa & sb
    union = sa | sb
    if not union:
        return 0.0
    return len(inter) / len(union)


def is_short_text(text: str | None, *, min_chars: int = 10) -> bool:
    """A post is 'short' (and thus often noise) if its normalized form has
    fewer than `min_chars` characters. Default 10 is conservative — short
    posts in pain-point mining are often "+1" / "same here" noise.
    """
    return len(normalize_text(text)) < min_chars


def count_chars(text: str | None) -> int:
    """Character count of normalized text. Used for boundary checks."""
    return len(normalize_text(text))
