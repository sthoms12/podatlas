# Job 3: Competitor Ranked-Keywords & Content Gap Analysis

- **Executed:** 2026-11-29 UTC
- **Competitors Audited:** `strongsenseofplace.com`, `amateurtraveler.com`, `booksinpods.com`
- **Tool Used:** `dataforseo.google.domain.ranked_keywords` (`location_code: 2840`, `language_code: "en"`, `limit: 150`, `order_by: ["ranked_serp_element.serp_item.etv,desc"]`)
  - *Provider fallback note:* `seranking.google.domain.ranked_keywords` returned HTTP `503 provider_capacity_unavailable` (`$0` charged; call IDs `56bdc18cd74d47909df1730d9690b24b`, `31d27f75efb74344ab71d32f5132e522`, `c64114a72b8f48c1b4314723cdf8285e`). Immediately executed via `treg`'s recommended sibling `dataforseo.google.domain.ranked_keywords` (3 calls).
- **Total Cost:** `$0.072` (`72,000 micro-USD`: `$0.030` + `$0.030` + `$0.012`)
- **Structured Data Source:** `docs/seo/data/competitor-keywords.json`

---

## 1. Domain Footprint Summary (US Google Organic)

| Domain | Total Ranked Keywords | Top-3 Rankings | Top-10 Rankings | Pos 11–20 | Est. Monthly Organic Traffic (ETV) | Est. Paid Value | Returned Sample | `call_id` | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **`amateurtraveler.com`** | **19,723** | 1,032 | 4,018 | 4,013 | **94,471** | `$92,155` | 150 | `a59f4aa92732420884d3cf783251d9fd` | `$0.030` |
| **`strongsenseofplace.com`** | **1,670** | 54 | 238 | 348 | **2,431** | `$3,042` | 150 | `1da9000d93884e278d4673bcdeed957b` | `$0.030` |
| **`booksinpods.com`** | **0** | 0 | 0 | 0 | **0** | `$0` | 0 | `3e0601890613465c86af0a7b33a565a8` | `$0.012` |

