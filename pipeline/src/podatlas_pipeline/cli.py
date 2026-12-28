"""Command-line interface for running PodAtlas's two-pass extraction pipeline."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

from .config import PipelineSettings
from .export_static import (
    export_static_site_data,
    load_existing_cities,
    passes_new_city_publish_gate,
)
from .extract import LLMExtractor
from .geocode import (
    GeoCity,
    GeoNamesIndex,
    PlaceGeocoder,
    country_code_for_name,
    normalize_key,
    resolve_city,
)
from .models import (
    BookRecord,
    CachedEpisodeTranscript,
    CityData,
    EpisodeExtraction,
    EpisodeMention,
    EpisodeRecord,
    ExtractedCityRef,
    PlaceOrGearRecord,
    TranscriptSegment,
)
from .nps import NPSClient, ingest_nps_parks
from .open_datasets import (
    LOCATIONS_DATASET_URL,
    RECOMMENDATIONS_DATASET_URL,
    discover_from_locations,
    discover_from_podroll,
    discovered_feeds_to_dicts,
    export_discovered_csv,
    fetch_or_load_dataset,
    normalize_feed_url,
)
from .podcast_index import (
    check_show_feed,
    fetch_rss_episodes,
    fetch_transcript_if_available,
    is_skippable_episode,
    load_shows_csv,
    parse_content_encoded_to_segments,
)
from .transcribe import QuotaExhaustedError, WhisperTranscriber, build_transcriber
from .unesco import UnescoIndex
from .verify_books import OpenLibraryVerifier
from .wikidata_books import (
    WikidataBookClient,
    enrich_podcast_book_isbns,
    fill_cold_start_books as fill_cold_start_city_books,
    prune_wikidata_books,
    prune_wikidata_books_where_podcast_exists,
)


def _load_checkpoint_state(path: Path) -> tuple[set[str], int]:
    if not path.exists():
        return set(), 0
    data = json.loads(path.read_text(encoding="utf-8"))
    processed = set(data.get("processed_guids", []))
    raw_idx = data.get("round_robin_index", 0)
    try:
        rr_idx = max(0, int(raw_idx))
    except (TypeError, ValueError):
        rr_idx = 0
    return processed, rr_idx


def _save_checkpoint_state(path: Path, processed: set[str], round_robin_index: int = 0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "processed_guids": sorted(processed),
                "round_robin_index": max(0, int(round_robin_index)),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _load_checkpoint(path: Path) -> set[str]:
    processed, _ = _load_checkpoint_state(path)
    return processed


def _save_checkpoint(path: Path, processed: set[str]) -> None:
    _, existing_rr_idx = _load_checkpoint_state(path)
    _save_checkpoint_state(path, processed, round_robin_index=existing_rr_idx)


def _held_cities_path(cache_dir: Path) -> Path:
    return cache_dir / "held_cities.json"


def _load_held_cities(cache_dir: Path) -> dict[str, CityData]:
    path = _held_cities_path(cache_dir)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    held: dict[str, CityData] = {}
    for city_id, payload in raw.items():
        if not isinstance(payload, dict):
            continue
        try:
            city = CityData.model_validate(payload)
            held[city.id] = city
        except Exception:
            continue
    return held


def _save_held_cities(cache_dir: Path, held_cities: dict[str, CityData]) -> None:
    path = _held_cities_path(cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = {
        city_id: city.model_dump(mode="json")
        for city_id, city in sorted(held_cities.items())
    }
    path.write_text(json.dumps(serialized, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def apply_new_city_publish_gate(
    cities_by_id: dict[str, CityData],
    existing_city_ids: set[str],
) -> tuple[dict[str, CityData], dict[str, CityData]]:
    """Split cities into publishable and held-back candidates. Existing cities are never gated."""
    publishable: dict[str, CityData] = {}
    held: dict[str, CityData] = {}
    for city_id, city in cities_by_id.items():
        if city_id in existing_city_ids or passes_new_city_publish_gate(city):
            publishable[city_id] = city
        else:
            held[city_id] = city
    return publishable, held


def transcript_cache_path(cache_dir: Path, episode_id: str) -> Path:
    return cache_dir / "transcripts" / f"{episode_id}.json"


def save_cached_transcript(cache_dir: Path, item: CachedEpisodeTranscript) -> Path:
    path = transcript_cache_path(cache_dir, item.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(item.model_dump(mode="json"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_cached_transcripts(cache_dir: Path) -> list[CachedEpisodeTranscript]:
    transcripts_dir = cache_dir / "transcripts"
    if not transcripts_dir.exists():
        return []
    items: list[CachedEpisodeTranscript] = []
    for path in sorted(transcripts_dir.glob("*.json")):
        items.append(CachedEpisodeTranscript.model_validate_json(path.read_text(encoding="utf-8")))
    return items


def is_placeholder_episode(ep: EpisodeRecord) -> bool:
    """Return True if an episode is a hand-seeded placeholder (no playable audioUrl)."""
    return not (ep.audioUrl or "").strip()


def _remove_city_placeholders(city: CityData) -> int:
    """Remove hand-seeded placeholder episodes (empty audioUrl) and their seeded books/places."""
    placeholder_ids = {ep.id for ep in city.episodes if is_placeholder_episode(ep)}
    if not placeholder_ids:
        return 0
    city.episodes = [ep for ep in city.episodes if ep.id not in placeholder_ids]
    city.books = [b for b in city.books if b.episodeId not in placeholder_ids]
    city.placesAndGear = [p for p in city.placesAndGear if p.episodeId not in placeholder_ids]
    return len(placeholder_ids)


def merge_extraction_into_cities(
    cities_by_id: dict[str, CityData],
    cached_ep: CachedEpisodeTranscript,
    extraction: EpisodeExtraction,
    geonames: GeoNamesIndex,
    book_verifier: OpenLibraryVerifier | None = None,
    place_geocoder: PlaceGeocoder | None = None,
    unesco_index: UnescoIndex | None = None,
) -> int:
    """Idempotently merge one episode's extraction into cities_by_id. Returns cities updated."""
    if not extraction.isDestinationFocused or not extraction.primaryCities:
        return 0

    resolved: list[tuple[ExtractedCityRef, GeoCity]] = []
    seen_city_ids: set[str] = set()
    for city_ref in extraction.primaryCities:
        geo = resolve_city(
            geonames,
            city_ref.city,
            city_ref.country,
            episode_id=cached_ep.id,
            show_slug=cached_ep.showSlug,
        )
        if not geo or geo.id in seen_city_ids:
            continue
        seen_city_ids.add(geo.id)
        resolved.append((city_ref, geo))

    if not resolved:
        return 0

    # Process existing cities before candidates that would create a brand-new city page.
    resolved.sort(key=lambda pair: 0 if pair[1].id in cities_by_id else 1)

    # F27: never create a new city page for an episode that already sits on an existing city.
    episode_indexed_somewhere = any(
        any(existing.id == cached_ep.id for existing in existing_city.episodes)
        for existing_city in cities_by_id.values()
    )
    is_playable = bool((cached_ep.audioUrl or "").strip())

    updated = 0
    for city_ref, geo in resolved:
        city = cities_by_id.get(geo.id)
        if not city:
            if episode_indexed_somewhere:
                continue
            city = CityData(
                id=geo.id,
                name=geo.name,
                country=geo.country,
                lat=geo.lat,
                lon=geo.lon,
                primaryCategory=cached_ep.category,
                tagline=city_ref.tagline
                or f"Curated podcast episodes and recommendations for {geo.name}.",
            )
            cities_by_id[geo.id] = city

        # Idempotent dedupe: skip if this episode ID is already indexed for this city
        if any(existing.id == cached_ep.id for existing in city.episodes):
            episode_indexed_somewhere = True
            continue

        # Replace hand-seeded placeholders (and their seeded books/places) once a real playable episode lands
        if is_playable:
            _remove_city_placeholders(city)

        existing_book_keys = {
            (normalize_key(b.title), b.episodeId) for b in city.books
        }
        existing_place_keys = {
            (normalize_key(p.name), p.episodeId) for p in city.placesAndGear
        }

        mentions: list[EpisodeMention] = []
        for b in extraction.books:
            verified = book_verifier.verify(b.title, b.author) if book_verifier else None
            if book_verifier and not verified:
                continue
            final_title = verified.title if verified else b.title
            final_author = verified.author if verified else (b.author or "Unknown Author")
            final_isbn = verified.isbn if verified else None
            if verified and not final_isbn and verified.open_library_key and book_verifier:
                if hasattr(book_verifier, "resolve_isbn"):
                    final_isbn = book_verifier.resolve_isbn(verified.open_library_key)
            if verified and not final_isbn and verified.wikidata_id and book_verifier:
                fb = getattr(book_verifier, "fallback_verifier", None)
                if fb is not None and hasattr(fb, "fetch_isbn_for_wikidata_id"):
                    final_isbn = fb.fetch_isbn_for_wikidata_id(verified.wikidata_id)
            book_key = (normalize_key(final_title), cached_ep.id)
            if book_key in existing_book_keys:
                continue
            existing_book_keys.add(book_key)
            city.books.append(
                BookRecord(
                    title=final_title,
                    author=final_author,
                    isbn=final_isbn,
                    openLibraryKey=verified.open_library_key if verified else None,
                    wikidataId=verified.wikidata_id if verified else None,
                    episodeId=cached_ep.id,
                    show=cached_ep.showTitle,
                    timestampSec=b.timestampSec,
                    quote=b.quote,
                    endorsement=b.endorsement,
                    mentionedByShows=[cached_ep.showTitle],
                )
            )
            mentions.append(EpisodeMention(sec=b.timestampSec, type="book", label=final_title))

        for pl in extraction.placesAndGear:
            place_key = (normalize_key(pl.name), cached_ep.id)
            if place_key in existing_place_keys:
                continue
            existing_place_keys.add(place_key)
            coords: tuple[float, float] | None = None
            is_unesco = False
            unesco_id: str | None = None
            unesco_name: str | None = None
            if unesco_index is not None and pl.type == "Landmark":
                unesco_match = unesco_index.match(
                    pl.name,
                    geo.lat,
                    geo.lon,
                    country_code=geo.country_code,
                )
                if unesco_match is not None:
                    coords = (unesco_match.lat, unesco_match.lon)
                    is_unesco = True
                    unesco_id = unesco_match.unesco_id
                    unesco_name = unesco_match.name
            if coords is None and place_geocoder and pl.type in {"Landmark", "Food"}:
                if isinstance(place_geocoder, PlaceGeocoder):
                    coords = place_geocoder.geocode(
                        pl.name,
                        geo.name,
                        geo.country,
                        geo.lat,
                        geo.lon,
                        place_type=pl.type,
                    )
                else:
                    coords = place_geocoder.geocode(
                        pl.name,
                        geo.name,
                        geo.country,
                        geo.lat,
                        geo.lon,
                    )
            city.placesAndGear.append(
                PlaceOrGearRecord(
                    name=pl.name,
                    type=pl.type,
                    note=pl.note,
                    episodeId=cached_ep.id,
                    timestampSec=pl.timestampSec,
                    show=cached_ep.showTitle,
                    lat=coords[0] if coords else None,
                    lon=coords[1] if coords else None,
                    endorsement=pl.endorsement,
                    mentionedByShows=[cached_ep.showTitle],
                    isUnesco=is_unesco,
                    unescoId=unesco_id,
                    unescoName=unesco_name,
                )
            )
            m_type = "gear" if pl.type == "Gear" else "place"
            mentions.append(EpisodeMention(sec=pl.timestampSec, type=m_type, label=pl.name))

        city.episodes.append(
            EpisodeRecord(
                id=cached_ep.id,
                show=cached_ep.showTitle,
                title=cached_ep.title,
                category=cached_ep.category,
                audioUrl=cached_ep.audioUrl,
                durationSec=cached_ep.durationSec,
                publishedAt=cached_ep.publishedAt,
                summary=extraction.summary or cached_ep.description[:220],
                mentions=mentions,
            )
        )
        episode_indexed_somewhere = True
        updated += 1

    return updated


