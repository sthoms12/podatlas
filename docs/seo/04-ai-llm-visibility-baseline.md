# Job 4: AI / LLM Visibility Baseline & `llms.txt` Implementation

- **Executed:** 2026-11-29 UTC
- **Tools Used:**
  1. `dataforseo.x.ai-optimization-llm-mentions-top-mentioned-domains-live` (`platform: "chat_gpt"`, `location_code: 2840`, `language_code: "en"`, `links_scope: "sources"`, target `"travel podcasts"` with `partial_match`, `limit: 50`) — `call_id: de16a5b84d5d4e7f80582381e3a4f732`, cost `$0.150` (`150,000 micro-USD`)
  2. `dataforseo.x.ai-optimization-llm-mentions-top-mentioned-brands-lite-live` (exact tool requested; same parameters) — `call_id: 2294df2292a34ad7a7905a1c2a3aef52`, cost `$0.150` (`150,000 micro-USD`)
- **Total Cost:** `$0.300` (`300,000 micro-USD`)
- **Structured Data Source:** `docs/seo/data/llm-mentions.json`
- **Code Deliverables:** `web/src/pages/llms.txt.ts` + `web/src/__tests__/llms.test.ts` → compiles to `web/dist/llms.txt` (`https://podatlas.app/llms.txt`)

---

## 1. Executive Summary

Querying ChatGPT's US/English mention corpus for `"travel podcasts"` (`partial_match`, question + answer scope) surfaced **121 total cited source domains** (top 50 returned) and **169 mentioned brand/entity clusters** (top 50 returned):

1. **`podatlas.app` is not yet cited** (0 mentions — expected for a newly launched site indexed minutes before this audit).
2. **Who ChatGPT actually cites for travel podcast & destination queries:**
   - **Official destination / heritage authorities**: `turismo.buenosaires.gob.ar` (8 mentions), `www.argentina.travel` (7), `buenosaires.gob.ar` (4), `ich.unesco.org` (3).
   - **Editorial travel & culture guides**: `www.lonelyplanet.com` (6 mentions, 184 AI search volume), `www.roughguides.com` (3), `www.timeout.com` (3), `www.travelandleisure.com` (3), `www.cntraveller.com` (2), `www.nationalgeographic.com` (2).
   - **Podcast directories & curated lists**: `podcasts.apple.com` (4 mentions, 109 AI vol), `podcast.feedspot.com` (3, 88 AI vol), `destinationunlocked.com` (3, 96 AI vol), `medialist.com` (2, 77 AI vol), plus `goodpods.com`, `open.spotify.com`, and `www.reddit.com` appearing in search-result backing domains.
3. **Why PodAtlas has a differentiated AI-citation angle:** In the `brands` dataset, ChatGPT heavily links **named landmarks & UNESCO heritage sites** (`Iguazú Falls`, `Machu Picchu`, `El Ateneo Grand Splendid`, `Teatro Colón`) alongside **podcast show archetypes** (`Travel podcast hosted by Rick Steves`, `Travel and unusual destinations podcast`). PodAtlas is uniquely structured as a **machine-readable graph connecting podcasts ↔ UNESCO/city landmarks ↔ books** — and now exposes that entire graph cleanly at `/llms.txt`.

---

## 2. Top 20 Cited Domains in ChatGPT (`travel podcasts`, US/EN)

| Rank | Cited Source Domain | Mentions | AI Search Volume | Category |
|---:|---|---:|---:|---|
| 1 | `turismo.buenosaires.gob.ar` | 8 | 162 | Official Tourism Board |
| 2 | `www.argentina.travel` | 7 | 154 | Official Tourism Board |
| 3 | `www.lonelyplanet.com` | 6 | 184 | Travel Guide Publisher |
| 4 | `podcasts.apple.com` | 4 | 109 | Podcast Directory |
| 5 | `buenosaires.gob.ar` | 4 | 77 | Official City Portal |
| 6 | `destinationunlocked.com` | 3 | 96 | Travel Podcast / Blog |
| 7 | `podcast.feedspot.com` | 3 | 88 | Podcast Directory / Listicle |
| 8 | `www.roughguides.com` | 3 | 87 | Travel Guide Publisher |
| 9 | `www.timeout.com` | 3 | 81 | City Culture Guide |
| 10 | `ich.unesco.org` | 3 | 60 | UNESCO Heritage Authority |
| 11 | `www.travelandleisure.com` | 3 | 39 | Travel Magazine |
| 12 | `www.architecturaldigest.com` | 2 | 94 | Architecture / Culture |
| 13 | `www.cntraveller.com` | 2 | 94 | Travel Magazine |
| 14 | `www.nationalgeographic.com` | 2 | 92 | Travel / History Publisher |
| 15 | `medialist.com` | 2 | 77 | Podcast / Media Directory |
| 16 | `www.myjewishlearning.com` | 2 | 59 | Cultural Reference |
| 17 | `www.tripadvisor.com` | 2 | 52 | Travel Aggregator |
| 18 | `artsandculture.google.com` | 2 | 47 | Cultural Archive |
| 19 | `www.rtings.com` | 2 | 44 | Audio / Travel Gear Reviews |
| 20 | `www.soundguys.com` | 2 | 44 | Audio / Travel Gear Reviews |