### Strategic Headline
- **`booksinpods.com` has 0 ranked US keywords** in DataForSEO Labs — proving that the direct *"books mentioned on podcasts"* aggregator space has **no entrenched SEO incumbent**.
- **`strongsenseofplace.com`** (travel + books + podcast) wins **2,431 monthly ETV** almost entirely through **dedicated `/books/*` entity pages** (38 of its top 150 traffic keywords) and **literary landmark / bookshop guides** (55 of its top 150 keywords are book/reading/bookshop queries) — NOT via generic podcast episode pages (only 3 of its top 150 keywords contain "podcast" or "audiobook").
- **`amateurtraveler.com`** (travel podcast + destination blog) wins **94,471 monthly ETV** (39× larger!) by turning podcast destination knowledge into **local restaurant roundups** (`best restaurants [city]`, `places to eat in [city]` — 28 of top 150), **destination itineraries** (`four days in istanbul`, `is milan worth visiting`, `14 things to do in [area]`), **historical geography** (`where is troy`, #2, 40,500 vol), and **travel gear roundups** (`best travel pants for men`).

---

## 2. Top Traffic-Driving Keywords by Competitor

### 2.1 `strongsenseofplace.com` (Books + Destinations + Podcast)
URL path distribution across top 150 traffic keywords: `/books/` (38), dated editorial `/2019/`–`/2024/` (83), `/destinations/` (10), `/food_and_fiction/` (7).

| Pos | Keyword | Volume | ETV | KD | Ranking URL |
|---:|---|---:|---:|---:|---|
| 23 | `new york and new york city` | 450,000 | 1,447.2 | 22 | `/destinations/new_york/` |
| 9 | `devil's bible codex gigas` | 18,100 | 59.9 | 14 | `/2020/04/22/visiting-the-codex-gigas-devils-bible-at-national-library-of-sweden/` |
| 1 | `the shortest day poem` | 140 | 55.0 | 4 | `/2019/12/21/the-shortest-day-by-susan-cooper/` |
| 1 | `strong sense of place podcast` | 70 | 36.1 | 33 | `/podcasts/` |
| 2 | `royal portuguese reading room` | 320 | 34.2 | 9 | `/2021/01/05/everything-you-need-to-know-about-royal-portuguese-cabinet-of-reading/` |
| 2 | `the english bookshop stockholm` | 170 | 16.9 | 1 | `/2020/07/13/two-english-language-bookshops-we-love-to-visit-in-stockholm-sweden/` |
| 18 | `brattle book shop west street boston ma` | 1,900 | 15.7 | 0 | `/2019/11/19/our-favorite-bookshops-brattle-books-in-boston/` |
| 39 | `convenience store woman` | 9,900 | 10.8 | 4 | `/books/convenience_store_woman_murata/` |
| 6 | `prague municipal library` | 720 | 9.6 | 5 | `/2019/10/09/the-infinite-spire-of-books-at-the-prague-city-library/` |
| 3 | `we die alone book` | 590 | 7.4 | 0 | `/books/we_die_alone_howarth/` |
| 4 | `nights at the circus audiobook` | 140 | 4.2 | — | `/books/nights_at_the_circus_audiobook_carter/` |
| 3 | `costa rica a traveler's literary companion` | 30 | 0.9 | — | `/books/costa_rica_travelers_literary_companion_ras/` |

### 2.2 `amateurtraveler.com` (Travel Podcast + Destination Guides)
| Pos | Keyword | Volume | ETV | KD | Ranking URL |
|---:|---|---:|---:|---:|---|
| 1 | `best restaurants albuquerque` | 14,800 | 3,121.6 | 0 | `/7-great-places-eat-albuquerque/` |
| 2 | `restaurant montgomery alabama` | 27,100 | 2,472.6 | 22 | `/16-great-places-to-eat-or-drink-in-montgomery-alabama/` |
| 3 | `dining in gulf shores` | 33,100 | 1,515.3 | 5 | `/8-great-places-eat-gulf-shores-alabama/` |
| 2 | `where is troy` | 40,500 | 1,410.6 | 18 | `/exploring-troy/` |
| 7 | `canada quebec montreal` | 246,000 | 1,358.6 | 32 | `/montreal-vs-quebec-city/` |
| 1 | `gulf shores restaurants` | 40,500 | 1,053.0 | 13 | `/8-great-places-eat-gulf-shores-alabama/` |
| 4 | `new york city downtown` | 60,500 | 941.3 | 15 | `/14-things-to-do-in-lower-manhattan/` |
| 3 | `zaragoza` | 27,100 | 841.6 | 14 | `/zaragoza-spain/` |
| 19 | `turkey and istanbul` | 201,000 | 708.3 | 30 | `/four-days-in-istanbul/` |
| 2 | `travel pants men` | 5,400 | 352.8 | — | `/best-travel-pants-for-men/` |
| 1 | `traveling places in kerala` | 880 | 121.8 | — | `/kerala/` |
| 1 | `amateur traveler podcast` | 210 | 109.7 | — | `/` |

---

## 3. Programmatic Content Gap & Page-Template Opportunities for PodAtlas

PodAtlas's pipeline (`web/public/data/*.json`) **already extracts** the exact structured entities (`books`, `placesAndGear` with `Landmark` / `Restaurant` / `Gear` types, `episodes`, `cities`, `countries`) that drive competitor traffic. The gap is **URL-level programmatic packaging**:

| Priority | Competitor-Proven Query Pattern | Competitor Evidence | PodAtlas Data Already Available? | Recommended PodAtlas Programmatic Route / Copy |
|---:|---|---|---|---|
| **1 (Highest)** | `books set in [city/country]` / `[book title] book` / `[book title] audiobook` | `strongsenseofplace.com` gets 38/150 top keywords from `/books/*` and 55/150 from book/reading queries (low KD 0–9). | **Yes** (`city.books[]` with title, author, ISBN, host quote, timestamp, `uniqueShowCount`) | Add dedicated **Book Reading List sections** with H2s (`Books to Read Before Visiting {City}`) on `/city/[slug]` & `/country/[slug]`, and consider `/books/[city-slug]` or `/book/[slug]` pages once catalog scales past 100+ books. |
| **2 (High)** | `best restaurants in [city]` / `where to eat in [city]` (as recommended by food podcasts) | `amateurtraveler.com` wins KD 0–13 #1–#3 rankings with 1,000–3,100 ETV per city restaurant roundup. | **Yes** (`placesAndGear` filtered by `type === 'Restaurant'`, sourced from *Gastropod*, *The Sporkful*, *Culinary Backstreets Audio*, *Gravy*) | Add an explicit crawlable **"Restaurants & Food Spots Mentioned on Podcasts in {City}"** section on `/city/[slug]` (and `/city/[slug]/food` later) with show attribution + coordinates. |
| **3 (Medium)** | `best travel gear` / `[gear item] review` (podcaster-recommended) | `amateurtraveler.com` ranks #1–#2 on travel gear (`best men's travel trousers`, `travel pants men`, 352 ETV). | **Yes** (`placesAndGear` with `type === 'Gear'`) | Create a single aggregated `/gear` hub ("Travel Gear Recommended on Travel Podcasts") compiling every `Gear` item across all cities with episode timestamps. |
| **4 (Medium)** | `podcasts about [country/city]` & `podcasts for a flight to [country]` | Low competition; `strongsenseofplace.com` and `amateurtraveler.com` barely target non-brand `"podcasts about [destination]"` queries. | **Yes** (`/country/[slug]` & `/city/[slug]` already live) | Optimize `<title>` and `<h1>` on `/country/[slug]` and `/city/[slug]` to include both **"Podcasts About {Destination}"** and **"Books & Map Guide"** (currently `/country/japan` titles should explicitly target `"Best Podcasts About Japan"`). |
| **5 (Expansion)** | High-demand unserved destinations (`india`, `new york`, `stockholm`, `prague`, `spain`) | Both competitors earn high traffic on New York, Spain, India (`kerala`), Stockholm, and Prague; Job 2 confirms strong AIO demand for `podcasts about india`. | Pipeline ready (`shows.csv` + `extract`) | Prioritize **India (Delhi/Jaipur/Kerala)**, **New York**, **Spain (Madrid/Barcelona)**, and **Prague** in the next pipeline seeding batch. |
