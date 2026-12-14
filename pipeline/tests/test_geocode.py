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

