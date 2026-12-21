import json
from pathlib import Path

from podatlas_pipeline.export_static import export_static_site_data, load_existing_cities
from podatlas_pipeline.models import BookRecord, CityData, EpisodeMention, EpisodeRecord, PlaceOrGearRecord


def test_export_and_reload_static_site_data(tmp_path: Path):
    city = CityData(
        id="kyoto-japan",
        name="Kyoto",
        country="Japan",
        lat=35.01,
        lon=135.77,
        primaryCategory="History",
        tagline="Former imperial capital.",
        episodes=[
            EpisodeRecord(
                id="ky-1",
                show="History of Japan Podcast",
                title="Walking the Tokaido",
                category="History",
                audioUrl="https://example.com/ep1.mp3",
                durationSec=2880,
                publishedAt="2026-09-14",
                summary="Traces merchant life in Kyoto.",
                mentions=[EpisodeMention(sec=840, type="book", label="Kyoto: A Cultural History")],
            )
        ],
        books=[
            BookRecord(
                title="Kyoto: A Cultural History",
                author="John Dougill",
                isbn="9780195301380",
                episodeId="ky-1",
                show="History of Japan Podcast",
                timestampSec=840,
                quote="Best primer.",
            )
        ],
        placesAndGear=[
            PlaceOrGearRecord(
                name="Honen-in Temple",
                type="Landmark",
                note="Moss-covered gate.",
                episodeId="ky-1",
                timestampSec=1120,
            )
        ],
    )

    stats = export_static_site_data([city], output_dir=tmp_path, site_base_url="https://podatlas.example")
    assert stats["cities"] == 1
    assert stats["episodes"] == 1
    assert stats["books"] == 1
    assert stats["placesAndGear"] == 1

    geojson = json.loads((tmp_path / "cities.geojson").read_text(encoding="utf-8"))
    assert geojson["features"][0]["geometry"]["coordinates"] == [135.77, 35.01]
    assert geojson["features"][0]["properties"]["id"] == "kyoto-japan"

    search_index = json.loads((tmp_path / "search-index.json").read_text(encoding="utf-8"))
    assert len(search_index) == 4  # City + Episode + Book + Landmark

    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://podatlas.example/city/kyoto-japan" in sitemap
    assert "https://podatlas.example/history-podcasts" in sitemap
    assert "https://podatlas.example/travel-podcasts" in sitemap
    assert "https://podatlas.example/food-podcasts" in sitemap
    assert "https://podatlas.example/gear" in sitemap
    assert "<lastmod>2026-09-14</lastmod>" in sitemap

    reloaded = load_existing_cities(tmp_path)
    assert "kyoto-japan" in reloaded
    assert reloaded["kyoto-japan"].books[0].isbn == "9780195301380"

    rss_xml = (tmp_path / "feeds" / "kyoto-japan.xml").read_text(encoding="utf-8")
    assert '<rss version="2.0"' in rss_xml
    assert 'enclosure url="https://example.com/ep1.mp3"' in rss_xml
    assert "History of Japan Podcast — Walking the Tokaido" in rss_xml

    kml_xml = (tmp_path / "maps" / "kyoto-japan.kml").read_text(encoding="utf-8")
    assert '<kml xmlns="http://www.opengis.net/kml/2.2">' in kml_xml


def test_consensus_aggregation_and_kml_coordinates(tmp_path: Path):
    from podatlas_pipeline.export_static import apply_city_consensus, build_city_kml

    city = CityData(
        id="kyoto-japan",
        name="Kyoto",
        country="Japan",
        lat=35.0116,
        lon=135.7681,
        primaryCategory="History",
        tagline="Former imperial capital.",
        episodes=[
            EpisodeRecord(
                id="ep-1",
                show="Show A",
                title="Ep 1",
                category="History",
                durationSec=1800,
                publishedAt="2026-09-01",
                summary="Summary 1",
            ),
            EpisodeRecord(
                id="ep-2",
                show="Show B",
                title="Ep 2",
                category="Travel",
                durationSec=2000,
                publishedAt="2026-09-02",
                summary="Summary 2",
            ),
        ],
        books=[
            BookRecord(
                title="Casual Mention Book",
                author="Someone",
                episodeId="ep-1",
                show="Show A",
                timestampSec=100,
                endorsement="casual_mention",
            ),
            BookRecord(
                title="Kyoto: A Cultural History",
                author="John Dougill",
                isbn="9780195301380",
                episodeId="ep-1",
                show="Show A",
                timestampSec=200,
                quote="Great primer.",
                endorsement="casual_mention",
            ),
            BookRecord(
                title="Kyoto: A Cultural History",
                author="John Dougill",
                isbn="9780195301380",
                episodeId="ep-2",
                show="Show B",
                timestampSec=300,
                quote="Must read.",
                endorsement="strong_rec",
            ),
        ],
        placesAndGear=[
            PlaceOrGearRecord(
                name="Honen-in Temple",
                type="Landmark",
                note="Quiet temple.",
                episodeId="ep-1",
                timestampSec=400,
                show="Show A",
                lat=35.0221,
                lon=135.7973,
            ),
            PlaceOrGearRecord(
                name="Honen-in Temple",
                type="Landmark",
                note="Mossy gate.",
                episodeId="ep-2",
                timestampSec=500,
                show="Show B",
            ),
            PlaceOrGearRecord(
                name="Travel Backpack",
                type="Gear",
                note="Fits lockers.",
                episodeId="ep-2",
                timestampSec=600,
                show="Show B",
            ),
        ],
    )

    merged = apply_city_consensus(city)
    assert len(merged.books) == 2
    assert merged.books[0].title == "Kyoto: A Cultural History"
    assert merged.books[0].uniqueShowCount == 2
    assert merged.books[0].mentionCount == 2
    assert merged.books[0].endorsement == "strong_rec"
    assert set(merged.books[0].mentionedByShows) == {"Show A", "Show B"}

    assert len(merged.placesAndGear) == 2
    assert merged.placesAndGear[0].name == "Honen-in Temple"
    assert merged.placesAndGear[0].uniqueShowCount == 2
    assert merged.placesAndGear[0].lat == 35.0221
    assert merged.placesAndGear[0].lon == 135.7973

    kml = build_city_kml(merged)
    assert "<coordinates>135.7973,35.0221,0</coordinates>" in kml
    assert "Recommended by 2 shows." in kml
    assert "Travel Backpack" not in kml


