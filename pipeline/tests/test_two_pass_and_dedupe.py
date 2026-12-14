from pathlib import Path

from podatlas_pipeline.cli import (
    load_cached_transcripts,
    merge_extraction_into_cities,
    save_cached_transcript,
)
from podatlas_pipeline.geocode import GeoCity, GeoNamesIndex
from podatlas_pipeline.models import (
    CachedEpisodeTranscript,
    EpisodeExtraction,
    ExtractedBook,
    ExtractedCityRef,
    ExtractedPlaceOrGear,
    TranscriptSegment,
)
from podatlas_pipeline.podcast_index import RawEpisode, is_skippable_episode


def test_is_skippable_episode_filters_short_and_trailers():
    short_ep = RawEpisode(
        id="ep-short",
        guid="g-short",
        show_slug="test",
        show_title="Test Show",
        category="Travel",
        title="Quick Update",
        audio_url="https://example.com/a.mp3",
        duration_sec=180,
        published_at="2026-10-01",
        description="",
    )
    skip, _ = is_skippable_episode(short_ep, min_duration_sec=600)
    assert skip is True

    trailer_ep = RawEpisode(
        id="ep-trailer",
        guid="g-trailer",
        show_slug="test",
        show_title="Test Show",
        category="History",
        title="Season 4 Official Trailer",
        audio_url="https://example.com/b.mp3",
        duration_sec=0,
        published_at="2026-10-01",
        description="",
    )
    skip2, _ = is_skippable_episode(trailer_ep, min_duration_sec=600)
    assert skip2 is True

    real_ep = RawEpisode(
        id="ep-real",
        guid="g-real",
        show_slug="test",
        show_title="Test Show",
        category="History",
        title="Walking the Tokaido: Kyoto",
        audio_url="https://example.com/c.mp3",
        duration_sec=2880,
        published_at="2026-10-01",
        description="",
    )
    skip3, _ = is_skippable_episode(real_ep, min_duration_sec=600)
    assert skip3 is False


def test_cached_transcript_roundtrip(tmp_path: Path):
    item = CachedEpisodeTranscript(
        id="ky-1",
        guid="guid-1",
        showSlug="history-of-japan",
        showTitle="History of Japan Podcast",
        category="History",
        title="Kyoto in Edo",
        audioUrl="https://example.com/ky1.mp3",
        durationSec=2880,
        publishedAt="2026-10-01",
        transcriptSource="faster_whisper",
        segments=[TranscriptSegment(start=10.0, end=15.0, text="Welcome to Kyoto.")],
    )
    save_cached_transcript(tmp_path, item)
    loaded = load_cached_transcripts(tmp_path)
    assert len(loaded) == 1
    assert loaded[0].id == "ky-1"
    assert loaded[0].segments[0].text == "Welcome to Kyoto."


def test_merge_extraction_is_idempotent():
    geonames = GeoNamesIndex([GeoCity("kyoto-japan", "Kyoto", "Japan", "JP", 35.01, 135.77, 1465000)])
    cached_ep = CachedEpisodeTranscript(
        id="ky-1",
        guid="guid-1",
        showSlug="history-of-japan",
        showTitle="History of Japan Podcast",
        category="History",
        title="Kyoto in Edo",
        audioUrl="https://example.com/ky1.mp3",
        durationSec=2880,
        publishedAt="2026-10-01",
        transcriptSource="rss_tag",
        segments=[],
    )
    extraction = EpisodeExtraction(
        isDestinationFocused=True,
        primaryCities=[ExtractedCityRef(city="Kyoto", country="Japan", tagline="Zen temples.")],
        summary="Edo-era Kyoto.",
        books=[
            ExtractedBook(title="The Book of Tea", author="Kakuzo Okakura", timestampSec=620),
            ExtractedBook(title="The Book of Tea", author="Kakuzo Okakura", timestampSec=620),
        ],
        placesAndGear=[
            ExtractedPlaceOrGear(name="Honen-in Temple", type="Landmark", note="Quiet gate", timestampSec=1120),
            ExtractedPlaceOrGear(name="Honen-in Temple", type="Landmark", note="Duplicate", timestampSec=1120),
        ],
    )

    cities: dict = {}
    assert merge_extraction_into_cities(cities, cached_ep, extraction, geonames) == 1
    # Merging the same episode a second time must be a no-op
    assert merge_extraction_into_cities(cities, cached_ep, extraction, geonames) == 0

    kyoto = cities["kyoto-japan"]
    assert len(kyoto.episodes) == 1
    assert len(kyoto.books) == 1
    assert len(kyoto.placesAndGear) == 1