# Existing high-demand cities prioritized before creating brand-new city pages
PRIORITY_CITY_IDS: frozenset[str] = frozenset(
    {
        "rome-italy",
        "new-york-city-usa",
        "paris-france",
        "chicago-usa",
        "mexico-city-mexico",
        "new-orleans-usa",
    }
)

# Shows in shows.csv strongly associated with priority or placeholder cities
PRIORITY_CITY_SHOW_SLUGS: dict[str, tuple[str, ...]] = {
    "rome-italy": (
        "history-of-rome",
        "emperors-of-rome",
        "untold-italy",
        "only-a-bag-italy-travel",
    ),
    "new-york-city-usa": (
        "the-bowery-boys",
    ),
    "paris-france": (
        "the-earful-tower",
        "the-french-culture-podcast",
        "join-us-in-france",
    ),
    "chicago-usa": (
        "curious-city-wbez",
    ),
    "mexico-city-mexico": (
        "mexica-history-podcast",
    ),
    "new-orleans-usa": (
        "gravy",
        "the-southern-fork",
        "talking-blues-oral-history",
    ),
    "kyoto-japan": (
        "history-of-japan",
        "abroad-in-japan",
        "japan-station",
        "pure-life-japan-travel",
        "uncanny-japan",
        "read-japanese-literature",
    ),
    "istanbul-turkey": (
        "history-of-byzantium",
        "ottoman-history-podcast",
    ),
    "lisbon-portugal": (
        "portugal-chronicle-podcast",
    ),
    "cusco-peru": (
        "latin-american-history",
    ),
    "marrakech-morocco": (
        "destination-morocco-podcast",
    ),
}

