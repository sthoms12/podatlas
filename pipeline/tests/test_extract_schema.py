from podatlas_pipeline.extract import format_transcript_for_llm, parse_llm_json
from podatlas_pipeline.models import TranscriptSegment
from podatlas_pipeline.podcast_index import parse_srt_or_vtt


def test_parse_llm_json_strips_markdown_fences():
    raw = """Here is the extracted data:
```json
{
  "isDestinationFocused": true,
  "primaryCities": [{"city": "Kyoto", "country": "Japan", "tagline": "Zen temples and matcha."}],
  "summary": "Explores Edo-era Kyoto.",
  "books": [{"title": "Kyoto: A Cultural History", "author": "John Dougill", "quote": "Great primer", "timestampSec": 840}],
  "placesAndGear": [{"name": "Nishiki Market", "type": "Food", "note": "Historic covered market", "timestampSec": 1950}]
}
```
"""
    parsed = parse_llm_json(raw)
    assert parsed.isDestinationFocused is True
    assert parsed.primaryCities[0].city == "Kyoto"
    assert parsed.books[0].timestampSec == 840
    assert parsed.placesAndGear[0].type == "Food"


def test_format_transcript_for_llm():
    segs = [
        TranscriptSegment(start=0.0, end=5.0, text="Welcome to Kyoto."),
        TranscriptSegment(start=65.4, end=70.0, text="Visit Nishiki Market."),
    ]
    out = format_transcript_for_llm(segs)
    assert "[00:00] Welcome to Kyoto." in out
    assert "[01:05] Visit Nishiki Market." in out


def test_parse_srt_or_vtt():
    vtt = """WEBVTT

00:00:10.000 --> 00:00:14.500
Hello from <b>Kyoto</b>!

00:01:02.000 --> 00:01:05.000
Check out Honen-in Temple.
"""
    segs = parse_srt_or_vtt(vtt)
    assert len(segs) == 2
    assert segs[0].start == 10.0
    assert segs[0].text == "Hello from Kyoto!"
    assert segs[1].start == 62.0


def test_system_prompt_specifies_mmss_to_seconds_conversion():
    from podatlas_pipeline.extract import SYSTEM_PROMPT

    assert "timestampSec" in SYSTEM_PROMPT
    assert "minutes * 60 + seconds" in SYSTEM_PROMPT
    assert "[MM:SS]" in SYSTEM_PROMPT
    assert "without extracting any books or places" in SYSTEM_PROMPT


