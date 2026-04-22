import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class NormalizedTitle:
    raw: str
    cleaned: str
    tokens: tuple[str, ...]


_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]+", flags=re.UNICODE)


def normalize_title(raw: str, rules: dict) -> NormalizedTitle:
    text = unicodedata.normalize("NFKD", raw)
    text = "".join(c for c in text if not unicodedata.combining(c))

    if rules.get("lowercase", True):
        text = text.lower()

    for suffix in rules.get("strip_edition_suffixes", []) or []:
        text = text.replace(suffix, " ")

    for suffix in rules.get("strip_season_suffixes", []) or []:
        text = re.sub(rf"\b{re.escape(suffix)}\b\s*\d*", " ", text, flags=re.IGNORECASE)

    if rules.get("strip_punctuation", True):
        text = _PUNCT_RE.sub(" ", text)

    if rules.get("collapse_whitespace", True):
        text = _WHITESPACE_RE.sub(" ", text).strip()

    articles = rules.get("strip_leading_articles", []) or []
    for article in articles:
        if text.startswith(article + " "):
            text = text[len(article) + 1:]
            break

    tokens = tuple(text.split())
    return NormalizedTitle(raw=raw, cleaned=text, tokens=tokens)