# Normalized title/location/description keywords for matching episodes to priority/placeholder cities
PRIORITY_CITY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "rome-italy": ("rome", "roman"),
    "new-york-city-usa": ("new york", "nyc", "manhattan", "brooklyn", "bowery"),
    "paris-france": ("paris", "parisian"),
    "chicago-usa": ("chicago",),
    "mexico-city-mexico": ("mexico city", "tenochtitlan", "cdmx", "mexica"),
    "new-orleans-usa": ("new orleans", "nola"),
    "kyoto-japan": ("kyoto",),
    "edinburgh-scotland": ("edinburgh",),
    "istanbul-turkey": ("istanbul", "constantinople", "byzantium"),
    "lisbon-portugal": ("lisbon", "lisboa"),
    "reykjavik-iceland": ("reykjavik",),
    "cusco-peru": ("cusco", "cuzco"),
    "marrakech-morocco": ("marrakech", "marrakesh"),
}


def get_placeholder_city_ids(cities_by_id: dict[str, CityData]) -> set[str]:
    """Return city IDs that still contain at least one hand-seeded placeholder episode."""
    return {
        city_id
        for city_id, city in cities_by_id.items()
        if any(is_placeholder_episode(ep) for ep in city.episodes)
    }


def get_priority_city_ids(output_dir: Path | None) -> set[str]:
    """Return high-demand cities plus any existing cities that still have placeholder episodes."""
    priority = set(PRIORITY_CITY_IDS)
    if output_dir and output_dir.exists():
        priority |= get_placeholder_city_ids(load_existing_cities(output_dir))
    return priority


def get_priority_show_slugs(priority_city_ids: set[str]) -> set[str]:
    """Return show slugs tied to the active set of priority and placeholder cities."""
    slugs: set[str] = set()
    for city_id in priority_city_ids:
        slugs.update(PRIORITY_CITY_SHOW_SLUGS.get(city_id, ()))
    return slugs


def _episode_matches_priority_keywords(raw_ep, priority_city_ids: set[str]) -> bool:
    """Return True if an episode's title, location, or description mentions an active priority city."""
    if not priority_city_ids:
        return False
    text = f"{raw_ep.title} {raw_ep.subject_location or ''} {(raw_ep.description or '')[:400]}"
    haystack = f" {normalize_key(text)} "
    for city_id in priority_city_ids:
        for kw in PRIORITY_CITY_KEYWORDS.get(city_id, ()):
            if f" {kw} " in haystack:
                return True
    return False


_CITY_FOCUSED_AUDIO_KEYWORDS = (
    "cities",
    "city",
    "urbanist",
    "prague",
    "bowery",
    "three-castles",
    "melbourne",
    "paris",
    "rome",
    "byzantium",
    "istanbul",
    "dublin",
    "london",
    "tokyo",
    "kyoto",
)


def is_audio_transcription_candidate(
    raw_ep,
    *,
    priority_show_slugs: set[str] | None = None,
    priority_city_ids: set[str] | None = None,
) -> bool:
    """Return True if an audio-only episode is high-yield enough to spend Whisper minutes on.

    Free RSS <podcast:transcript> and <content:encoded> episodes are always ingested regardless
    of category; this filter only gates audio transcription so scarce free-tier Whisper minutes
    (e.g. Cloudflare's 10k Neurons/day) go toward destination-focused episodes.
    """
    if priority_show_slugs and raw_ep.show_slug in priority_show_slugs:
        return True
    if priority_city_ids and _episode_matches_priority_keywords(raw_ep, priority_city_ids):
        return True
    if (raw_ep.category or "").strip().lower() == "travel":
        return True
    if (raw_ep.subject_location or "").strip():
        return True
    show_text = f"{raw_ep.show_slug} {raw_ep.show_title}".lower()
    return any(kw in show_text for kw in _CITY_FOCUSED_AUDIO_KEYWORDS)


