from pathlib import Path

from podatlas_pipeline.geocode import (
    CUSTOM_CITIES,
    GeoCity,
    GeoNamesIndex,
    resolve_city,
    slugify_city,
)


def test_slugify_city_handles_diacritics():
    assert slugify_city("Reykjavík", "Iceland") == "reykjavik-iceland"
    assert slugify_city("Mexico City", "Mexico") == "mexico-city-mexico"


def test_geonames_lookup_disambiguates_by_country_and_population():
    cities = [
        GeoCity("paris-france", "Paris", "France", "FR", 48.8566, 2.3522, 2138551),
        GeoCity("paris-usa", "Paris", "USA", "US", 33.6609, -95.5555, 25000),
        GeoCity("kyoto-japan", "Kyoto", "Japan", "JP", 35.0116, 135.7681, 1465000),
    ]
    idx = GeoNamesIndex(cities)

    assert idx.lookup("Paris").id == "paris-france"
    assert idx.lookup("Paris", "United States").id == "paris-usa"
    assert idx.lookup("Kyoto", "Japan").id == "kyoto-japan"
    assert idx.lookup("Atlantis") is None


def test_geonames_lookup_does_not_fallback_across_known_countries():
    idx = GeoNamesIndex(
        [
            GeoCity("clyde-australia", "Clyde", "Australia", "AU", -38.1333, 145.3333, 12000),
        ]
    )
    assert idx.lookup("Clyde", "New Zealand") is None
    assert idx.lookup("Clyde", "Australia").id == "clyde-australia"


def test_from_geonames_file(tmp_path: Path):
    sample = "\n".join(
        [
            "1857910\tKyoto\tKyoto\tKioto,Kyoto-shi\t35.02107\t135.75385\tP\tPPLA\tJP\t\t22\t\t\t\t1467785",
            "2267057\tLisbon\tLisbon\tLisboa,Lisbonne\t38.71667\t-9.13333\tP\tPPLC\tPT\t\t14\t\t\t\t517802",
        ]
    )
    txt = tmp_path / "cities5000.txt"
    txt.write_text(sample, encoding="utf-8")

    idx = GeoNamesIndex.from_geonames_file(txt)
    assert idx.lookup("Lisboa", "Portugal").id == "lisbon-portugal"
    assert idx.lookup("Kyoto").country == "Japan"
    # Custom small-town entries like Clyde, New Zealand are registered automatically
    clyde_nz = idx.lookup("Clyde", "New Zealand")
    assert clyde_nz is not None
    assert clyde_nz.id == "clyde-new-zealand"
    assert clyde_nz.country_code == "NZ"


def test_resolve_city_overrides_and_blocklist():
    idx = GeoNamesIndex(
        [
            GeoCity("new-york-city-usa", "New York City", "USA", "US", 40.7143, -74.006, 8804190),
            GeoCity("york-usa", "York", "USA", "US", 40.8681, -97.592, 8000),
            GeoCity("clyde-australia", "Clyde", "Australia", "AU", -38.1333, 145.3333, 12000),
            *CUSTOM_CITIES,
        ]
    )

    # F16: Penn Station Urbanist episode always resolves to NYC, never York, USA
    nyc = resolve_city(idx, "York", "USA", episode_id="the-ur-b2758f411e", show_slug="the-urbanist")
    assert nyc is not None
    assert nyc.id == "new-york-city-usa"

    # Blocked cities are never created by arbitrary episodes
    assert resolve_city(idx, "York", "USA", episode_id="some-other-ep") is None
    assert resolve_city(idx, "Clyde", "Australia", episode_id="some-other-ep") is None

    # F17: Digging up Central episode & show resolve Clyde to New Zealand
    clyde_ep = resolve_city(
        idx,
        "Clyde",
        "Australia",
        episode_id="diggin-a511d64f5b",
        show_slug="digging-up-central-otago",
    )
    assert clyde_ep is not None
    assert clyde_ep.id == "clyde-new-zealand"

    clyde_show = resolve_city(
        idx,
        "Clyde",
        "",
        episode_id="diggin-future-ep",
        show_slug="digging-up-central-otago",
    )
    assert clyde_show is not None
    assert clyde_show.id == "clyde-new-zealand"


