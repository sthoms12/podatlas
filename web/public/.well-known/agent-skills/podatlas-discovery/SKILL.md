---
name: podatlas-discovery
description: Query PodAtlas public JSON, GeoJSON, RSS, KML, and Markdown endpoints for travel, history, food, and culture podcasts mapped by city, with timestamped book, restaurant, landmark, and gear mentions.
---
# PodAtlas Agent Discovery Skill

PodAtlas (`https://podatlas.app`) exposes read-only, keyless public data for every mapped city, country, and podcast show.

## Endpoints

- **Agent directory:** `GET https://podatlas.app/llms.txt` — complete Markdown list of all countries, cities, shows, RSS feeds, and KML maps.
- **All cities (GeoJSON):** `GET https://podatlas.app/cities.geojson` — coordinates, categories, episode/book/place counts for every city.
- **City detail (JSON):** `GET https://podatlas.app/data/{city-slug}.json` — full episode list with audio URLs and timestamps, ISBN-verified books with host quotes, and geocoded landmarks, restaurants, and gear.
- **Global search index (JSON):** `GET https://podatlas.app/search-index.json` — flat list of all cities, episodes, books, landmarks, food spots, and gear.
- **Playable city podcast RSS feed:** `GET https://podatlas.app/feeds/{city-slug}.xml`
- **Google My Maps KML export:** `GET https://podatlas.app/maps/{city-slug}.kml`

## Markdown Content Negotiation

Send `Accept: text/markdown` on `/`, `/city/{slug}`, `/country/{slug}`, or `/show/{slug}` to receive clean Markdown instead of HTML, along with an `x-markdown-tokens` response header.