def run_transcribe_pass(
    max_episodes: int | None = None,
    max_audio_minutes: float | None = None,
    audio_destination_only: bool = True,
    max_consecutive_audio_errors_per_show: int = 2,
) -> dict[str, int]:
    """Pass 1: Fetch RSS feeds, skip trailers, check <podcast:transcript>, or run configured transcriber."""
    settings = PipelineSettings()
    shows = load_shows_csv(settings.shows_csv)
    checkpoint_path = settings.cache_dir / "last_processed.json"
    processed, saved_rr_index = _load_checkpoint_state(checkpoint_path)

    priority_city_ids = get_priority_city_ids(settings.output_dir)
    priority_show_slugs = get_priority_show_slugs(priority_city_ids)

    transcriber, audio_source = build_transcriber(settings, local_cls=WhisperTranscriber)
    print(f"[transcribe] Audio transcription backend: {audio_source}")

    start_rr_index = saved_rr_index % len(shows) if shows else 0
    next_rr_index = start_rr_index
    max_audio_sec = max_audio_minutes * 60.0 if max_audio_minutes is not None else None
    audio_sec_used = 0.0
    audio_quota_exhausted = False

    stats = {
        "cachedFromRss": 0,
        "cachedFromContentEncoded": 0,
        "transcribedWithWhisper": 0,
        "priorityEpisodesCached": 0,
        "audioMinutesTranscribed": 0,
        "skippedAlreadyCached": 0,
        "skippedFiltered": 0,
        "skippedAudioNoTranscriber": 0,
        "skippedAudioNonDestination": 0,
        "skippedAudioBudget": 0,
        "skippedAudioQuota": 0,
        "transcribeErrors": 0,
        "feedErrors": 0,
        "roundRobinStartIndex": start_rr_index,
        "roundRobinNextIndex": next_rr_index,
    }
    if not shows:
        _save_checkpoint_state(checkpoint_path, processed, round_robin_index=0)
        return stats

    newly_cached = 0
    fetched_episodes: dict[str, list] = {}
    cursors: dict[str, int] = {}
    exhausted: set[str] = set()
    ordered_indices = [(start_rr_index + offset) % len(shows) for offset in range(len(shows))]

    # Depth before breadth: spend daily budget on priority/placeholder-city shows first,
    # then fall through to the remaining shows once priority shows have no pending episodes.
    priority_indices = [i for i in ordered_indices if shows[i].slug in priority_show_slugs]
    general_indices = [i for i in ordered_indices if shows[i].slug not in priority_show_slugs]
    phases: list[tuple[bool, list[int]]] = []
    if priority_indices:
        phases.append((True, priority_indices))
    if general_indices:
        phases.append((False, general_indices))

    for is_priority_phase, phase_indices in phases:
        phase_slugs = {shows[i].slug for i in phase_indices}
        while len(exhausted & phase_slugs) < len(phase_slugs):
            if max_episodes is not None and newly_cached >= max_episodes:
                break

            for show_idx in phase_indices:
                if max_episodes is not None and newly_cached >= max_episodes:
                    break
                show = shows[show_idx]
                if show.slug in exhausted:
                    continue

                next_rr_index = (show_idx + 1) % len(shows)

                if show.slug not in fetched_episodes:
                    try:
                        raw_list = fetch_rss_episodes(show)
                    except Exception as exc:
                        print(f"[warn] Feed failed for {show.slug}: {exc}")
                        stats["feedErrors"] += 1
                        exhausted.add(show.slug)
                        continue
                    # Prefer episodes explicitly mentioning a priority or placeholder city
                    raw_list.sort(
                        key=lambda ep: 0 if _episode_matches_priority_keywords(ep, priority_city_ids) else 1
                    )
                    fetched_episodes[show.slug] = raw_list
                    cursors[show.slug] = 0

                raw_episodes = fetched_episodes[show.slug]
                idx = cursors[show.slug]
                cached_for_show = False
                consecutive_audio_errors = 0

                while idx < len(raw_episodes):
                    raw_ep = raw_episodes[idx]
                    idx += 1

                    if raw_ep.guid in processed or transcript_cache_path(settings.cache_dir, raw_ep.id).exists():
                        stats["skippedAlreadyCached"] += 1
                        continue

                    skip, _reason = is_skippable_episode(raw_ep, min_duration_sec=settings.min_duration_sec)
                    if skip:
                        stats["skippedFiltered"] += 1
                        processed.add(raw_ep.guid)
                        continue

                    segments = fetch_transcript_if_available(raw_ep.transcript_url)
                    source: str = "rss_tag"
                    if segments:
                        stats["cachedFromRss"] += 1
                    else:
                        segments = parse_content_encoded_to_segments(
                            raw_ep.content_encoded,
                            duration_sec=raw_ep.duration_sec,
                        )
                        if segments:
                            source = "content_encoded"
                            stats["cachedFromContentEncoded"] += 1
                        elif raw_ep.audio_url:
                            if transcriber is None:
                                stats["skippedAudioNoTranscriber"] += 1
                                continue
                            if audio_quota_exhausted:
                                stats["skippedAudioQuota"] += 1
                                continue
                            if audio_destination_only and not is_audio_transcription_candidate(
                                raw_ep,
                                priority_show_slugs=priority_show_slugs,
                                priority_city_ids=priority_city_ids,
                            ):
                                stats["skippedAudioNonDestination"] += 1
                                continue
                            # Conservative 45-min fallback if RSS omits <itunes:duration>
                            est_duration_sec = float(raw_ep.duration_sec) if raw_ep.duration_sec > 0 else 2700.0
                            if max_audio_sec is not None and (audio_sec_used + est_duration_sec) > max_audio_sec:
                                stats["skippedAudioBudget"] += 1
                                continue
                            try:
                                segments = transcriber.transcribe_audio_url(raw_ep.audio_url)
                            except Exception as exc:
                                print(f"[warn] Audio transcription failed for {raw_ep.show_slug} | {raw_ep.title[:60]}: {exc}")
                                stats["transcribeErrors"] += 1
                                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                                if isinstance(exc, QuotaExhaustedError) or status_code == 429:
                                    print(
                                        "[warn] Audio transcription quota exhausted (HTTP 429) — "
                                        "disabling Whisper for remainder of run."
                                    )
                                    audio_quota_exhausted = True
                                    break
                                consecutive_audio_errors += 1
                                if consecutive_audio_errors >= max_consecutive_audio_errors_per_show:
                                    print(
                                        f"[warn] Skipping remaining audio episodes for {show.slug} after "
                                        f"{consecutive_audio_errors} consecutive transcription errors."
                                    )
                                    break
                                continue
                            if not segments:
                                stats["transcribeErrors"] += 1
                                consecutive_audio_errors += 1
                                if consecutive_audio_errors >= max_consecutive_audio_errors_per_show:
                                    print(
                                        f"[warn] Skipping remaining audio episodes for {show.slug} after "
                                        f"{consecutive_audio_errors} consecutive empty transcriptions."
                                    )
                                    break
                                continue
                            consecutive_audio_errors = 0
                            actual_sec = max((seg.end for seg in segments), default=0.0)
                            audio_sec_used += actual_sec if actual_sec > 0 else est_duration_sec
                            source = audio_source
                            stats["transcribedWithWhisper"] += 1
                        else:
                            continue

                    save_cached_transcript(
                        settings.cache_dir,
                        CachedEpisodeTranscript(
                            id=raw_ep.id,
                            guid=raw_ep.guid,
                            showSlug=raw_ep.show_slug,
                            showTitle=raw_ep.show_title,
                            category=raw_ep.category,
                            title=raw_ep.title,
                            audioUrl=raw_ep.audio_url,
                            durationSec=raw_ep.duration_sec,
                            publishedAt=raw_ep.published_at,
                            description=raw_ep.description,
                            subjectLocation=raw_ep.subject_location,
                            transcriptSource=source,  # type: ignore[arg-type]
                            segments=segments,
                        ),
                    )
                    newly_cached += 1
                    if is_priority_phase or _episode_matches_priority_keywords(raw_ep, priority_city_ids):
                        stats["priorityEpisodesCached"] += 1
                    cached_for_show = True
                    break

                cursors[show.slug] = idx
                if idx >= len(raw_episodes) or not cached_for_show:
                    exhausted.add(show.slug)

    stats["audioMinutesTranscribed"] = round(audio_sec_used / 60.0)
    stats["roundRobinNextIndex"] = next_rr_index
    _save_checkpoint_state(checkpoint_path, processed, round_robin_index=next_rr_index)
    return stats