def test_merge_does_not_create_second_city_for_regional_episode():
    geonames = GeoNamesIndex(
        [
            GeoCity("bolzano-italy", "Bolzano", "Italy", "IT", 46.4983, 11.3548, 107000),
            GeoCity("merano-italy", "Merano", "Italy", "IT", 46.6682, 11.1595, 41000),
            GeoCity("bordeaux-france", "Bordeaux", "France", "FR", 44.8378, -0.5792, 260000),
            GeoCity("cognac-france", "Cognac", "France", "FR", 45.6958, -0.3287, 18500),
        ]
    )

    # Case A: neither city exists yet — creates first city only, not a second thin city page (F27)
    ep_regional = CachedEpisodeTranscript(
        id="untold-041c360267",
        guid="guid-bolzano-merano",
        showSlug="untold-italy",
        showTitle="Untold Italy",
        category="Travel",
        title="South Tyrol: Bolzano and Merano",
        audioUrl="https://example.com/south-tyrol.mp3",
        durationSec=2400,
        publishedAt="2026-12-10",
        transcriptSource="rss_tag",
        segments=[],
    )
    ext_regional = EpisodeExtraction(
        isDestinationFocused=True,
        primaryCities=[
            ExtractedCityRef(city="Bolzano", country="Italy", tagline="Gateway to the Dolomites."),
            ExtractedCityRef(city="Merano", country="Italy", tagline="Alpine spa town."),
        ],
        summary="Exploring South Tyrol.",
        books=[],
        placesAndGear=[],
    )
    cities: dict = {}
    assert merge_extraction_into_cities(cities, ep_regional, ext_regional, geonames) == 1
    assert "bolzano-italy" in cities
    assert "merano-italy" not in cities

    # Case B: Bordeaux already exists, Cognac does not — even if Cognac is listed first,
    # attach to existing Bordeaux and do not create Cognac
    from podatlas_pipeline.models import CityData

    cities["bordeaux-france"] = CityData(
        id="bordeaux-france",
        name="Bordeaux",
        country="France",
        lat=44.8378,
        lon=-0.5792,
        primaryCategory="Travel",
        tagline="Wine capital of France.",
    )
    ep_wine = CachedEpisodeTranscript(
        id="amateu-79d610d0df",
        guid="guid-bordeaux-cognac",
        showSlug="amateur-traveler",
        showTitle="Amateur Traveler",
        category="Travel",
        title="Cognac and Bordeaux",
        audioUrl="https://example.com/bordeaux.mp3",
        durationSec=2400,
        publishedAt="2026-12-10",
        transcriptSource="rss_tag",
        segments=[],
    )
    ext_wine = EpisodeExtraction(
        isDestinationFocused=True,
        primaryCities=[
            ExtractedCityRef(city="Cognac", country="France", tagline="Brandy town."),
            ExtractedCityRef(city="Bordeaux", country="France", tagline="Wine capital."),
        ],
        summary="Southwest France wine trail.",
        books=[],
        placesAndGear=[],
    )
    assert merge_extraction_into_cities(cities, ep_wine, ext_wine, geonames) == 1
    assert "cognac-france" not in cities
    assert any(ep.id == "amateu-79d610d0df" for ep in cities["bordeaux-france"].episodes)

    # Case C: episode already indexed on Bordeaux cannot later create Cognac
    ext_cognac_only = EpisodeExtraction(
        isDestinationFocused=True,
        primaryCities=[ExtractedCityRef(city="Cognac", country="France", tagline="Brandy town.")],
        summary="Cognac revisited.",
        books=[],
        placesAndGear=[],
    )
    assert merge_extraction_into_cities(cities, ep_wine, ext_cognac_only, geonames) == 0
    assert "cognac-france" not in cities