def test_resolve_city_san_miguel_tenochtitlan_and_minor_namesake():
    mexico_city = GeoCity("mexico-city-mexico", "Mexico City", "Mexico", "MX", 19.4326, -99.1332, 12294193)
    san_miguel = GeoCity(
        "san-miguel-tenochtitlan-mexico",
        "San Miguel Tenochtitlán",
        "Mexico",
        "MX",
        19.7603,
        -99.9225,
        11000,
    )
    minor_village = GeoCity(
        "san-pedro-atlantis-mexico",
        "San Pedro Atlantis",
        "Mexico",
        "MX",
        19.8,
        -99.5,
        8500,
    )
    idx = GeoNamesIndex(
        [mexico_city, san_miguel, minor_village],
        aliases={
            "tenochtitlan": [san_miguel],
            "atlantis": [minor_village],
        },
    )

    # F26: mexica-2dfb9bfe8f always resolves to Mexico City, never San Miguel Tenochtitlán
    cdmx = resolve_city(
        idx,
        "San Miguel Tenochtitlán",
        "Mexico",
        episode_id="mexica-2dfb9bfe8f",
    )
    assert cdmx is not None
    assert cdmx.id == "mexico-city-mexico"

    # Any other episode referencing San Miguel Tenochtitlán is blocked
    assert resolve_city(idx, "San Miguel Tenochtitlán", "Mexico", episode_id="some-other-ep") is None

    # Historical Tenochtitlan resolves to Mexico City via canonical alias
    hist = resolve_city(idx, "Tenochtitlan", "Mexico", episode_id="future-aztec-ep")
    assert hist is not None
    assert hist.id == "mexico-city-mexico"

    # Generic minor namesake (small town matched only via alternate name) is rejected
    assert resolve_city(idx, "Atlantis", "Mexico", episode_id="some-other-ep") is None


def test_from_geonames_file_indexes_alternatenames_beyond_eight(tmp_path: Path):
    nyc_alts = ",".join(
        ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "New York", "NYC"]
    )
    sample = "\n".join(
        [
            f"5128581\tNew York City\tNew York City\t{nyc_alts}\t40.71427\t-74.00597\tP\tPPL\tUS\t\tNY\t\t\t\t8804190",
            "5082339\tYork\tYork\tNew York,York NE\t40.86807\t-97.59200\tP\tPPLA2\tUS\t\tNE\t\t\t\t8066",
        ]
    )
    txt = tmp_path / "cities5000.txt"
    txt.write_text(sample, encoding="utf-8")

    idx = GeoNamesIndex.from_geonames_file(txt)
    assert idx.lookup("New York", "United States").id == "new-york-city-usa"
    assert idx.lookup("New York").id == "new-york-city-usa"


def test_place_geocoder_fallback_variants_and_distance_guard(tmp_path: Path, monkeypatch):
    import httpx
    from podatlas_pipeline.geocode import PlaceGeocoder, build_place_geocode_queries

    class _FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    # Verify query variant generation covers leading "The ", parentheticals, city-only, NYC->"New York",
    # and ignores descriptive parentheticals like "(formerly Market/Albert Square)".
    la_queries = build_place_geocode_queries("The Musso & Frank Grill", "Los Angeles", "USA")
    assert la_queries[0] == "The Musso & Frank Grill, Los Angeles, USA"
    assert "Musso & Frank Grill, Los Angeles, USA" in la_queries
    assert "Musso & Frank Grill, Los Angeles" in la_queries

    nyc_queries = build_place_geocode_queries(
        "Borough Hall (Brooklyn City Hall)", "New York City", "USA"
    )
    assert "Borough Hall, New York City, USA" in nyc_queries
    assert "Brooklyn City Hall, New York City, USA" in nyc_queries
    assert "Borough Hall, New York" in nyc_queries

    desc_queries = build_place_geocode_queries(
        "King George Square (formerly Market/Albert Square)", "Brisbane", "Australia"
    )
    assert "King George Square, Brisbane, Australia" in desc_queries
    assert not any("formerly Market" in q for q in desc_queries[1:])

    seen_queries: list[str] = []

    def _mock_get(self, url, params=None, headers=None):
        q = (params or {}).get("q", "")
        seen_queries.append(q)
        if q == "Musso & Frank Grill, Los Angeles, USA":
            return _FakeResp([{"lat": "34.10176", "lon": "-118.33530"}])
        if q == "Quartieri Spagnoli, Naples, Italy":
            return _FakeResp([{"lat": "40.84210", "lon": "14.24650"}])
        if q.startswith("Far Away Place"):
            # > 60 km from LA (San Francisco) -> MUST be rejected
            return _FakeResp([{"lat": "37.77490", "lon": "-122.41940"}])
        if q.startswith("Sawa,"):
            # Unrelated Brooklyn restaurant when searching for Landmark "Sawa" (Rotterdam)
            return _FakeResp(
                [{"lat": "40.68044", "lon": "-73.97758", "category": "amenity", "type": "restaurant"}]
            )
        return _FakeResp([])

    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    geocoder = PlaceGeocoder(cache_path=tmp_path / "place_cache.json", rate_limit_sec=0.0)

    # Full query misses, leading-"The " stripped variant hits within 60 km
    coords = geocoder.geocode("The Musso & Frank Grill", "Los Angeles", "USA", 34.0522, -118.2437)
    assert coords == (34.10176, -118.3353)
    assert seen_queries[:2] == [
        "The Musso & Frank Grill, Los Angeles, USA",
        "Musso & Frank Grill, Los Angeles, USA",
    ]

    # Parenthetical alternate name hits within 60 km
    naples_coords = geocoder.geocode(
        "Spanish Quarter (Quartieri Spagnoli)", "Naples", "Italy", 40.8518, 14.2681
    )
    assert naples_coords == (40.8421, 14.2465)

    # Hit farther than 60 km is rejected
    far = geocoder.geocode("Far Away Place", "Los Angeles", "USA", 34.0522, -118.2437)
    assert far is None

    # Landmark lookup rejects unrelated homonymous restaurant amenity, while Food lookup allows it
    assert (
        geocoder.geocode("Sawa", "New York City", "USA", 40.7143, -74.006, place_type="Landmark")
        is None
    )
    assert geocoder.geocode("Sawa", "New York City", "USA", 40.7143, -74.006, place_type="Food") == (
        40.68044,
        -73.97758,
    )