def run_extract_pass(
    max_episodes: int | None = None,
    verify_books: bool = True,
    geocode_places: bool = True,
    reprocess: bool = False,
    use_unesco: bool = True,
    use_wikidata: bool = True,
    fill_cold_start_books: bool = False,
    min_city_books: int = 3,
) -> dict[str, int]:
    """Pass 2: Run vLLM JSON extraction over cached transcripts, geocode, verify books, and export."""
    settings = PipelineSettings()
    checkpoint_path = settings.cache_dir / "last_processed.json"
    processed = _load_checkpoint(checkpoint_path)

    geonames = GeoNamesIndex.download_and_load(settings.cache_dir)
    unesco_index = UnescoIndex.download_and_load(settings.cache_dir) if use_unesco else None
    wikidata_client = (
        WikidataBookClient(cache_path=settings.cache_dir / "wikidata_books_cache.json")
        if use_wikidata
        else None
    )
    extractor = LLMExtractor(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        max_chars=settings.llm_max_chars,
        max_retries=settings.llm_max_retries,
        reasoning_effort=settings.llm_reasoning_effort,
        triage_model=settings.llm_triage_model,
        triage_reasoning_effort=settings.llm_triage_reasoning_effort,
        triage_intro_chars=settings.llm_triage_intro_chars,
    )
    book_verifier = (
        OpenLibraryVerifier(
            cache_path=settings.cache_dir / "open_library_cache.json",
            fallback_verifier=wikidata_client,
        )
        if verify_books
        else None
    )
    place_geocoder = (
        PlaceGeocoder(cache_path=settings.cache_dir / "place_geocode_cache.json")
        if geocode_places
        else None
    )
    cities_by_id = load_existing_cities(settings.output_dir)
    existing_city_ids = set(cities_by_id.keys())
    for held_id, held_city in _load_held_cities(settings.cache_dir).items():
        if held_id not in cities_by_id:
            cities_by_id[held_id] = held_city
    cached_items = load_cached_transcripts(settings.cache_dir)

    extracted_count = 0
    extract_errors = 0
    triage_skipped = 0
    for cached_ep in cached_items:
        if not reprocess and cached_ep.guid in processed:
            continue
        if max_episodes is not None and extracted_count >= max_episodes:
            break

        if settings.llm_triage_enabled:
            try:
                is_candidate = extractor.triage_episode(
                    cached_ep.showTitle,
                    cached_ep.title,
                    description=cached_ep.description,
                    subject_location=cached_ep.subjectLocation,
                    segments=cached_ep.segments,
                )
            except Exception as exc:
                print(
                    f"[warn] Triage failed for {cached_ep.showTitle} | {cached_ep.title[:60]} "
                    f"(falling through to full extract): {exc}"
                )
                is_candidate = True
            if not is_candidate:
                print(
                    f"[triage] {cached_ep.showTitle} | {cached_ep.title[:60]} -> "
                    "focused=False (skipped full transcript)"
                )
                triage_skipped += 1
                processed.add(cached_ep.guid)
                extracted_count += 1
                _save_checkpoint(checkpoint_path, processed)
                continue

        try:
            extraction = extractor.extract_episode(
                cached_ep.showTitle,
                cached_ep.title,
                cached_ep.segments,
                subject_location=cached_ep.subjectLocation,
            )
        except Exception as exc:
            print(f"[warn] Extraction failed for {cached_ep.showTitle} | {cached_ep.title[:60]}: {exc}")
            extract_errors += 1
            continue

        added_cities = merge_extraction_into_cities(
            cities_by_id=cities_by_id,
            cached_ep=cached_ep,
            extraction=extraction,
            geonames=geonames,
            book_verifier=book_verifier,
            place_geocoder=place_geocoder,
            unesco_index=unesco_index,
        )
        city_names = [c.city for c in extraction.primaryCities]
        print(
            f"[extract] {cached_ep.showTitle} | {cached_ep.title[:60]} -> "
            f"focused={extraction.isDestinationFocused} cities={city_names} "
            f"(matched={added_cities}, books={len(extraction.books)}, places={len(extraction.placesAndGear)})"
        )
        processed.add(cached_ep.guid)
        extracted_count += 1
        # Save checkpoint incrementally so disconnects never lose progress
        _save_checkpoint(checkpoint_path, processed)

    if extractor.usage.requests > 0:
        u = extractor.usage
        print(
            f"[usage] requests={u.requests} (triage={u.triage_requests}, extract={u.extract_requests}, "
            f"triage_skipped={triage_skipped}) prompt={u.prompt_tokens} cached={u.cached_tokens} "
            f"completion={u.completion_tokens} reasoning={u.reasoning_tokens} total={u.total_tokens}"
        )

    isbn_enriched = enrich_podcast_book_isbns(
        cities_by_id,
        book_verifier=book_verifier,
        wikidata_client=wikidata_client,
    )
    wikidata_pruned = prune_wikidata_books(cities_by_id)
    timestamp_repairs = repair_place_timestamps_from_transcripts(
        cities_by_id,
        cache_dir=settings.cache_dir,
    )

    publishable_cities, held_cities = apply_new_city_publish_gate(
        cities_by_id,
        existing_city_ids,
    )
    _save_held_cities(settings.cache_dir, held_cities)
    if held_cities:
        print(
            f"[gate] Held back {len(held_cities)} new city candidate(s) until they have >= 1 geocoded place "
            f"and all episodes playable with duration > 0: {sorted(held_cities.keys())}"
        )

    cold_start_added = 0
    if fill_cold_start_books and wikidata_client is not None:
        cold_start_added = fill_cold_start_city_books(
            publishable_cities,
            wikidata_client,
            geonames_index=geonames,
            min_books=min_city_books,
        )

    stats = export_static_site_data(
        list(publishable_cities.values()),
        output_dir=settings.output_dir,
        site_base_url=settings.site_base_url,
    )
    stats["episodesExtractedThisRun"] = extracted_count
    stats["triageSkipped"] = triage_skipped
    stats["extractErrors"] = extract_errors
    stats["llmRequests"] = extractor.usage.requests
    stats["llmTriageRequests"] = extractor.usage.triage_requests
    stats["llmExtractRequests"] = extractor.usage.extract_requests
    stats["llmPromptTokens"] = extractor.usage.prompt_tokens
    stats["llmCachedTokens"] = extractor.usage.cached_tokens
    stats["llmCompletionTokens"] = extractor.usage.completion_tokens
    stats["llmReasoningTokens"] = extractor.usage.reasoning_tokens
    stats["llmTotalTokens"] = extractor.usage.total_tokens
    stats["coldStartBooksAdded"] = cold_start_added
    stats["podcastBookIsbnsEnriched"] = isbn_enriched
    stats["wikidataBooksPruned"] = wikidata_pruned
    stats["placeTimestampsRepaired"] = len(timestamp_repairs)
    stats["heldBackNewCities"] = len(held_cities)
    return stats