def test_new_city_publish_gate_and_held_cities(tmp_path: Path):
    from podatlas_pipeline.cli import (
        _load_held_cities,
        _save_held_cities,
        apply_new_city_publish_gate,
    )
    from podatlas_pipeline.export_static import passes_new_city_publish_gate

    existing_thin = CityData(
        id="los-angeles-usa",
        name="Los Angeles",
        country="USA",
        lat=34.05,
        lon=-118.24,
        primaryCategory="Travel",
        tagline="Existing thin city.",
        episodes=[
            EpisodeRecord(
                id="la-1",
                show="Show A",
                title="LA Ep",
                category="Travel",
                audioUrl="",
                durationSec=0,
                publishedAt="2026-12-01",
                summary="Thin.",
            )
        ],
        placesAndGear=[],
    )
    new_no_place = CityData(
        id="florence-new",
        name="Florence",
        country="Italy",
        lat=43.77,
        lon=11.25,
        primaryCategory="History",
        tagline="No geocoded place yet.",
        episodes=[
            EpisodeRecord(
                id="fl-1",
                show="Show B",
                title="Florence Ep",
                category="History",
                audioUrl="https://example.com/fl.mp3",
                durationSec=1800,
                publishedAt="2026-12-20",
                summary="Good episode, no coords yet.",
            )
        ],
        placesAndGear=[
            PlaceOrGearRecord(
                name="Duomo",
                type="Landmark",
                note="No coords",
                episodeId="fl-1",
                timestampSec=100,
            )
        ],
    )
    new_zero_dur = CityData(
        id="zero-dur-new",
        name="ZeroDur",
        country="Jordan",
        lat=30.32,
        lon=35.44,
        primaryCategory="History",
        tagline="Zero duration.",
        episodes=[
            EpisodeRecord(
                id="zd-1",
                show="Show C",
                title="Zero Dur Ep",
                category="History",
                audioUrl="https://example.com/zd.mp3",
                durationSec=0,
                publishedAt="2026-12-20",
                summary="Bad duration.",
            )
        ],
        placesAndGear=[
            PlaceOrGearRecord(
                name="Petra",
                type="Landmark",
                note="Rose city",
                episodeId="zd-1",
                timestampSec=100,
                lat=30.3285,
                lon=35.4444,
            )
        ],
    )
    new_valid = CityData(
        id="valid-new",
        name="Valid City",
        country="Spain",
        lat=40.41,
        lon=-3.70,
        primaryCategory="Travel",
        tagline="Ready to publish.",
        episodes=[
            EpisodeRecord(
                id="va-1",
                show="Show D",
                title="Valid Ep",
                category="Travel",
                audioUrl="https://example.com/va.mp3",
                durationSec=1800,
                publishedAt="2026-12-20",
                summary="Complete.",
            )
        ],
        placesAndGear=[
            PlaceOrGearRecord(
                name="Prado Museum",
                type="Landmark",
                note="Great art",
                episodeId="va-1",
                timestampSec=200,
                lat=40.4138,
                lon=-3.6921,
            )
        ],
    )

    assert not passes_new_city_publish_gate(new_no_place)
    assert not passes_new_city_publish_gate(new_zero_dur)
    assert passes_new_city_publish_gate(new_valid)

    cities = {
        c.id: c for c in [existing_thin, new_no_place, new_zero_dur, new_valid]
    }
    publishable, held = apply_new_city_publish_gate(cities, existing_city_ids={"los-angeles-usa"})
    assert set(publishable.keys()) == {"los-angeles-usa", "valid-new"}
    assert set(held.keys()) == {"florence-new", "zero-dur-new"}

    # Persist held cities and reload on next run; once geocoded place arrives, it publishes
    _save_held_cities(tmp_path, held)
    reloaded = _load_held_cities(tmp_path)
    assert set(reloaded.keys()) == {"florence-new", "zero-dur-new"}
    reloaded["florence-new"].placesAndGear[0].lat = 43.7731
    reloaded["florence-new"].placesAndGear[0].lon = 11.2560
    publishable2, held2 = apply_new_city_publish_gate(reloaded, existing_city_ids=set())
    assert set(publishable2.keys()) == {"florence-new"}
    assert set(held2.keys()) == {"zero-dur-new"}

    # Exported output excludes held cities completely
    out_dir = tmp_path / "public"
    export_static_site_data(list(publishable.values()), output_dir=out_dir, site_base_url="https://podatlas.app")
    assert (out_dir / "data" / "los-angeles-usa.json").exists()
    assert (out_dir / "data" / "valid-new.json").exists()
    assert not (out_dir / "data" / "florence-new.json").exists()
    assert not (out_dir / "data" / "zero-dur-new.json").exists()
    sitemap = (out_dir / "sitemap.xml").read_text(encoding="utf-8")
    assert "florence-new" not in sitemap
    assert "zero-dur-new" not in sitemap
    assert "valid-new" in sitemap