def test_merge_replaces_placeholders_only_when_playable_episode_lands():
    from podatlas_pipeline.models import BookRecord, CityData, EpisodeRecord, PlaceOrGearRecord

    geonames = GeoNamesIndex(
        [
            GeoCity("kyoto-japan", "Kyoto", "Japan", "JP", 35.0116, 135.7681, 1465000),
            GeoCity("edinburgh-scotland", "Edinburgh", "United Kingdom", "GB", 55.9533, -3.1883, 506520),
        ]
    )
    cities = {
        "kyoto-japan": CityData(
            id="kyoto-japan",
            name="Kyoto",
            country="Japan",
            lat=35.0116,
            lon=135.7681,
            primaryCategory="History",
            tagline="Imperial temples.",
            episodes=[
                EpisodeRecord(
                    id="ky-1",
                    show="Placeholder Show",
                    title="Placeholder Kyoto Ep",
                    category="History",
                    audioUrl="",
                    durationSec=1800,
                    publishedAt="2026-01-01",
                    summary="Seeded placeholder.",
                )
            ],
            books=[
                BookRecord(
                    title="Seeded Placeholder Book",
                    author="Seed Author",
                    episodeId="ky-1",
                    show="Placeholder Show",
                    timestampSec=100,
                    quote="Seeded quote",
                ),
                BookRecord(
                    title="Wikidata Kyoto Novel",
                    author="Real Novelist",
                    episodeId="",
                    show="",
                    timestampSec=0,
                    quote="Set in Kyoto",
                    wikidataId="Q12345",
                    source="wikidata",
                ),
            ],
            placesAndGear=[
                PlaceOrGearRecord(
                    name="Seeded Temple",
                    type="Landmark",
                    note="Seeded note",
                    episodeId="ky-1",
                    timestampSec=200,
                    show="Placeholder Show",
                )
            ],
        ),
        "edinburgh-scotland": CityData(
            id="edinburgh-scotland",
            name="Edinburgh",
            country="United Kingdom",
            lat=55.9533,
            lon=-3.1883,
            primaryCategory="History",
            tagline="Old Town closes.",
            episodes=[
                EpisodeRecord(
                    id="ed-1",
                    show="Placeholder Show",
                    title="Placeholder Edinburgh Ep",
                    category="History",
                    audioUrl="",
                    durationSec=1800,
                    publishedAt="2026-01-01",
                    summary="Seeded placeholder.",
                )
            ],
        ),
    }

    real_ep = CachedEpisodeTranscript(
        id="hoj-real-1",
        guid="guid-hoj-real-1",
        showSlug="history-of-japan",
        showTitle="History of Japan",
        category="History",
        title="Heian Kyoto",
        audioUrl="https://example.com/heian-kyoto.mp3",
        durationSec=2400,
        publishedAt="2026-12-12",
        transcriptSource="rss_tag",
        segments=[],
    )
    extraction = EpisodeExtraction(
        isDestinationFocused=True,
        primaryCities=[ExtractedCityRef(city="Kyoto", country="Japan", tagline="Imperial capital.")],
        summary="Founding of Heian-kyo.",
        books=[ExtractedBook(title="The Tale of Genji", author="Murasaki Shikibu", timestampSec=400)],
        placesAndGear=[ExtractedPlaceOrGear(name="Kyoto Imperial Palace", type="Landmark", note="Former seat", timestampSec=600)],
    )

    assert merge_extraction_into_cities(cities, real_ep, extraction, geonames) == 1

    kyoto = cities["kyoto-japan"]
    assert [ep.id for ep in kyoto.episodes] == ["hoj-real-1"]
    assert {b.title for b in kyoto.books} == {"Wikidata Kyoto Novel", "The Tale of Genji"}
    assert [p.name for p in kyoto.placesAndGear] == ["Kyoto Imperial Palace"]

    # Untouched placeholder city keeps its placeholder
    assert [ep.id for ep in cities["edinburgh-scotland"].episodes] == ["ed-1"]