def find_mention_timestamp_in_transcript(
    place_name: str,
    segments: list[TranscriptSegment],
) -> int:
    """Find the earliest segment with start > 0 mentioning place_name (or without parens). Returns 0 if not found."""
    full_norm = normalize_key(place_name)
    no_parens_norm = normalize_key(re.sub(r"\s*\([^)]*\)", " ", place_name))
    candidates: list[str] = []
    for cand in (full_norm, no_parens_norm):
        if cand and cand not in candidates:
            candidates.append(cand)
    if not candidates:
        return 0

    for seg in sorted(segments, key=lambda s: s.start):
        sec = int(seg.start)
        if seg.start <= 0 or sec <= 0:
            continue
        seg_norm = normalize_key(seg.text)
        if not seg_norm:
            continue
        padded = f" {seg_norm} "
        if any(f" {cand} " in padded for cand in candidates):
            return sec
    return 0


def repair_place_timestamps_from_transcripts(
    cities_by_id: dict[str, CityData],
    cache_dir: Path,
    *,
    dry_run: bool = False,
) -> list[dict[str, object]]:
    """Repair timestampSec == 0 on places/gear using cached episode transcripts, updating episode mentions too."""
    transcripts_cache: dict[str, CachedEpisodeTranscript | None] = {}
    repairs: list[dict[str, object]] = []

    for city in sorted(cities_by_id.values(), key=lambda c: c.id):
        episodes_by_id = {ep.id: ep for ep in city.episodes}
        for pl in city.placesAndGear:
            if pl.timestampSec != 0 or not pl.episodeId:
                continue

            if pl.episodeId not in transcripts_cache:
                tx_path = transcript_cache_path(cache_dir, pl.episodeId)
                if tx_path.exists():
                    try:
                        transcripts_cache[pl.episodeId] = CachedEpisodeTranscript.model_validate_json(
                            tx_path.read_text(encoding="utf-8")
                        )
                    except Exception:
                        transcripts_cache[pl.episodeId] = None
                else:
                    transcripts_cache[pl.episodeId] = None

            cached_tx = transcripts_cache[pl.episodeId]
            if cached_tx is None or not cached_tx.segments:
                continue

            found_sec = find_mention_timestamp_in_transcript(pl.name, cached_tx.segments)
            if found_sec <= 0:
                continue

            repairs.append(
                {
                    "cityId": city.id,
                    "name": pl.name,
                    "type": pl.type,
                    "episodeId": pl.episodeId,
                    "timestampSec": found_sec,
                }
            )
            if not dry_run:
                pl.timestampSec = found_sec
                ep = episodes_by_id.get(pl.episodeId)
                if ep is not None:
                    target_norm = normalize_key(pl.name)
                    for mention in ep.mentions:
                        if (
                            mention.sec == 0
                            and mention.type in {"place", "gear"}
                            and normalize_key(mention.label) == target_norm
                        ):
                            mention.sec = found_sec

    return repairs


def backfill_city_places(
    cities_by_id: dict[str, CityData],
    place_geocoder: PlaceGeocoder | None = None,
    unesco_index: UnescoIndex | None = None,
    *,
    limit: int | None = None,
    dry_run: bool = False,
) -> dict[str, object]:
    """Geocode ungeocoded Landmark/Food places without altering existing coordinates, gear, or metadata."""
    changes: list[dict[str, object]] = []
    uncached_lookups = 0
    skipped_due_to_limit = 0
    candidates_checked = 0

    for city in sorted(cities_by_id.values(), key=lambda c: c.id):
        country_code = country_code_for_name(city.country)
        for pl in city.placesAndGear:
            if pl.type == "Gear":
                continue
            if pl.lat is not None and pl.lon is not None:
                continue

            candidates_checked += 1

            if unesco_index is not None and pl.type == "Landmark":
                unesco_match = unesco_index.match(
                    pl.name,
                    city.lat,
                    city.lon,
                    country_code=country_code,
                )
                if unesco_match is not None:
                    changes.append(
                        {
                            "cityId": city.id,
                            "name": pl.name,
                            "type": pl.type,
                            "lat": unesco_match.lat,
                            "lon": unesco_match.lon,
                            "source": "unesco",
                        }
                    )
                    if not dry_run:
                        pl.lat = unesco_match.lat
                        pl.lon = unesco_match.lon
                        pl.isUnesco = True
                        pl.unescoId = unesco_match.unesco_id
                        pl.unescoName = unesco_match.name
                    continue

            if place_geocoder is None:
                continue

            if isinstance(place_geocoder, PlaceGeocoder):
                was_cached = place_geocoder.is_cached(
                    pl.name,
                    city.name,
                    city.country,
                    place_type=pl.type,
                )
            else:
                was_cached = place_geocoder.is_cached(pl.name, city.name, city.country)
            if not was_cached and limit is not None and uncached_lookups >= limit:
                skipped_due_to_limit += 1
                continue

            if isinstance(place_geocoder, PlaceGeocoder):
                coords = place_geocoder.geocode(
                    pl.name,
                    city.name,
                    city.country,
                    city.lat,
                    city.lon,
                    place_type=pl.type,
                )
            else:
                coords = place_geocoder.geocode(
                    pl.name,
                    city.name,
                    city.country,
                    city.lat,
                    city.lon,
                )
            if not was_cached:
                uncached_lookups += 1
            if coords is not None:
                changes.append(
                    {
                        "cityId": city.id,
                        "name": pl.name,
                        "type": pl.type,
                        "lat": coords[0],
                        "lon": coords[1],
                        "source": "nominatim",
                    }
                )
                if not dry_run:
                    pl.lat = coords[0]
                    pl.lon = coords[1]

    return {
        "candidatesChecked": candidates_checked,
        "uncachedLookups": uncached_lookups,
        "skippedDueToLimit": skipped_due_to_limit,
        "geocoded": changes,
    }


