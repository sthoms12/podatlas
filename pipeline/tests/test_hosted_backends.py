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


def test_run_transcribe_pass_round_robin_across_shows(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "show-a,Show A,Travel,https://example.com/a.rss,,10\n"
        "show-b,Show B,Food,https://example.com/b.rss,,10\n"
        "show-c,Show C,Culture,https://example.com/c.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))
    monkeypatch.setenv("PODATLAS_TRANSCRIBE_BACKEND", "skip_audio")

    def _fake_fetch(show):
        return [
            RawEpisode(
                id=f"{show.slug}-ep{i}",
                guid=f"guid-{show.slug}-{i}",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep {i}",
                audio_url=f"https://example.com/{show.slug}-{i}.mp3",
                duration_sec=1800,
                published_at="2026-10-01",
                description="",
                transcript_url=f"https://example.com/{show.slug}-{i}.vtt",
                content_encoded="",
            )
            for i in range(1, 4)
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(
        cli,
        "fetch_transcript_if_available",
        lambda url: [TranscriptSegment(start=0.0, end=5.0, text="Sample transcript.")],
    )

    stats = cli.run_transcribe_pass(max_episodes=4)
    assert stats["cachedFromRss"] == 4
    assert stats["roundRobinStartIndex"] == 0
    assert stats["roundRobinNextIndex"] == 1
    cached = cli.load_cached_transcripts(cache_dir)
    slugs = [ep.showSlug for ep in cached]
    # Round 1 takes 1 each from show-a, show-b, show-c; Round 2 takes 1 more from show-a
    assert slugs.count("show-a") == 2
    assert slugs.count("show-b") == 1
    assert slugs.count("show-c") == 1


def test_run_transcribe_pass_persists_round_robin_cursor_across_runs(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "show-a,Show A,Travel,https://example.com/a.rss,,10\n"
        "show-b,Show B,History,https://example.com/b.rss,,10\n"
        "show-c,Show C,Food,https://example.com/c.rss,,10\n"
        "show-d,Show D,Culture,https://example.com/d.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))
    monkeypatch.setenv("PODATLAS_TRANSCRIBE_BACKEND", "skip_audio")

    def _fake_fetch(show):
        return [
            RawEpisode(
                id=f"{show.slug}-ep{i}",
                guid=f"guid-{show.slug}-{i}",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep {i}",
                audio_url=f"https://example.com/{show.slug}-{i}.mp3",
                duration_sec=1800,
                published_at="2026-10-01",
                description="",
                transcript_url=f"https://example.com/{show.slug}-{i}.vtt",
                content_encoded="",
            )
            for i in range(1, 4)
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(
        cli,
        "fetch_transcript_if_available",
        lambda url: [TranscriptSegment(start=0.0, end=5.0, text="Sample transcript.")],
    )

    # Run 1 takes show-a and show-b, saving next index = 2 (show-c)
    stats1 = cli.run_transcribe_pass(max_episodes=2)
    assert stats1["roundRobinStartIndex"] == 0
    assert stats1["roundRobinNextIndex"] == 2
    slugs1 = sorted(ep.showSlug for ep in cli.load_cached_transcripts(cache_dir))
    assert slugs1 == ["show-a", "show-b"]

    # Simulate Pass 2 saving processed_guids via _save_checkpoint — must preserve round_robin_index=2
    checkpoint_path = cache_dir / "last_processed.json"
    cli._save_checkpoint(checkpoint_path, {"guid-show-a-1", "guid-show-b-1"})
    processed, rr_idx = cli._load_checkpoint_state(checkpoint_path)
    assert rr_idx == 2
    assert processed == {"guid-show-a-1", "guid-show-b-1"}

    # Run 2 resumes at index 2 (show-c) and visits show-c and show-d instead of restarting at show-a
    stats2 = cli.run_transcribe_pass(max_episodes=2)
    assert stats2["roundRobinStartIndex"] == 2
    assert stats2["roundRobinNextIndex"] == 0
    slugs2 = sorted(ep.showSlug for ep in cli.load_cached_transcripts(cache_dir))
    assert slugs2 == ["show-a", "show-b", "show-c", "show-d"]


def test_run_transcribe_pass_enforces_max_audio_minutes_budget(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "audio-a,Audio A,Travel,https://example.com/a.rss,,10\n"
        "audio-b,Audio B,Travel,https://example.com/b.rss,,10\n"
        "rss-c,RSS C,Travel,https://example.com/c.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))

    class _FakeTranscriber:
        def __init__(self):
            self.calls = 0

        def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0):
            self.calls += 1
            return [TranscriptSegment(start=0.0, end=3000.0, text="Audio transcript.")]

    fake_transcriber = _FakeTranscriber()
    monkeypatch.setattr(cli, "build_transcriber", lambda settings, local_cls=None: (fake_transcriber, "cloudflare_whisper"))

    def _fake_fetch(show):
        if show.slug == "rss-c":
            return [
                RawEpisode(
                    id="rss-c-ep1",
                    guid="guid-rss-c-1",
                    show_slug=show.slug,
                    show_title=show.title,
                    category=show.category,
                    title="Free RSS Episode",
                    audio_url="https://example.com/c.mp3",
                    duration_sec=3600,
                    published_at="2026-10-01",
                    description="",
                    transcript_url="https://example.com/c.vtt",
                    content_encoded="",
                )
            ]
        return [
            RawEpisode(
                id=f"{show.slug}-ep1",
                guid=f"guid-{show.slug}-1",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} 50-min Ep",
                audio_url=f"https://example.com/{show.slug}.mp3",
                duration_sec=3000,  # 50 minutes
                published_at="2026-10-01",
                description="",
                transcript_url=None,
                content_encoded="",
            )
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(
        cli,
        "fetch_transcript_if_available",
        lambda url: [TranscriptSegment(start=0.0, end=10.0, text="RSS transcript.")] if url else None,
    )

    # Budget of 60 min fits audio-a (50 min), skips audio-b (50+50 > 60), and still caches free rss-c
    stats = cli.run_transcribe_pass(max_episodes=10, max_audio_minutes=60)
    assert fake_transcriber.calls == 1
    assert stats["transcribedWithWhisper"] == 1
    assert stats["audioMinutesTranscribed"] == 50
    assert stats["skippedAudioBudget"] == 1
    assert stats["cachedFromRss"] == 1
    slugs = sorted(ep.showSlug for ep in cli.load_cached_transcripts(cache_dir))
    assert slugs == ["audio-a", "rss-c"]


def test_run_transcribe_pass_reserves_whisper_for_destination_shows(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "good-food-kcrw,Good Food (KCRW),Food,https://example.com/food.rss,,10\n"
        "travel-diaries,The Travel Diaries,Travel,https://example.com/travel.rss,,10\n"
        "the-urbanist,The Urbanist (Monocle),Culture,https://example.com/urbanist.rss,,10\n"
        "general-culture,General Culture,Culture,https://example.com/culture.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))

    transcribed_urls: list[str] = []

    class _FakeTranscriber:
        def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0):
            transcribed_urls.append(audio_url)
            return [TranscriptSegment(start=0.0, end=1200.0, text="Sample audio.")]

    monkeypatch.setattr(cli, "build_transcriber", lambda settings, local_cls=None: (_FakeTranscriber(), "cloudflare_whisper"))

    def _fake_fetch(show):
        subject_loc = "Lisbon, PT" if show.slug == "general-culture" else None
        return [
            RawEpisode(
                id=f"{show.slug}-ep1",
                guid=f"guid-{show.slug}-1",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep 1",
                audio_url=f"https://example.com/{show.slug}.mp3",
                duration_sec=1200,
                published_at="2026-10-01",
                description="",
                transcript_url=None,
                subject_location=subject_loc,
                content_encoded="",
            )
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(cli, "fetch_transcript_if_available", lambda url: None)

    stats = cli.run_transcribe_pass(max_episodes=10, max_audio_minutes=180)
    # Travel + city-focused Culture (the-urbanist) + <podcast:location> (general-culture) are transcribed;
    # general Food show without <podcast:location> is skipped for Whisper.
    assert stats["transcribedWithWhisper"] == 3
    assert stats["skippedAudioNonDestination"] == 1
    slugs = sorted(ep.showSlug for ep in cli.load_cached_transcripts(cache_dir))
    assert slugs == ["general-culture", "the-urbanist", "travel-diaries"]


def test_run_transcribe_pass_circuit_breaks_on_429_quota_exhaustion(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode
    from podatlas_pipeline.transcribe import QuotaExhaustedError

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "audio-a,Audio A,Travel,https://example.com/a.rss,,10\n"
        "audio-b,Audio B,Travel,https://example.com/b.rss,,10\n"
        "rss-c,RSS C,Travel,https://example.com/c.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))

    class _QuotaFailTranscriber:
        def __init__(self):
            self.calls = 0

        def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0):
            self.calls += 1
            raise QuotaExhaustedError("HTTP 429 quota exhausted")

    fake = _QuotaFailTranscriber()
    monkeypatch.setattr(cli, "build_transcriber", lambda settings, local_cls=None: (fake, "cloudflare_whisper"))

    def _fake_fetch(show):
        return [
            RawEpisode(
                id=f"{show.slug}-ep{i}",
                guid=f"guid-{show.slug}-{i}",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep {i}",
                audio_url=f"https://example.com/{show.slug}-{i}.mp3",
                duration_sec=1200,
                published_at="2026-10-01",
                description="",
                transcript_url=f"https://example.com/{show.slug}-{i}.vtt" if show.slug == "rss-c" else None,
                content_encoded="",
            )
            for i in range(1, 5)
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(
        cli,
        "fetch_transcript_if_available",
        lambda url: [TranscriptSegment(start=0.0, end=10.0, text="RSS transcript.")] if url else None,
    )

    stats = cli.run_transcribe_pass(max_episodes=10, max_audio_minutes=180)
    # Only 1 Whisper call attempted before circuit-breaker trips; free RSS episodes still cached
    assert fake.calls == 1
    assert stats["transcribeErrors"] == 1
    assert stats["skippedAudioQuota"] >= 4
    assert stats["cachedFromRss"] == 4


def test_run_transcribe_pass_caps_consecutive_audio_errors_per_show(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.podcast_index import RawEpisode

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "broken-show,Broken Show,Travel,https://example.com/broken.rss,,10\n"
        "healthy-show,Healthy Show,Travel,https://example.com/healthy.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))

    calls: list[str] = []

    class _SelectiveTranscriber:
        def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0):
            calls.append(audio_url)
            if "broken-show" in audio_url:
                raise RuntimeError("ffmpeg failed (exit 69): Invalid data found when processing input")
            return [TranscriptSegment(start=0.0, end=600.0, text="Healthy audio.")]

    monkeypatch.setattr(
        cli, "build_transcriber", lambda settings, local_cls=None: (_SelectiveTranscriber(), "cloudflare_whisper")
    )

    def _fake_fetch(show):
        return [
            RawEpisode(
                id=f"{show.slug}-ep{i}",
                guid=f"guid-{show.slug}-{i}",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep {i}",
                audio_url=f"https://example.com/{show.slug}-{i}.mp3",
                duration_sec=600,
                published_at="2026-10-01",
                description="",
                transcript_url=None,
                content_encoded="",
            )
            for i in range(1, 8)
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(cli, "fetch_transcript_if_available", lambda url: None)

    stats = cli.run_transcribe_pass(max_episodes=2, max_audio_minutes=180)
    broken_calls = [u for u in calls if "broken-show" in u]
    # Stops after 2 consecutive failures instead of hammering all 7 episodes
    assert len(broken_calls) == 2
    assert stats["transcribeErrors"] == 2
    assert stats["transcribedWithWhisper"] == 2


def test_download_audio_file_rejects_html_response(tmp_path: Path):
    import pytest
    from podatlas_pipeline.transcribe import download_audio_file

    class _FakeStreamResp:
        headers = {"content-type": "text/html; charset=utf-8"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_bytes(self, chunk_size=65536):
            yield b"<html>Access Denied</html>"

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def stream(self, *args, **kwargs):
            return _FakeStreamResp()

    with patch("podatlas_pipeline.transcribe.httpx.Client", _FakeClient):
        with pytest.raises(ValueError, match="Non-audio content-type"):
            download_audio_file("https://example.com/ep.mp3", tmp_path / "ep.mp3")