def test_run_transcribe_pass_prioritizes_high_demand_and_placeholder_cities(tmp_path: Path, monkeypatch):
    from podatlas_pipeline import cli
    from podatlas_pipeline.models import CityData, EpisodeRecord

    shows_csv = tmp_path / "shows.csv"
    shows_csv.write_text(
        "slug,title,category,rss_url,podcast_index_id,max_episodes\n"
        "general-travel,General Travel,Travel,https://example.com/gen.rss,,10\n"
        "history-of-rome,The History of Rome,History,https://example.com/rome.rss,,10\n"
        "destination-morocco-podcast,Destination Morocco Podcast,Travel,https://example.com/morocco.rss,,10\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    output_dir = tmp_path / "public"
    data_dir = output_dir / "data"
    data_dir.mkdir(parents=True)
    # Seed Marrakech with a placeholder so destination-morocco-podcast enters the priority group
    marrakech = CityData(
        id="marrakech-morocco",
        name="Marrakech",
        country="Morocco",
        lat=31.6295,
        lon=-7.9811,
        primaryCategory="Travel",
        tagline="Red city.",
        episodes=[
            EpisodeRecord(
                id="ma-1",
                show="Placeholder",
                title="Placeholder Marrakech",
                category="Travel",
                audioUrl="",
                durationSec=1800,
                publishedAt="2026-01-01",
                summary="Placeholder",
            )
        ],
    )
    (data_dir / "marrakech-morocco.json").write_text(marrakech.model_dump_json(), encoding="utf-8")

    monkeypatch.setenv("PODATLAS_SHOWS_CSV", str(shows_csv))
    monkeypatch.setenv("PODATLAS_CACHE_DIR", str(cache_dir))
    monkeypatch.setenv("PODATLAS_OUTPUT_DIR", str(output_dir))
    monkeypatch.setenv("PODATLAS_TRANSCRIBE_BACKEND", "skip_audio")

    def _fake_fetch(show):
        if show.slug == "general-travel":
            return [
                RawEpisode(
                    id="gen-1",
                    guid="guid-gen-1",
                    show_slug=show.slug,
                    show_title=show.title,
                    category=show.category,
                    title="Small Valley Tour",
                    audio_url="https://example.com/gen-1.mp3",
                    duration_sec=1800,
                    published_at="2026-10-01",
                    description="",
                    transcript_url="https://example.com/gen-1.vtt",
                ),
                RawEpisode(
                    id="gen-2",
                    guid="guid-gen-2",
                    show_slug=show.slug,
                    show_title=show.title,
                    category=show.category,
                    title="Walking Guide to New Orleans",
                    audio_url="https://example.com/gen-2.mp3",
                    duration_sec=1800,
                    published_at="2026-10-02",
                    description="",
                    transcript_url="https://example.com/gen-2.vtt",
                ),
            ]
        return [
            RawEpisode(
                id=f"{show.slug}-ep1",
                guid=f"guid-{show.slug}-1",
                show_slug=show.slug,
                show_title=show.title,
                category=show.category,
                title=f"{show.title} Ep 1",
                audio_url=f"https://example.com/{show.slug}-1.mp3",
                duration_sec=1800,
                published_at="2026-10-01",
                description="",
                transcript_url=f"https://example.com/{show.slug}-1.vtt",
            )
        ]

    monkeypatch.setattr(cli, "fetch_rss_episodes", _fake_fetch)
    monkeypatch.setattr(
        cli,
        "fetch_transcript_if_available",
        lambda url: [TranscriptSegment(start=0.0, end=5.0, text="Sample.")],
    )

    # Run 1 (max_episodes=2): spends budget on priority shows before general-travel
    stats1 = cli.run_transcribe_pass(max_episodes=2)
    assert stats1["priorityEpisodesCached"] == 2
    slugs1 = sorted(ep.showSlug for ep in cli.load_cached_transcripts(cache_dir))
    assert slugs1 == ["destination-morocco-podcast", "history-of-rome"]

    # Run 2 (max_episodes=1): priority shows exhausted -> falls through to general-travel,
    # picking the New Orleans episode ahead of the generic valley episode
    stats2 = cli.run_transcribe_pass(max_episodes=1)
    assert stats2["cachedFromRss"] == 1
    assert stats2["priorityEpisodesCached"] == 1
    cached_ids = {ep.id for ep in cli.load_cached_transcripts(cache_dir)}
    assert "gen-2" in cached_ids
    assert "gen-1" not in cached_ids