def run_backfill_places(
    limit: int | None = None,
    dry_run: bool = False,
    geocode_places: bool = True,
    repair_timestamps: bool = True,
    use_unesco: bool = True,
    output_dir: Path | None = None,
    cache_dir: Path | None = None,
) -> dict[str, object]:
    """Backfill missing place coordinates and repair zero timestamps on exported static city data."""
    settings = PipelineSettings()
    out_dir = output_dir or settings.output_dir
    c_dir = cache_dir or settings.cache_dir

    cities_by_id = load_existing_cities(out_dir)

    coord_changes: list[dict[str, object]] = []
    uncached_lookups = 0
    skipped_due_to_limit = 0
    candidates_checked = 0

    if geocode_places:
        unesco_index = UnescoIndex.download_and_load(c_dir) if use_unesco else None
        place_geocoder = PlaceGeocoder(cache_path=c_dir / "place_geocode_cache.json")
        geo_res = backfill_city_places(
            cities_by_id,
            place_geocoder=place_geocoder,
            unesco_index=unesco_index,
            limit=limit,
            dry_run=dry_run,
        )
        coord_changes = geo_res["geocoded"]  # type: ignore[assignment]
        uncached_lookups = int(geo_res["uncachedLookups"])  # type: ignore[arg-type]
        skipped_due_to_limit = int(geo_res["skippedDueToLimit"])  # type: ignore[arg-type]
        candidates_checked = int(geo_res["candidatesChecked"])  # type: ignore[arg-type]

    ts_repairs: list[dict[str, object]] = []
    if repair_timestamps:
        ts_repairs = repair_place_timestamps_from_transcripts(
            cities_by_id,
            cache_dir=c_dir,
            dry_run=dry_run,
        )

    if dry_run:
        for ch in coord_changes:
            print(
                f"[backfill][dry-run] coord {ch['cityId']} | {ch['name']} ({ch['type']}) -> "
                f"({ch['lat']}, {ch['lon']}) via {ch['source']}"
            )
        for rep in ts_repairs:
            print(
                f"[backfill][dry-run] timestamp {rep['cityId']} | {rep['name']} ({rep['episodeId']}) -> "
                f"{rep['timestampSec']}s"
            )
        return {
            "dryRun": True,
            "candidatesChecked": candidates_checked,
            "uncachedLookups": uncached_lookups,
            "skippedDueToLimit": skipped_due_to_limit,
            "coordinatesWouldUpdate": len(coord_changes),
            "timestampsWouldRepair": len(ts_repairs),
            "coordinateChanges": coord_changes,
            "timestampRepairs": ts_repairs,
        }

    export_stats: dict[str, int] = {}
    if coord_changes or ts_repairs:
        export_stats = export_static_site_data(
            list(cities_by_id.values()),
            output_dir=out_dir,
            site_base_url=settings.site_base_url,
        )

    return {
        "dryRun": False,
        "candidatesChecked": candidates_checked,
        "uncachedLookups": uncached_lookups,
        "skippedDueToLimit": skipped_due_to_limit,
        "coordinatesUpdated": len(coord_changes),
        "timestampsRepaired": len(ts_repairs),
        **export_stats,
    }


def run_check_feeds(max_workers: int = 8) -> list[dict[str, object]]:
    from concurrent.futures import ThreadPoolExecutor

    settings = PipelineSettings()
    shows = load_shows_csv(settings.shows_csv)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(check_show_feed, shows))


def run_discover_feeds(
    source: str = "all",
    country: str = "",
    query: str = "",
    limit: int = 25,
    write_csv: Path | None = None,
) -> dict[str, object]:
    """Discover new candidate feeds from Podcast Index public open datasets (no API key)."""
    settings = PipelineSettings()
    existing_shows = load_shows_csv(settings.shows_csv)
    existing_urls = {normalize_feed_url(s.rss_url) for s in existing_shows}
    datasets_dir = settings.cache_dir / "open_datasets"

    discovered = []
    if source in ("all", "locations"):
        loc_records = fetch_or_load_dataset(LOCATIONS_DATASET_URL, datasets_dir / "locations.json")
        discovered.extend(
            discover_from_locations(
                loc_records,
                existing_urls,
                country_filter=country,
                query=query,
                limit=limit,
            )
        )
    if source in ("all", "podroll") and not country:
        rec_records = fetch_or_load_dataset(
            RECOMMENDATIONS_DATASET_URL, datasets_dir / "recommendations.json"
        )
        # Avoid duplicates across locations and podroll
        seen_already = existing_urls | {normalize_feed_url(f.rssUrl) for f in discovered}
        podroll_hits = discover_from_podroll(
            rec_records,
            existing_shows,
            query=query,
            limit=limit,
        )
        discovered.extend([f for f in podroll_hits if normalize_feed_url(f.rssUrl) not in seen_already])

    discovered = discovered[:limit]
    exported_to: str | None = None
    if write_csv is not None:
        export_discovered_csv(discovered, write_csv)
        exported_to = str(write_csv)

    return {
        "discoveredCount": len(discovered),
        "exportedCsv": exported_to,
        "candidates": discovered_feeds_to_dicts(discovered),
    }


def run_ingest_nps(
    park_code: str | None = None,
    limit: int = 25,
) -> dict[str, object]:
    """Ingest official public-domain NPS parks, /audio tours, and /places into static site data."""
    settings = PipelineSettings()
    api_key = (settings.nps_api_key or os.environ.get("NPS_API_KEY", "")).strip()
    if not api_key:
        return {
            "skipped": True,
            "reason": "PODATLAS_NPS_API_KEY not set",
            "parksIngested": 0,
            "episodesAdded": 0,
            "placesAdded": 0,
        }

    existing_cities = load_existing_cities(settings.output_dir)
    before_cities = len(existing_cities)
    before_eps = sum(len(c.episodes) for c in existing_cities.values())
    before_places = sum(len(c.placesAndGear) for c in existing_cities.values())

    client = NPSClient(api_key=api_key, cache_dir=settings.cache_dir / "nps")
    merged = ingest_nps_parks(
        client,
        park_code=park_code,
        limit=limit,
        existing_cities=existing_cities,
    )
    export_stats = export_static_site_data(
        list(merged.values()),
        output_dir=settings.output_dir,
        site_base_url=settings.site_base_url,
    )
    after_eps = sum(len(c.episodes) for c in merged.values())
    after_places = sum(len(c.placesAndGear) for c in merged.values())
    return {
        "skipped": False,
        "parksIngested": max(0, len(merged) - before_cities),
        "episodesAdded": max(0, after_eps - before_eps),
        "placesAdded": max(0, after_places - before_places),
        **export_stats,
    }


