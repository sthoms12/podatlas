"""Book verification against the free Open Library Search API."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
OPEN_LIBRARY_BASE_URL = "https://openlibrary.org"
OPEN_LIBRARY_USER_AGENT = "PodAtlas/0.2 (+https://github.com/sthoms12/podatlas)"
OPEN_LIBRARY_SEARCH_FIELDS = "key,title,author_name,isbn"

_OL_KEY_WORK_RE = re.compile(r"^/works/OL\d+W$")
_OL_KEY_EDITION_RE = re.compile(r"^/books/OL\d+M$")


@dataclass(frozen=True)
class VerifiedBook:
    title: str
    author: str
    isbn: str | None
    open_library_key: str | None
    wikidata_id: str | None = None


def _clean_isbn(raw: Any) -> str | None:
    if not raw:
        return None
    cleaned = re.sub(r"[^0-9Xx]", "", str(raw)).upper()
    if len(cleaned) in (10, 13):
        return cleaned
    return None


def _pick_isbn_from_record(record: dict[str, Any]) -> tuple[str | None, str | None]:
    isbn13 = next((c for c in (_clean_isbn(x) for x in (record.get("isbn_13") or [])) if c), None)
    isbn10 = next((c for c in (_clean_isbn(x) for x in (record.get("isbn_10") or [])) if c), None)
    return isbn13, isbn10


def resolve_isbn_from_open_library_key(
    open_library_key: str | None,
    *,
    cache: dict[str, str | None] | None = None,
    timeout: float = 15.0,
) -> str | None:
    """Resolve an ISBN-13 (preferred) or ISBN-10 from an Open Library work or edition key."""
    if not open_library_key:
        return None
    key = str(open_library_key).strip().split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if not key:
        return None
    if not key.startswith("/"):
        key = f"/{key}"
    if cache is not None and key in cache:
        return cache[key]

    is_work = bool(_OL_KEY_WORK_RE.fullmatch(key))
    is_edition = bool(_OL_KEY_EDITION_RE.fullmatch(key))
    if not (is_work or is_edition):
        return None

    headers = {"User-Agent": OPEN_LIBRARY_USER_AGENT}
    isbn: str | None = None
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            if is_work:
                resp = client.get(
                    f"{OPEN_LIBRARY_BASE_URL}{key}/editions.json",
                    params={"limit": 50},
                    headers=headers,
                )
                resp.raise_for_status()
                entries = resp.json().get("entries") or []
                first_isbn10: str | None = None
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    i13, i10 = _pick_isbn_from_record(entry)
                    if i13:
                        isbn = i13
                        break
                    if i10 and first_isbn10 is None:
                        first_isbn10 = i10
                if isbn is None:
                    isbn = first_isbn10
            else:
                resp = client.get(
                    f"{OPEN_LIBRARY_BASE_URL}{key}.json",
                    headers=headers,
                )
                resp.raise_for_status()
                payload = resp.json()
                if isinstance(payload, dict):
                    i13, i10 = _pick_isbn_from_record(payload)
                    isbn = i13 or i10
    except Exception:
        return None

    if cache is not None:
        cache[key] = isbn
    return isbn


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def _title_overlap(query_title: str, candidate_title: str) -> float:
    q = _tokens(query_title)
    c = _tokens(candidate_title)
    if not q or not c:
        return 0.0
    return len(q & c) / len(q)


def pick_best_open_library_doc(
    query_title: str,
    query_author: str,
    docs: list[dict[str, Any]],
    min_title_overlap: float = 0.5,
) -> VerifiedBook | None:
    """Select the highest-confidence Open Library match or return None if likely hallucinated."""
    best_score = 0.0
    best_doc: dict[str, Any] | None = None

    author_tokens = _tokens(query_author)
    for doc in docs[:8]:
        cand_title = str(doc.get("title") or "").strip()
        if not cand_title:
            continue
        title_score = _title_overlap(query_title, cand_title)
        if title_score < min_title_overlap:
            continue

        cand_authors = doc.get("author_name") or []
        author_bonus = 0.0
        if author_tokens and cand_authors:
            cand_author_tokens = _tokens(" ".join(cand_authors))
            if author_tokens & cand_author_tokens:
                author_bonus = 0.35

        isbn_bonus = 0.05 if doc.get("isbn") else 0.0
        score = title_score + author_bonus + isbn_bonus
        if score > best_score:
            best_score = score
            best_doc = doc

    if not best_doc:
        return None

    isbns = [c for c in (_clean_isbn(i) for i in (best_doc.get("isbn") or [])) if c]
    isbn13 = next((i for i in isbns if len(i) == 13), isbns[0] if isbns else None)
    authors = best_doc.get("author_name") or []
    author = authors[0] if authors else (query_author or "Unknown Author")
    return VerifiedBook(
        title=str(best_doc["title"]).strip(),
        author=str(author).strip(),
        isbn=isbn13,
        open_library_key=best_doc.get("key"),
    )


class OpenLibraryVerifier:
    """Caches Open Library book lookups on disk to stay polite and fast."""

    def __init__(
        self,
        cache_path: Path | None = None,
        timeout: float = 15.0,
        fallback_verifier: Any | None = None,
    ) -> None:
        self.cache_path = cache_path
        self.isbn_cache_path = (
            cache_path.parent / "open_library_isbn_cache.json" if cache_path else None
        )
        self.timeout = timeout
        self.fallback_verifier = fallback_verifier
        self._cache: dict[str, dict[str, Any] | None] = {}
        self._isbn_cache: dict[str, str | None] = {}
        if cache_path and cache_path.exists():
            try:
                loaded = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._cache = loaded
            except Exception:
                self._cache = {}
        if self.isbn_cache_path and self.isbn_cache_path.exists():
            try:
                loaded_isbn = json.loads(self.isbn_cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded_isbn, dict):
                    self._isbn_cache = loaded_isbn
            except Exception:
                self._isbn_cache = {}

    def _save_cache(self) -> None:
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self._cache, indent=2), encoding="utf-8")

    def _save_isbn_cache(self) -> None:
        if self.isbn_cache_path:
            self.isbn_cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.isbn_cache_path.write_text(json.dumps(self._isbn_cache, indent=2), encoding="utf-8")

    def resolve_isbn(self, open_library_key: str | None) -> str | None:
        if not open_library_key:
            return None
        key = str(open_library_key).strip().split("?", 1)[0].split("#", 1)[0].rstrip("/")
        if key and not key.startswith("/"):
            key = f"/{key}"
        had_key = key in self._isbn_cache
        isbn = resolve_isbn_from_open_library_key(
            key,
            cache=self._isbn_cache,
            timeout=self.timeout,
        )
        if not had_key and key in self._isbn_cache:
            self._save_isbn_cache()
        return isbn

    def _run_fallback(self, title: str, author: str) -> VerifiedBook | None:
        if self.fallback_verifier is None:
            return None
        if hasattr(self.fallback_verifier, "verify_book"):
            return self.fallback_verifier.verify_book(title, author)
        if hasattr(self.fallback_verifier, "verify"):
            return self.fallback_verifier.verify(title, author)
        return None

    def verify(self, title: str, author: str = "") -> VerifiedBook | None:
        cache_key = f"{title.strip().lower()}::{author.strip().lower()}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            if cached:
                if cached.get("isbn"):
                    return VerifiedBook(**cached)
                # Cached entry without an ISBN is stale (older search omitted fields=isbn); re-check.
            else:
                return self._run_fallback(title, author)

        params: dict[str, Any] = {
            "title": title,
            "limit": 6,
            "fields": OPEN_LIBRARY_SEARCH_FIELDS,
        }
        if author:
            params["author"] = author

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(
                    OPEN_LIBRARY_SEARCH_URL,
                    params=params,
                    headers={"User-Agent": OPEN_LIBRARY_USER_AGENT},
                )
                resp.raise_for_status()
                docs = resp.json().get("docs", [])
        except Exception:
            if cache_key in self._cache and self._cache[cache_key]:
                return VerifiedBook(**self._cache[cache_key])  # type: ignore[arg-type]
            return self._run_fallback(title, author)

        verified = pick_best_open_library_doc(title, author, docs)
        if verified and not verified.isbn and verified.open_library_key:
            resolved_isbn = self.resolve_isbn(verified.open_library_key)
            if resolved_isbn:
                verified = VerifiedBook(
                    title=verified.title,
                    author=verified.author,
                    isbn=resolved_isbn,
                    open_library_key=verified.open_library_key,
                    wikidata_id=verified.wikidata_id,
                )

        self._cache[cache_key] = (
            {
                "title": verified.title,
                "author": verified.author,
                "isbn": verified.isbn,
                "open_library_key": verified.open_library_key,
            }
            if verified
            else None
        )
        self._save_cache()
        if verified:
            return verified
        return self._run_fallback(title, author)
