"""Tests for hosted Whisper backends, backend auto-selection, and LLM 429 retry logic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import httpx

from podatlas_pipeline.config import PipelineSettings
from podatlas_pipeline.extract import LLMExtractor
from podatlas_pipeline.models import TranscriptSegment
from podatlas_pipeline.transcribe import (
    CloudflareWhisperTranscriber,
    GroqWhisperTranscriber,
    _parse_whisper_segments,
    build_transcriber,
)


def test_build_transcriber_auto_prefers_groq_then_cloudflare_then_skip():
    settings_groq = PipelineSettings(
        transcribe_backend="auto",
        groq_api_key="gsk_test",
        cloudflare_account_id="acc",
        cloudflare_api_token="tok",
    )
    t, src = build_transcriber(settings_groq)
    assert isinstance(t, GroqWhisperTranscriber)
    assert src == "groq_whisper"

    settings_cf = PipelineSettings(
        transcribe_backend="auto",
        groq_api_key="",
        cloudflare_account_id="acc",
        cloudflare_api_token="tok",
    )
    t2, src2 = build_transcriber(settings_cf)
    assert isinstance(t2, CloudflareWhisperTranscriber)
    assert src2 == "cloudflare_whisper"

    settings_skip = PipelineSettings(transcribe_backend="skip_audio", groq_api_key="gsk_test")
    t3, src3 = build_transcriber(settings_skip)
    assert t3 is None
    assert src3 == "skip_audio"


def test_build_transcriber_auto_skips_when_no_hosted_key_and_no_faster_whisper():
    settings = PipelineSettings(
        transcribe_backend="auto",
        groq_api_key="",
        cloudflare_account_id="",
        cloudflare_api_token="",
    )
    with patch("podatlas_pipeline.transcribe.importlib.util.find_spec", return_value=None):
        t, src = build_transcriber(settings)
    assert t is None
    assert src == "skip_audio"


def test_parse_whisper_segments_applies_offset_and_fallback():
    payload = {
        "segments": [
            {"start": 1.5, "end": 4.2, "text": " Welcome to Kyoto "},
            {"start": 5.0, "end": 8.0, "text": "   "},
        ]
    }
    segs = _parse_whisper_segments(payload, offset_sec=1200.0)
    assert len(segs) == 1
    assert segs[0].start == 1201.5
    assert segs[0].end == 1204.2
    assert segs[0].text == "Welcome to Kyoto"

    fallback = _parse_whisper_segments({"text": "Full fallback text"}, offset_sec=600.0)
    assert len(fallback) == 1
    assert fallback[0].start == 600.0
    assert fallback[0].text == "Full fallback text"


def test_llm_extractor_retries_on_429_and_succeeds():
    calls = {"count": 0}
    sample_json = (
        '{"isDestinationFocused": true, '
        '"primaryCities": [{"city": "Kyoto", "country": "Japan", "tagline": "Ancient temples"}], '
        '"summary": "Exploring Kyoto.", "books": [], "placesAndGear": []}'
    )

    class _FakeResp:
        def __init__(self, status_code: int, body: dict | None = None, headers: dict | None = None):
            self.status_code = status_code
            self._body = body or {}
            self.headers = headers or {}

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                req = httpx.Request("POST", "https://example.test/chat/completions")
                raise httpx.HTTPStatusError("err", request=req, response=httpx.Response(self.status_code, request=req))

        def json(self) -> dict:
            return self._body

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                return _FakeResp(429, headers={"Retry-After": "0"})
            return _FakeResp(200, {"choices": [{"message": {"content": sample_json}}]})

    extractor = LLMExtractor(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key="test-key",
        model="gemini-4-hydrogen",
        max_retries=3,
    )
    with patch("podatlas_pipeline.extract.httpx.Client", _FakeClient), patch("podatlas_pipeline.extract.time.sleep"):
        result = extractor.extract_episode(
            "Travel Show",
            "Kyoto Guide",
            [TranscriptSegment(start=0.0, end=5.0, text="Let us visit Kyoto.")],
        )

    assert calls["count"] == 2
    assert result.isDestinationFocused is True
    assert result.primaryCities[0].city == "Kyoto"