def test_place_geocoder_ignores_legacy_null_cache(tmp_path: Path, monkeypatch):
    import json
    import httpx
    from podatlas_pipeline.geocode import PlaceGeocoder, normalize_key

    cache_path = tmp_path / "place_cache.json"
    legacy_key = normalize_key("The Musso & Frank Grill Los Angeles USA")
    cache_path.write_text(json.dumps({legacy_key: None}), encoding="utf-8")

    class _FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    calls: list[str] = []

    def _mock_get(self, url, params=None, headers=None):
        q = (params or {}).get("q", "")
        calls.append(q)
        if q == "Musso & Frank Grill, Los Angeles, USA":
            return _FakeResp([{"lat": "34.10176", "lon": "-118.33530"}])
        return _FakeResp([])

    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    geocoder = PlaceGeocoder(cache_path=cache_path, rate_limit_sec=0.0)
    assert not geocoder.is_cached("The Musso & Frank Grill", "Los Angeles", "USA")
    coords = geocoder.geocode("The Musso & Frank Grill", "Los Angeles", "USA", 34.0522, -118.2437)
    assert coords == (34.10176, -118.3353)
    assert len(calls) == 2

    # Second call uses v2 cache without hitting Nominatim
    coords2 = geocoder.geocode("The Musso & Frank Grill", "Los Angeles", "USA", 34.0522, -118.2437)
    assert coords2 == (34.10176, -118.3353)
    assert len(calls) == 2


def test_backfill_city_places_skips_gear_and_preserves_existing_coords(tmp_path: Path):
    from podatlas_pipeline.cli import backfill_city_places
    from podatlas_pipeline.models import CityData, PlaceOrGearRecord

    class _StubGeocoder:
        def __init__(self):
            self.queried: list[str] = []

        def is_cached(self, place_name: str, city_name: str, country: str) -> bool:
            return False

        def geocode(self, place_name: str, city_name: str, country: str, city_lat: float, city_lon: float):
            self.queried.append(place_name)
            if place_name == "The Musso & Frank Grill":
                return (34.10176, -118.3353)
            return None

    cities = {
        "los-angeles-usa": CityData(
            id="los-angeles-usa",
            name="Los Angeles",
            country="USA",
            lat=34.0522,
            lon=-118.2437,
            primaryCategory="Food",
            tagline="LA food tour.",
            placesAndGear=[
                PlaceOrGearRecord(
                    name="Hollywood",
                    type="Landmark",
                    note="Already pinned.",
                    episodeId="ep-1",
                    timestampSec=120,
                    show="Food Pod",
                    lat=34.098,
                    lon=-118.32952,
                ),
                PlaceOrGearRecord(
                    name="The Musso & Frank Grill",
                    type="Food",
                    note="Classic Hollywood grill.",
                    episodeId="ep-1",
                    timestampSec=1647,
                    show="Food Pod",
                    lat=None,
                    lon=None,
                ),
                PlaceOrGearRecord(
                    name="Packing Cubes",
                    type="Gear",
                    note="Lightweight travel organizer.",
                    episodeId="ep-1",
                    timestampSec=300,
                    show="Food Pod",
                    lat=None,
                    lon=None,
                ),
            ],
        )
    }

    stub = _StubGeocoder()
    res = backfill_city_places(cities, place_geocoder=stub)  # type: ignore[arg-type]

    # Gear and already-geocoded places are never sent to the geocoder
    assert stub.queried == ["The Musso & Frank Grill"]
    assert len(res["geocoded"]) == 1

    places = {p.name: p for p in cities["los-angeles-usa"].placesAndGear}
    # Existing coordinates untouched
    assert places["Hollywood"].lat == 34.098
    assert places["Hollywood"].lon == -118.32952
    # Missing place filled without altering metadata
    musso = places["The Musso & Frank Grill"]
    assert (musso.lat, musso.lon) == (34.10176, -118.3353)
    assert musso.note == "Classic Hollywood grill."
    assert musso.type == "Food"
    assert musso.episodeId == "ep-1"
    assert musso.timestampSec == 1647
    assert musso.show == "Food Pod"
    # Gear stays ungeocoded
    assert places["Packing Cubes"].lat is None
    assert places["Packing Cubes"].lon is None


