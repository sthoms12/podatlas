from pathlib import Path
from typing import Any

import httpx
import pytest

from podatlas_pipeline.verify_books import (
    OpenLibraryVerifier,
    pick_best_open_library_doc,
    resolve_isbn_from_open_library_key,
)


class _FakeResponse:
    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("GET", "https://openlibrary.org"),
                response=httpx.Response(self.status_code),
            )

    def json(self) -> dict[str, Any]:
        return self._payload


def test_pick_best_open_library_doc_matches_author_and_isbn13():
    docs = [
        {
            "title": "Kyoto: A Cultural History",
            "author_name": ["John Dougill"],
            "isbn": ["0195301382", "9780195301380"],
            "key": "/works/OL12345W",
        },
        {
            "title": "Kyoto Travel Map",
            "author_name": ["Map Co"],
            "isbn": ["1111111111"],
            "key": "/works/OL99999W",
        },
    ]
    result = pick_best_open_library_doc("Kyoto: A Cultural History", "John Dougill", docs)
    assert result is not None
    assert result.title == "Kyoto: A Cultural History"
    assert result.author == "John Dougill"
    assert result.isbn == "9780195301380"
    assert result.open_library_key == "/works/OL12345W"


def test_pick_best_open_library_doc_filters_hallucinations():
    docs = [
        {
            "title": "Completely Unrelated Gardening Guide",
            "author_name": ["Someone Else"],
            "isbn": ["9780000000000"],
        }
    ]
    result = pick_best_open_library_doc("The Phantom City of Kyoto", "Fake Author", docs)
    assert result is None


def test_open_library_verify_requests_isbn_fields_and_refreshes_stale_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    captured_params: list[dict[str, Any]] = []

    def _mock_get(self, url, params=None, headers=None):
        assert "openlibrary.org/search.json" in str(url)
        captured_params.append(dict(params or {}))
        return _FakeResponse(
            {
                "docs": [
                    {
                        "key": "/works/OL3419979W",
                        "title": "The Gangs of New York",
                        "author_name": ["Herbert Asbury"],
                        "isbn": ["0306810670", "9780306810671"],
                    }
                ]
            }
        )

    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    cache_path = tmp_path / "open_library_cache.json"
    cache_path.write_text(
        '{"the gangs of new york::herbert asbury": {"title": "The Gangs of New York", "author": "Herbert Asbury", "isbn": null, "open_library_key": "/works/OL3419979W"}}',
        encoding="utf-8",
    )

    verifier = OpenLibraryVerifier(cache_path=cache_path)
    result = verifier.verify("The Gangs of New York", "Herbert Asbury")
    assert result is not None
    assert result.isbn == "9780306810671"
    assert len(captured_params) == 1
    assert "isbn" in captured_params[0]["fields"].split(",")

    # Second call uses the updated cached entry with an ISBN (no extra HTTP call)
    result2 = verifier.verify("The Gangs of New York", "Herbert Asbury")
    assert result2 is not None
    assert result2.isbn == "9780306810671"
    assert len(captured_params) == 1


def test_resolve_isbn_from_open_library_key_work_and_edition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    calls: list[str] = []

    def _mock_get(self, url, params=None, headers=None):
        url_str = str(url)
        calls.append(url_str)
        if url_str.endswith("/works/OL3419979W/editions.json"):
            return _FakeResponse(
                {
                    "entries": [
                        {"isbn_10": ["0306810670"]},
                        {"isbn_13": ["978-0-306-81067-1"]},
                    ]
                }
            )
        if url_str.endswith("/books/OL12345M.json"):
            return _FakeResponse({"isbn_10": ["0195301382"]})
        raise AssertionError(f"Unexpected URL: {url_str}")

    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    isbn_work = resolve_isbn_from_open_library_key("/works/OL3419979W")
    assert isbn_work == "9780306810671"

    isbn_edition = resolve_isbn_from_open_library_key("/books/OL12345M")
    assert isbn_edition == "0195301382"

    # Cached via OpenLibraryVerifier.resolve_isbn
    verifier = OpenLibraryVerifier(cache_path=tmp_path / "open_library_cache.json")
    assert verifier.resolve_isbn("/works/OL3419979W") == "9780306810671"
    before = len(calls)
    assert verifier.resolve_isbn("/works/OL3419979W") == "9780306810671"
    assert len(calls) == before