def test_repair_place_timestamps_from_cached_transcripts(tmp_path):
    from podatlas_pipeline.cli import (
        repair_place_timestamps_from_transcripts,
        save_cached_transcript,
    )
    from podatlas_pipeline.models import (
        CachedEpisodeTranscript,
        CityData,
        EpisodeMention,
        EpisodeRecord,
        PlaceOrGearRecord,
    )

    # Timed transcript for LA episode
    save_cached_transcript(
        tmp_path,
        CachedEpisodeTranscript(
            id="la-ep-1",
            guid="guid-la-1",
            showSlug="this-is-taste",
            showTitle="This Is TASTE",
            category="Food",
            title="Quarter Sheets",
            audioUrl="https://example.com/la.mp3",
            durationSec=4958,
            publishedAt="2026-12-23",
            transcriptSource="cloudflare_whisper",
            segments=[
                TranscriptSegment(start=0.0, end=12.0, text="Quarter Sheets intro at zero."),
                TranscriptSegment(start=145.7, end=155.0, text="Today we talk about Quarter Sheets in Echo Park."),
                TranscriptSegment(start=412.2, end=420.0, text="They started as a pop-up in Glendale."),
                TranscriptSegment(start=620.0, end=630.0, text="We also visited Borough Hall on our trip."),
            ],
        ),
    )

    # Untimed transcript (all segments start == 0.0)
    save_cached_transcript(
        tmp_path,
        CachedEpisodeTranscript(
            id="untimed-ep",
            guid="guid-untimed",
            showSlug="ottoman-history-podcast",
            showTitle="Ottoman History Podcast",
            category="History",
            title="Fener",
            audioUrl="https://example.com/ohp.mp3",
            durationSec=0,
            publishedAt="2026-12-01",
            transcriptSource="content_encoded",
            segments=[
                TranscriptSegment(start=0.0, end=0.0, text="Exploring Fener and Golden Horn."),
            ],
        ),
    )

    cities = {
        "los-angeles-usa": CityData(
            id="los-angeles-usa",
            name="Los Angeles",
            country="USA",
            lat=34.0522,
            lon=-118.2437,
            primaryCategory="Food",
            tagline="LA food.",
            episodes=[
                EpisodeRecord(
                    id="la-ep-1",
                    show="This Is TASTE",
                    title="Quarter Sheets",
                    category="Food",
                    audioUrl="https://example.com/la.mp3",
                    durationSec=4958,
                    publishedAt="2026-12-23",
                    summary="Summary",
                    mentions=[
                        EpisodeMention(sec=0, type="place", label="Quarter Sheets"),
                        EpisodeMention(sec=0, type="place", label="Borough Hall (Brooklyn City Hall)"),
                        EpisodeMention(sec=999, type="place", label="Glendale"),
                    ],
                )
            ],
            placesAndGear=[
                PlaceOrGearRecord(
                    name="Quarter Sheets",
                    type="Food",
                    note="Pan pizza.",
                    episodeId="la-ep-1",
                    timestampSec=0,
                    show="This Is TASTE",
                ),
                PlaceOrGearRecord(
                    name="Borough Hall (Brooklyn City Hall)",
                    type="Landmark",
                    note="Matched after stripping parentheticals.",
                    episodeId="la-ep-1",
                    timestampSec=0,
                    show="This Is TASTE",
                ),
                PlaceOrGearRecord(
                    name="Glendale",
                    type="Landmark",
                    note="Already has non-zero timestamp.",
                    episodeId="la-ep-1",
                    timestampSec=999,
                    show="This Is TASTE",
                ),
                PlaceOrGearRecord(
                    name="Not Mentioned Place",
                    type="Landmark",
                    note="Absent from transcript.",
                    episodeId="la-ep-1",
                    timestampSec=0,
                    show="This Is TASTE",
                ),
            ],
        ),
        "istanbul-turkey": CityData(
            id="istanbul-turkey",
            name="Istanbul",
            country="Turkey",
            lat=41.0082,
            lon=28.9784,
            primaryCategory="History",
            tagline="Historic city.",
            episodes=[
                EpisodeRecord(
                    id="untimed-ep",
                    show="Ottoman History Podcast",
                    title="Fener",
                    category="History",
                    audioUrl="https://example.com/ohp.mp3",
                    durationSec=0,
                    publishedAt="2026-12-01",
                    summary="Summary",
                    mentions=[EpisodeMention(sec=0, type="place", label="Fener")],
                )
            ],
            placesAndGear=[
                PlaceOrGearRecord(
                    name="Fener",
                    type="Landmark",
                    note="Untimed transcript stays at 0.",
                    episodeId="untimed-ep",
                    timestampSec=0,
                    show="Ottoman History Podcast",
                )
            ],
        ),
    }

    repairs = repair_place_timestamps_from_transcripts(cities, cache_dir=tmp_path)
    assert len(repairs) == 2

    la_places = {p.name: p for p in cities["los-angeles-usa"].placesAndGear}
    # Zero timestamp filled from earliest segment with start > 0
    assert la_places["Quarter Sheets"].timestampSec == 145
    assert la_places["Borough Hall (Brooklyn City Hall)"].timestampSec == 620
    # Non-zero timestamp is never overwritten
    assert la_places["Glendale"].timestampSec == 999
    # Unmatched place stays at 0
    assert la_places["Not Mentioned Place"].timestampSec == 0

    # Episode mentions updated in sync
    la_mentions = {m.label: m.sec for m in cities["los-angeles-usa"].episodes[0].mentions}
    assert la_mentions["Quarter Sheets"] == 145
    assert la_mentions["Borough Hall (Brooklyn City Hall)"] == 620
    assert la_mentions["Glendale"] == 999

    # All-zero-start transcript leaves timestamp at 0
    assert cities["istanbul-turkey"].placesAndGear[0].timestampSec == 0
    assert cities["istanbul-turkey"].episodes[0].mentions[0].sec == 0