def validate_output(output_dir: Path) -> dict[str, int]:
    cities = load_existing_cities(output_dir)
    return {
        "cities": len(cities),
        "episodes": sum(len(c.episodes) for c in cities.values()),
        "books": sum(len(c.books) for c in cities.values()),
        "placesAndGear": sum(len(c.placesAndGear) for c in cities.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="PodAtlas two-pass offline extraction pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p1 = sub.add_parser("transcribe", help="Pass 1: Fetch RSS / <podcast:transcript> / faster-whisper into cache")
    p1.add_argument("--max-episodes", type=int, default=None, help="Max new episodes to cache this run")
    p1.add_argument(
        "--max-audio-minutes",
        type=float,
        default=None,
        help="Max audio minutes to transcribe via hosted/local Whisper this run (e.g. 180 for Cloudflare free tier)",
    )

    p2 = sub.add_parser("extract", help="Pass 2: Run vLLM extraction over cached transcripts and export static JSON")
    p2.add_argument("--max-episodes", type=int, default=None, help="Max cached episodes to extract this run")
    p2.add_argument("--skip-book-verify", action="store_true", help="Skip Open Library API verification")
    p2.add_argument("--skip-place-geocode", action="store_true", help="Skip OSM Nominatim place geocoding")
    p2.add_argument("--skip-unesco", action="store_true", help="Skip UNESCO World Heritage landmark matching")
    p2.add_argument("--skip-wikidata", action="store_true", help="Skip Wikidata fallback book verification")
    p2.add_argument(
        "--fill-cold-start-books",
        action="store_true",
        help="Fill cold-start cities with Wikidata P840 books",
    )
    p2.add_argument(
        "--min-city-books",
        type=int,
        default=3,
        help="Minimum books per city before cold-start Wikidata filling triggers",
    )
    p2.add_argument("--reprocess", action="store_true", help="Re-run extraction over already processed transcripts")

    run_cmd = sub.add_parser("run", help="Run Pass 1 (transcribe) followed by Pass 2 (extract)")
    run_cmd.add_argument("--max-episodes", type=int, default=None)
    run_cmd.add_argument("--max-audio-minutes", type=float, default=None)
    run_cmd.add_argument("--skip-book-verify", action="store_true")
    run_cmd.add_argument("--skip-place-geocode", action="store_true")
    run_cmd.add_argument("--skip-unesco", action="store_true")
    run_cmd.add_argument("--skip-wikidata", action="store_true")
    run_cmd.add_argument("--fill-cold-start-books", action="store_true")
    run_cmd.add_argument("--min-city-books", type=int, default=3)

    sub.add_parser("check-feeds", help="CPU-only check of all RSS feeds in shows.csv")

    disc_cmd = sub.add_parser(
        "discover-feeds",
        help="Discover candidate feeds from Podcast Index public datasets (locations.json & recommendations.json)",
    )
    disc_cmd.add_argument("--source", choices=["all", "locations", "podroll"], default="all")
    disc_cmd.add_argument("--country", type=str, default="", help="Optional ISO-2 country code filter (e.g. JP, CO)")
    disc_cmd.add_argument("--query", type=str, default="", help="Optional keyword filter on title/locale")
    disc_cmd.add_argument("--limit", type=int, default=25, help="Max candidates to return")
    disc_cmd.add_argument("--write-csv", type=Path, default=None, help="Optional path to export candidates as CSV")

    nps_cmd = sub.add_parser(
        "ingest-nps",
        help="Ingest public-domain U.S. National Park Service /parks, /audio, and /places data",
    )
    nps_cmd.add_argument("--park-code", type=str, default=None, help="Optional NPS park code (e.g. yell, yose)")
    nps_cmd.add_argument("--limit", type=int, default=25, help="Max parks to ingest")

    backfill_cmd = sub.add_parser(
        "backfill-places",
        help="Backfill missing Landmark/Food coordinates and repair zero timestamps from cached transcripts",
    )
    backfill_cmd.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max uncached Nominatim lookups to perform in this run",
    )
    backfill_cmd.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned changes without writing files",
    )
    backfill_cmd.add_argument(
        "--skip-geocode",
        action="store_true",
        help="Skip Nominatim/UNESCO coordinate backfill",
    )
    backfill_cmd.add_argument(
        "--skip-timestamps",
        action="store_true",
        help="Skip repairing zero timestamps from cached transcripts",
    )
    backfill_cmd.add_argument(
        "--skip-unesco",
        action="store_true",
        help="Skip UNESCO World Heritage landmark matching",
    )
    backfill_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Optional override for static site output directory",
    )
    backfill_cmd.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional override for pipeline cache directory",
    )

    val_cmd = sub.add_parser("validate", help="Validate exported static JSON files")
    val_cmd.add_argument("--output-dir", type=Path, default=Path("../web/public"))

    args = parser.parse_args()
    if args.command == "transcribe":
        print(
            json.dumps(
                run_transcribe_pass(
                    max_episodes=args.max_episodes,
                    max_audio_minutes=args.max_audio_minutes,
                ),
                indent=2,
            )
        )
    elif args.command == "extract":
        print(
            json.dumps(
                run_extract_pass(
                    max_episodes=args.max_episodes,
                    verify_books=not args.skip_book_verify,
                    geocode_places=not args.skip_place_geocode,
                    reprocess=args.reprocess,
                    use_unesco=not args.skip_unesco,
                    use_wikidata=not args.skip_wikidata,
                    fill_cold_start_books=args.fill_cold_start_books,
                    min_city_books=args.min_city_books,
                ),
                indent=2,
            )
        )
    elif args.command == "run":
        t_stats = run_transcribe_pass(
            max_episodes=args.max_episodes,
            max_audio_minutes=args.max_audio_minutes,
        )
        e_stats = run_extract_pass(
            max_episodes=args.max_episodes,
            verify_books=not args.skip_book_verify,
            geocode_places=not args.skip_place_geocode,
            use_unesco=not args.skip_unesco,
            use_wikidata=not args.skip_wikidata,
            fill_cold_start_books=args.fill_cold_start_books,
            min_city_books=args.min_city_books,
        )
        print(json.dumps({"transcribe": t_stats, "extract": e_stats}, indent=2))
    elif args.command == "check-feeds":
        results = run_check_feeds()
        ok_count = sum(1 for r in results if r["ok"])
        free_tx = sum(int(r["withFreeTranscript"]) for r in results)  # type: ignore[arg-type]
        with_loc = sum(int(r["withSubjectLocation"]) for r in results)  # type: ignore[arg-type]
        with_content_encoded = sum(int(r.get("withContentEncoded", 0)) for r in results)  # type: ignore[arg-type]
        print(
            json.dumps(
                {
                    "feedsOk": ok_count,
                    "feedsTotal": len(results),
                    "freeTranscriptEpisodes": free_tx,
                    "subjectLocationEpisodes": with_loc,
                    "contentEncodedEpisodes": with_content_encoded,
                    "details": results,
                },
                indent=2,
            )
        )
    elif args.command == "discover-feeds":
        print(
            json.dumps(
                run_discover_feeds(
                    source=args.source,
                    country=args.country,
                    query=args.query,
                    limit=args.limit,
                    write_csv=args.write_csv,
                ),
                indent=2,
            )
        )
    elif args.command == "ingest-nps":
        print(
            json.dumps(
                run_ingest_nps(
                    park_code=args.park_code,
                    limit=args.limit,
                ),
                indent=2,
            )
        )
    elif args.command == "backfill-places":
        print(
            json.dumps(
                run_backfill_places(
                    limit=args.limit,
                    dry_run=args.dry_run,
                    geocode_places=not args.skip_geocode,
                    repair_timestamps=not args.skip_timestamps,
                    use_unesco=not args.skip_unesco,
                    output_dir=args.output_dir,
                    cache_dir=args.cache_dir,
                ),
                indent=2,
            )
        )
    elif args.command == "validate":
        print(json.dumps(validate_output(args.output_dir), indent=2))


if __name__ == "__main__":
    main()
