"""Static JSON/GeoJSON/RSS/KML/search-index/sitemap exporter for Cloudflare Pages."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

from .geocode import normalize_key
from .models import (
    BookRecord,
    Category,
    CitiesGeoJSON,
    CityData,
    CityFeatureProperties,
    CityGeoJSONFeature,
    GeoJSONPoint,
    PlaceOrGearRecord,
    SearchIndexItem,
)


def _format_mmss(seconds: int) -> str:
    mm, ss = divmod(max(0, int(seconds)), 60)
    return f"{mm:02d}:{ss:02d}"


def _format_rss_pubdate(iso_date: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_date.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return format_datetime(dt)
    except Exception:
        return format_datetime(datetime(2026, 1, 1, tzinfo=timezone.utc))


def compute_primary_category(city: CityData) -> tuple[Category, list[Category]]:
    if not city.episodes:
        return city.primaryCategory, [city.primaryCategory]
    counts = Counter(ep.category for ep in city.episodes)
    ordered = [cat for cat, _ in counts.most_common()]
    return ordered[0], ordered


def passes_new_city_publish_gate(city: CityData) -> bool:
    """Return True only if a brand-new city has >= 1 geocoded place and all episodes are playable with duration > 0."""
    has_geocoded_place = any(
        p.type != "Gear"
        and p.lat is not None
        and p.lon is not None
        and -90.0 <= p.lat <= 90.0
        and -180.0 <= p.lon <= 180.0
        for p in city.placesAndGear
    )
    if not has_geocoded_place:
        return False
    if not city.episodes:
        return False
    return all(
        ep.durationSec > 0 and bool((ep.audioUrl or "").strip())
        for ep in city.episodes
    )


def apply_city_consensus(city: CityData) -> CityData:
    """Deduplicate books & places within a city, compute cross-show consensus, and sort by signal."""
    episode_shows = {ep.id: ep.show for ep in city.episodes}

    # --- Books consensus (cross-identifier grouping across OL key, ISBN, Wikidata ID, title+author) ---
    n_books = len(city.books)
    parent = list(range(n_books))

    def _find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def _union(a: int, b: int) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[rb] = ra

    seen_book_ids: dict[str, int] = {}
    for idx, book in enumerate(city.books):
        ident_keys: list[str] = []
        if book.openLibraryKey and book.openLibraryKey.strip():
            ident_keys.append(f"ol:{book.openLibraryKey.strip().lower()}")
        if book.isbn and book.isbn.replace("-", "").strip():
            ident_keys.append(f"isbn:{book.isbn.replace('-', '').strip().lower()}")
        if book.wikidataId and book.wikidataId.strip():
            ident_keys.append(f"wd:{book.wikidataId.strip().upper()}")
        ta_key = f"ta:{normalize_key(book.title)}|{normalize_key(book.author)}"
        ident_keys.append(ta_key)

        for ik in ident_keys:
            if ik in seen_book_ids:
                _union(seen_book_ids[ik], idx)
            else:
                seen_book_ids[ik] = idx

    grouped_books: dict[int, list[BookRecord]] = {}
    for idx, book in enumerate(city.books):
        grouped_books.setdefault(_find(idx), []).append(book)

    merged_books: list[BookRecord] = []
    for group in grouped_books.values():
        podcast_books = [b for b in group if b.source == "podcast"]
        if podcast_books:
            lead = max(
                podcast_books,
                key=lambda b: (
                    1 if b.endorsement == "strong_rec" else 0,
                    1 if b.isbn else 0,
                    len(b.quote),
                ),
            )
            shows: list[str] = []
            for item in podcast_books:
                for s in item.mentionedByShows or ([item.show] if item.show else []):
                    if s and s not in shows:
                        shows.append(s)
            total_mentions = sum(max(1, item.mentionCount) for item in podcast_books)
            unique_shows = max(len(shows), max(item.uniqueShowCount for item in podcast_books), 1)
            endorsement = (
                "strong_rec"
                if any(item.endorsement == "strong_rec" for item in podcast_books)
                else "casual_mention"
            )
            source = "podcast"
        else:
            lead = max(
                group,
                key=lambda b: (
                    1 if b.isbn else 0,
                    1 if b.openLibraryKey else 0,
                    len(b.quote),
                ),
            )
            shows = []
            total_mentions = 1
            unique_shows = 1
            endorsement = lead.endorsement
            source = "wikidata"

        isbn = lead.isbn or next((b.isbn for b in group if b.isbn), None)
        ol_key = lead.openLibraryKey or next((b.openLibraryKey for b in group if b.openLibraryKey), None)
        wikidata_id = lead.wikidataId or next((b.wikidataId for b in group if b.wikidataId), None)
        merged_books.append(
            lead.model_copy(
                update={
                    "isbn": isbn,
                    "openLibraryKey": ol_key,
                    "wikidataId": wikidata_id,
                    "source": source,
                    "endorsement": endorsement,
                    "mentionCount": total_mentions,
                    "uniqueShowCount": unique_shows,
                    "mentionedByShows": shows,
                }
            )
        )

    merged_books.sort(
        key=lambda b: (
            0 if b.source == "podcast" else 1,
            -b.uniqueShowCount,
            0 if b.endorsement == "strong_rec" else 1,
            -b.mentionCount,
            b.title.lower(),
        )
    )

    # --- Places & Gear consensus ---
    place_groups: dict[str, list[PlaceOrGearRecord]] = {}
    for place in city.placesAndGear:
        key = f"{place.type}|{normalize_key(place.name)}"
        place_groups.setdefault(key, []).append(place)

    merged_places: list[PlaceOrGearRecord] = []
    for group in place_groups.values():
        lead = max(
            group,
            key=lambda p: (
                1 if p.endorsement == "strong_rec" else 0,
                1 if (p.isUnesco and p.lat is not None and p.lon is not None) else 0,
                1 if (p.lat is not None and p.lon is not None) else 0,
                len(p.note),
            ),
        )
        shows: list[str] = []
        for item in group:
            inferred_show = item.show or episode_shows.get(item.episodeId, "")
            for s in item.mentionedByShows or ([inferred_show] if inferred_show else []):
                if s and s not in shows:
                    shows.append(s)
        total_mentions = sum(max(1, item.mentionCount) for item in group)
        unique_shows = max(len(shows), max(item.uniqueShowCount for item in group), 1)
        endorsement = (
            "strong_rec"
            if any(item.endorsement == "strong_rec" for item in group)
            else "casual_mention"
        )
        is_unesco = any(p.isUnesco for p in group)
        unesco_id = next(
            (p.unescoId for p in group if p.isUnesco and p.unescoId),
            None,
        ) or next((p.unescoId for p in group if p.unescoId), None)
        unesco_name = next(
            (p.unescoName for p in group if p.isUnesco and p.unescoName),
            None,
        ) or next((p.unescoName for p in group if p.unescoName), None)

        unesco_with_coords = next(
            (p for p in group if p.isUnesco and p.lat is not None and p.lon is not None),
            None,
        )
        if unesco_with_coords is not None:
            lat = unesco_with_coords.lat
            lon = unesco_with_coords.lon
        else:
            lat = lead.lat if lead.lat is not None else next((p.lat for p in group if p.lat is not None), None)
            lon = lead.lon if lead.lon is not None else next((p.lon for p in group if p.lon is not None), None)

        lead_show = lead.show or episode_shows.get(lead.episodeId, "")
        merged_places.append(
            lead.model_copy(
                update={
                    "show": lead_show,
                    "lat": lat,
                    "lon": lon,
                    "endorsement": endorsement,
                    "mentionCount": total_mentions,
                    "uniqueShowCount": unique_shows,
                    "mentionedByShows": shows,
                    "isUnesco": is_unesco,
                    "unescoId": unesco_id,
                    "unescoName": unesco_name,
                }
            )
        )

    merged_places.sort(
        key=lambda p: (
            -p.uniqueShowCount,
            0 if p.endorsement == "strong_rec" else 1,
            -p.mentionCount,
            p.name.lower(),
        )
    )

    return city.model_copy(update={"books": merged_books, "placesAndGear": merged_places})


def build_cities_geojson(cities: list[CityData]) -> CitiesGeoJSON:
    features: list[CityGeoJSONFeature] = []
    for city in sorted(cities, key=lambda c: (-len(c.episodes), c.name)):
        primary_cat, all_cats = compute_primary_category(city)
        features.append(
            CityGeoJSONFeature(
                geometry=GeoJSONPoint(coordinates=(city.lon, city.lat)),
                properties=CityFeatureProperties(
                    id=city.id,
                    name=city.name,
                    country=city.country,
                    primaryCategory=primary_cat,
                    categories=all_cats,
                    episodeCount=len(city.episodes),
                    bookCount=len(city.books),
                    placeCount=len(city.placesAndGear),
                ),
            )
        )
    return CitiesGeoJSON(features=features)


def build_search_index(cities: list[CityData]) -> list[SearchIndexItem]:
    items: list[SearchIndexItem] = []
    for city in cities:
        items.append(
            SearchIndexItem(
                kind="City",
                title=f"{city.name}, {city.country}",
                subtitle=f"{len(city.episodes)} episodes · {len(city.books)} books · {len(city.placesAndGear)} places",
                cityId=city.id,
                tab="episodes",
            )
        )
        for ep in city.episodes:
            items.append(
                SearchIndexItem(
                    kind="Episode",
                    title=ep.title,
                    subtitle=f"{ep.show} · {city.name}",
                    cityId=city.id,
                    tab="episodes",
                    episodeId=ep.id,
                )
            )
        for book in city.books:
            if book.source == "wikidata":
                items.append(
                    SearchIndexItem(
                        kind="Book",
                        title=book.title,
                        subtitle=f"Set in {city.name} · {book.author}",
                        cityId=city.id,
                        tab="books",
                        episodeId=None,
                        timestampSec=None,
                    )
                )
            else:
                consensus_prefix = (
                    f"{book.uniqueShowCount} shows · " if book.uniqueShowCount >= 2 else ""
                )
                items.append(
                    SearchIndexItem(
                        kind="Book",
                        title=book.title,
                        subtitle=f"{consensus_prefix}{book.author} · {city.name}",
                        cityId=city.id,
                        tab="books",
                        episodeId=book.episodeId or None,
                        timestampSec=book.timestampSec if book.episodeId else None,
                    )
                )
        for place in city.placesAndGear:
            items.append(
                SearchIndexItem(
                    kind=place.type,
                    title=place.name,
                    subtitle=f"{city.name} · {place.note[:64]}",
                    cityId=city.id,
                    tab="places",
                    episodeId=place.episodeId or None,
                    timestampSec=place.timestampSec if place.episodeId else None,
                )
            )
    return items


def build_city_rss_xml(city: CityData, site_base_url: str) -> str:
    """Build a playable Podcast RSS 2.0 + iTunes playlist feed for a single city."""
    clean_base = site_base_url.rstrip("/")
    city_url = f"{clean_base}/city/{city.id}"
    feed_url = f"{clean_base}/feeds/{city.id}.xml"

    item_blocks: list[str] = []
    for ep in city.episodes:
        mention_lines = [
            f"• [{_format_mmss(m.sec)}] {m.label} ({m.type})" for m in ep.mentions
        ]
        desc_parts = [f"{ep.show}: {ep.summary}"]
        if mention_lines:
            desc_parts.append("Mentioned:\n" + "\n".join(mention_lines))
        description = "\n\n".join(desc_parts)

        enclosure_line = (
            f'      <enclosure url="{escape(ep.audioUrl)}" length="0" type="audio/mpeg" />'
            if ep.audioUrl
            else ""
        )
        lines = [
            "    <item>",
            f"      <title>{escape(ep.show)} — {escape(ep.title)}</title>",
            f"      <guid isPermaLink=\"false\">podatlas:{escape(city.id)}:{escape(ep.id)}</guid>",
            f"      <link>{escape(city_url)}</link>",
            f"      <pubDate>{escape(_format_rss_pubdate(ep.publishedAt))}</pubDate>",
            f"      <description>{escape(description)}</description>",
            f"      <itunes:author>{escape(ep.show)}</itunes:author>",
            f"      <itunes:duration>{int(ep.durationSec)}</itunes:duration>",
            f"      <itunes:summary>{escape(ep.summary)}</itunes:summary>",
        ]
        if enclosure_line:
            lines.append(enclosure_line)
        lines.append("    </item>")
        item_blocks.append("\n".join(lines))

    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">',
            "  <channel>",
            f"    <title>PodAtlas: {escape(city.name)}, {escape(city.country)} Podcast Playlist</title>",
            f"    <link>{escape(city_url)}</link>",
            f'    <atom:link href="{escape(feed_url)}" rel="self" type="application/rss+xml" />',
            f"    <description>{escape(city.tagline)}</description>",
            "    <language>en-us</language>",
            "    <itunes:author>PodAtlas</itunes:author>",
            f"    <itunes:summary>{escape(city.tagline)}</itunes:summary>",
            *item_blocks,
            "  </channel>",
            "</rss>",
            "",
        ]
    )


def build_city_kml(city: CityData) -> str:
    """Build a Google My Maps / Organic Maps KML pin file for geocoded landmarks & food spots."""
    placemarks: list[str] = []
    for item in city.placesAndGear:
        if item.type == "Gear" or item.lat is None or item.lon is None:
            continue
        unesco_tag = "[UNESCO World Heritage] " if item.isUnesco else ""
        consensus_note = (
            f"Recommended by {item.uniqueShowCount} shows. "
            if item.uniqueShowCount >= 2
            else ""
        )
        if item.episodeId and item.show:
            show_note = f" ({item.show} @ {_format_mmss(item.timestampSec)})"
        elif item.episodeId:
            show_note = f" (@ {_format_mmss(item.timestampSec)})"
        elif item.show:
            show_note = f" ({item.show})"
        else:
            show_note = ""
        desc = f"[{item.type}] {unesco_tag}{consensus_note}{item.note}{show_note}"
        placemarks.append(
            "\n".join(
                [
                    "    <Placemark>",
                    f"      <name>{escape(item.name)}</name>",
                    f"      <description>{escape(desc)}</description>",
                    "      <Point>",
                    f"        <coordinates>{item.lon},{item.lat},0</coordinates>",
                    "      </Point>",
                    "    </Placemark>",
                ]
            )
        )

    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<kml xmlns="http://www.opengis.net/kml/2.2">',
            "  <Document>",
            f"    <name>PodAtlas Pins — {escape(city.name)}, {escape(city.country)}</name>",
            f"    <description>{escape(city.tagline)}</description>",
            *placemarks,
            "  </Document>",
            "</kml>",
            "",
        ]
    )


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.lower())
    ascii_only = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    ascii_only = ascii_only.replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")


def _latest_iso_date(dates: list[str], fallback: str) -> str:
    best = ""
    for raw in dates:
        if not raw:
            continue
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", raw.strip())
        if m and m.group(1) > best:
            best = m.group(1)
    return best or fallback


def build_sitemap_xml(cities: list[CityData], base_url: str) -> str:
    clean_base = base_url.rstrip("/")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    all_ep_dates = [ep.publishedAt for c in cities for ep in c.episodes]
    site_lastmod = _latest_iso_date(all_ep_dates, today)

    def _cat_lastmod(category: str) -> str:
        return _latest_iso_date(
            [ep.publishedAt for c in cities for ep in c.episodes if ep.category == category],
            site_lastmod,
        )

    urls = [
        f"  <url><loc>{escape(clean_base)}/</loc><lastmod>{site_lastmod}</lastmod><priority>1.0</priority></url>",
        f"  <url><loc>{escape(clean_base)}/history-podcasts</loc><lastmod>{_cat_lastmod('History')}</lastmod><priority>0.9</priority></url>",
        f"  <url><loc>{escape(clean_base)}/travel-podcasts</loc><lastmod>{_cat_lastmod('Travel')}</lastmod><priority>0.9</priority></url>",
        f"  <url><loc>{escape(clean_base)}/food-podcasts</loc><lastmod>{_cat_lastmod('Food')}</lastmod><priority>0.9</priority></url>",
        f"  <url><loc>{escape(clean_base)}/books</loc><lastmod>{site_lastmod}</lastmod><priority>0.9</priority></url>",
        f"  <url><loc>{escape(clean_base)}/road-trip-podcasts</loc><lastmod>{site_lastmod}</lastmod><priority>0.9</priority></url>",
        f"  <url><loc>{escape(clean_base)}/gear</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/compare</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/compare/city-podcast-apps</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/compare/travel-podcast-apps</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/compare/history-podcast-apps</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/compare/food-podcast-apps</loc><lastmod>{site_lastmod}</lastmod><priority>0.8</priority></url>",
        f"  <url><loc>{escape(clean_base)}/changelog</loc><lastmod>{site_lastmod}</lastmod><priority>0.6</priority></url>",
    ]

    country_dates: dict[str, list[str]] = {}
    for c in cities:
        slug = _slugify(c.country)
        if not slug:
            continue
        country_dates.setdefault(slug, []).extend(ep.publishedAt for ep in c.episodes)
    for slug in sorted(country_dates):
        lm = _latest_iso_date(country_dates[slug], site_lastmod)
        urls.append(
            f"  <url><loc>{escape(clean_base)}/country/{escape(slug)}</loc><lastmod>{lm}</lastmod><priority>0.9</priority></url>"
        )

    for city in sorted(cities, key=lambda c: c.id):
        lm = _latest_iso_date([ep.publishedAt for ep in city.episodes], site_lastmod)
        urls.append(
            f"  <url><loc>{escape(clean_base)}/city/{escape(city.id)}</loc><lastmod>{lm}</lastmod><priority>0.8</priority></url>"
        )

    show_dates: dict[str, list[str]] = {}
    for c in cities:
        for ep in c.episodes:
            slug = _slugify(ep.show)
            if not slug:
                continue
            show_dates.setdefault(slug, []).append(ep.publishedAt)
    for slug in sorted(show_dates):
        lm = _latest_iso_date(show_dates[slug], site_lastmod)
        urls.append(
            f"  <url><loc>{escape(clean_base)}/show/{escape(slug)}</loc><lastmod>{lm}</lastmod><priority>0.7</priority></url>"
        )

    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *urls,
            "</urlset>",
            "",
        ]
    )


def _update_changelog_if_changed(
    output_dir: Path,
    prev_geojson: dict | None,
    normalized_cities: list[CityData],
) -> None:
    """Append a signal-only data entry to changelog.json when new cities or content are added."""
    if not prev_geojson:
        return
    prev_features = prev_geojson.get("features") or []
    prev_city_ids = {f.get("properties", {}).get("id") for f in prev_features}
    prev_eps = sum(int(f.get("properties", {}).get("episodeCount") or 0) for f in prev_features)
    prev_books = sum(int(f.get("properties", {}).get("bookCount") or 0) for f in prev_features)
    prev_places = sum(int(f.get("properties", {}).get("placeCount") or 0) for f in prev_features)

    new_cities = [c for c in normalized_cities if c.id not in prev_city_ids]
    added_eps = sum(len(c.episodes) for c in normalized_cities) - prev_eps
    added_books = sum(len(c.books) for c in normalized_cities) - prev_books
    added_places = sum(len(c.placesAndGear) for c in normalized_cities) - prev_places

    if not new_cities and added_eps <= 0 and added_books <= 0 and added_places <= 0:
        return

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if new_cities:
        names = ", ".join(f"{c.name}, {c.country}" for c in new_cities[:3])
        if len(new_cities) > 3:
            names += f" +{len(new_cities) - 3} more"
        title = f"Added {names}"
    else:
        title = "Daily Podcast & Mention Refresh"

    parts: list[str] = []
    if new_cities:
        parts.append(f"{len(new_cities)} new {'city' if len(new_cities) == 1 else 'cities'}")
    if added_eps > 0:
        parts.append(f"{added_eps} new {'episode' if added_eps == 1 else 'episodes'}")
    if added_books > 0:
        parts.append(f"{added_books} {'book' if added_books == 1 else 'books'}")
    if added_places > 0:
        parts.append(f"{added_places} {'place/gear item' if added_places == 1 else 'places & gear'}")
    summary = f"Automated pipeline refresh added {', '.join(parts)} to PodAtlas."

    links = [{"label": f"{c.name}, {c.country}", "href": f"/city/{c.id}"} for c in new_cities[:6]]
    entry = {
        "date": today,
        "kind": "data",
        "title": title,
        "summary": summary,
        "links": links,
    }

    changelog_path = output_dir / "changelog.json"
    existing: list[dict] = []
    if changelog_path.exists():
        try:
            loaded = json.loads(changelog_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = loaded
        except Exception:
            existing = []

    updated = [entry, *existing][:60]
    changelog_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def export_static_site_data(
    cities: list[CityData],
    output_dir: Path,
    site_base_url: str = "https://podatlas.app",
) -> dict[str, int]:
    """Write cities.geojson, data/{city}.json, feeds/{city}.xml, maps/{city}.kml, search-index.json, and sitemap.xml."""
    output_dir.mkdir(parents=True, exist_ok=True)
    data_dir = output_dir / "data"
    feeds_dir = output_dir / "feeds"
    maps_dir = output_dir / "maps"
    data_dir.mkdir(parents=True, exist_ok=True)
    feeds_dir.mkdir(parents=True, exist_ok=True)
    maps_dir.mkdir(parents=True, exist_ok=True)

    prev_geojson: dict | None = None
    geojson_path = output_dir / "cities.geojson"
    if geojson_path.exists():
        try:
            prev_geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
        except Exception:
            prev_geojson = None

    normalized_cities = [apply_city_consensus(city) for city in cities]

    geojson = build_cities_geojson(normalized_cities)
    geojson_path.write_text(
        json.dumps(geojson.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    geocoded_places = 0
    for city in normalized_cities:
        (data_dir / f"{city.id}.json").write_text(
            json.dumps(city.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (feeds_dir / f"{city.id}.xml").write_text(
            build_city_rss_xml(city, site_base_url),
            encoding="utf-8",
        )
        (maps_dir / f"{city.id}.kml").write_text(
            build_city_kml(city),
            encoding="utf-8",
        )
        geocoded_places += sum(
            1 for p in city.placesAndGear if p.type != "Gear" and p.lat is not None and p.lon is not None
        )

    search_items = build_search_index(normalized_cities)
    (output_dir / "search-index.json").write_text(
        json.dumps([item.model_dump(mode="json", exclude_none=True) for item in search_items], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    sitemap = build_sitemap_xml(normalized_cities, site_base_url)
    (output_dir / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    _update_changelog_if_changed(output_dir, prev_geojson, normalized_cities)

    return {
        "cities": len(normalized_cities),
        "episodes": sum(len(c.episodes) for c in normalized_cities),
        "books": sum(len(c.books) for c in normalized_cities),
        "placesAndGear": sum(len(c.placesAndGear) for c in normalized_cities),
        "geocodedPlaces": geocoded_places,
        "rssFeeds": len(normalized_cities),
        "kmlMaps": len(normalized_cities),
        "searchEntries": len(search_items),
    }


def load_existing_cities(output_dir: Path) -> dict[str, CityData]:
    """Load existing /data/*.json files so incremental runs append cleanly."""
    data_dir = output_dir / "data"
    if not data_dir.exists():
        return {}
    loaded: dict[str, CityData] = {}
    for file_path in sorted(data_dir.glob("*.json")):
        city = CityData.model_validate_json(file_path.read_text(encoding="utf-8"))
        loaded[city.id] = city
    return loaded