*(Full 50 domains and 50 brand entities are preserved in `docs/seo/data/llm-mentions.json`.)*

---

## 3. Top Mentioned Entities / Brands in ChatGPT (`top-mentioned-brands-lite-live`)

Notable entities surfaced in `top_mentioned_brands.items` (169 total, top 50 returned):
- **Destinations & Landmarks:** `Argentina` (5 mentions, 99 AI vol), `Iguazú Falls` (4, 87), `Perito Moreno Glacier` (3, 74), `El Ateneo Grand Splendid` (3, 63), `Recoleta Cemetery` (3, 63), `Teatro Colón` (3, 63), `Machu Picchu` (2, 90), `Salar de Uyuni` (2, 90).
- **Podcast Entities:** `Travel and unusual destinations podcast` (2 mentions, 77 AI vol), `Travel podcast hosted by Rick Steves` (2 mentions, 77 AI vol) — note that PodAtlas already indexes both *Travel with Rick Steves* and *Rick Steves Audio Europe* as well as `Cusco, Peru` (Machu Picchu gateway).
- **Search-result backing directories (from `search_results_domain`):** `goodpods.com`, `www.mypodcastdata.com`, `www.millionpodcasts.com`, `medialist.com`, `www.reddit.com`.

---

## 4. `llms.txt` Implementation on `podatlas.app`

To make PodAtlas directly discoverable and citable by LLM crawlers (OpenAI `OAI-SearchBot`/`ChatGPT-User`, Anthropic `ClaudeBot`, PerplexityBot) without manual drift as the daily GitHub Actions pipeline adds new cities:

- **Implemented at:** `web/src/pages/llms.txt.ts` (static-built Astro 5 `APIRoute`, mirroring `web/src/pages/sitemap.xml.ts`).
- **Build output:** Compiles automatically to `web/dist/llms.txt` (`https://podatlas.app/llms.txt`) on `astro build`, served with HTTP `200` and `Content-Type: text/plain; charset=utf-8`.
- **Dynamic synchronization:** Imports `loadAllCitiesSync`, `loadAllCountriesSync`, and `loadAllShowsSync` from `../lib/staticData`, so every new city JSON committed by `.github/workflows/pipeline.yml` automatically appears in `/llms.txt`.
- **`llmstxt.org` structure:**
  - `# PodAtlas` + concise blockquote description + live aggregate index counts.
  - `## Core Pages` (`/`, `/sitemap.xml`, `/cities.geojson`, `/search-index.json`).
  - `## Country Audio & Reading Guides` (all 10 `/country/{slug}` URLs with episode, book, place, and city counts).
  - `## City Podcast Maps & Guides` (all 10 `/city/{id}` URLs with taglines, counts, and direct RSS `/feeds/{id}.xml` + KML `/maps/{id}.kml` links).
  - `## Indexed Podcast Shows` (all 18 `/show/{slug}` URLs with categories, cities covered, and episode/book counts).
  - `## Optional` (machine-readable `/data/{id}.json` structured endpoints for every city).
- **Unit Test Coverage:** `web/src/__tests__/llms.test.ts` verifies status 200, `text/plain; charset=utf-8` header, `llmstxt.org` headings, custom `site` trailing-slash normalization, and presence of all 10 countries, 10 cities (including RSS, KML, and JSON links), and 18 shows.

---

## 5. Next Steps to Win LLM Citations

1. **Deploy `llms.txt` to Cloudflare Pages** (push `web/src/pages/llms.txt.ts` to `main`) and confirm `https://podatlas.app/llms.txt` returns `HTTP 200`.
2. **Add explicit UNESCO & landmark entity cross-links** (already partially supported via `isUnesco` / `unescoName` in `CityData`) so LLM retrieval sees authoritative entity triples (`City ↔ Landmark ↔ Podcast Episode ↔ Book`).
3. **Seed South America / Machu Picchu & India** — `Machu Picchu` and `Argentina` / `Buenos Aires` show strong ChatGPT AI search volume in travel podcast queries, and PodAtlas already has `cusco-peru` as a beachhead.
4. **Re-run this baseline in 60–90 days** after Google indexing + `llms.txt` deployment to track `podatlas.app` citation growth.
