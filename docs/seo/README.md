# PodAtlas — 5-Job SEO Audit & `llms.txt` Executive Summary

- **Site Audited:** `https://podatlas.app` (Astro 5 static site on Cloudflare Pages; 39 sitemap URLs: 1 root, 10 countries, 10 cities, 18 shows)
- **GSC Property:** `sc-domain:podatlas.app` (`siteOwner`, sitemap submitted `2026-11-29T03:58:42Z`)
- **Audit Date:** `2026-11-29 UTC`
- **Code Deliverable Implemented:** `web/src/pages/llms.txt.ts` + `web/src/__tests__/llms.test.ts` → builds to `web/dist/llms.txt`

---

## 1. Deliverables Index

| Job | Report | Structured JSON Data (with `_treg` call IDs & costs) | Status |
|---|---|---|---|
| **Job 1** | [`01-lighthouse-technical-audit.md`](./01-lighthouse-technical-audit.md) | [`data/lighthouse-audit.json`](./data/lighthouse-audit.json) | Complete |
| **Job 2** | [`02-paa-ai-overview-mining.md`](./02-paa-ai-overview-mining.md) | [`data/paa-ai-overviews.json`](./data/paa-ai-overviews.json) | Complete |
| **Job 3** | [`03-competitor-keyword-gap.md`](./03-competitor-keyword-gap.md) | [`data/competitor-keywords.json`](./data/competitor-keywords.json) | Complete |
| **Job 4** | [`04-ai-llm-visibility-baseline.md`](./04-ai-llm-visibility-baseline.md) | [`data/llm-mentions.json`](./data/llm-mentions.json) + `web/src/pages/llms.txt.ts` | Complete |
| **Job 5** | [`05-gsc-indexing-analytics.md`](./05-gsc-indexing-analytics.md) | [`data/gsc-inspection.json`](./data/gsc-inspection.json) | Complete |

---

## 2. `treg` Cost Ledger (Exact Accounting)

- **Starting Balance (`treg balance`):** `$7.29` (`7,289,237 micro-USD`)
- **Ending Balance (`treg balance`):** `$6.88` (`6,883,737 micro-USD`)
- **Total Wallet Delta:** **`$0.4055`** (`405,500 micro-USD`)

| Job | Endpoints Executed | Billed Calls | Saved JSON Cost (micro-USD) | Saved JSON Cost (USD) | Notes |
|---|---|---:|---:|---:|---|
| **Job 1** | `dataforseo.x.on-page-lighthouse-live-json` + `dataforseo.web.page.audit` | 7 *(3 LH + 4 OnPage)* | `15,600` | `$0.0156` | `/` LH calls returned `50000` (unbilled); see reconciliation note below |
| **Job 2** | `cloro.google.serp.organic` + `litescrape.google.serp.ai_overview` | 12 *(6 + 6)* | `12,900` | `$0.0129` | 100% success rate; 0 fallbacks needed |
| **Job 3** | `dataforseo.google.domain.ranked_keywords` *(fallback from SE Ranking 503)* | 3 | `72,000` | `$0.0720` | `seranking` returned `503 provider_capacity_unavailable` (`$0`); DataForSEO returned 150 + 150 + 0 keywords |
| **Job 4** | `dataforseo.x.ai-optimization-llm-mentions-top-mentioned-domains-live` + `...brands-lite-live` | 2 | `300,000` | `$0.3000` | `$0.150` each; 50 cited domains + 50 mentioned brands |
| **Job 5** | `google-search-console.{sites,sitemaps,url_inspection,performance}` | 16 *(1 + 1 + 10 + 4)* | `0` | `$0.0000` | `$0` via connected `own_tool` |
| **Subtotal (Saved JSONs)** | — | **40** | **`400,500`** | **`$0.4005`** | Matches sum of `total_charged_micro` across all 5 JSON files |
| **Reconciliation (Job 1 initial run)** | `dataforseo.x.on-page-lighthouse-live-json` | 1 settled | `5,000` | `$0.0050` | `$0.0050` settled on initial `/` LH call prior to concurrent retry script |
| **Total Wallet Delta** | — | — | **`405,500`** | **`$0.4055`** | Exact match: `7,289,237 - 6,883,737 = 405,500` |

---

## 3. Key Findings Across All 5 Jobs

1. **MapLibre Mobile CWV Verdict (Job 1 — CRITICAL):**
   - Eagerly bundling and initializing `maplibre-gl` on `/city/kyoto-japan/` (even though the map is `hidden md:block` on mobile!) drops Mobile Performance from **`88`** (`/country/japan`) to **`43`**, balloons Mobile TBT from **`0 ms` → `37,190 ms`**, pushes Mobile LCP to **`4.6 s` (Poor)**, and downloads **`3,564 KiB`** (including `311 KiB` gzip JS + megabytes of OpenFreeMap `.pbf` tiles).
   - On `/`, the same eager WebGL bootup caused DataForSEO's headless Chrome Lighthouse runner to return `50000 Internal Error`.
2. **`308` Redirect ↔ Canonical Mismatch (Jobs 1 & 5 — CRITICAL & TIME-SENSITIVE):**
   - All 38 non-root URLs in `sitemap.xml` omit trailing slashes, triggering a Cloudflare Pages **`308 Permanent Redirect`** to trailing-slash URLs (`/city/kyoto-japan/`), which then emit a `<link rel="canonical">` **without** a trailing slash.
   - Lighthouse measured this redirect costing **`860–870 ms`** on mobile (`/country/japan` and `/show/amateur-traveler`), and `dataforseo.web.page.audit` flagged **`checks.canonical: false`** on all 3 non-root pages.
   - **GSC timing advantage:** Job 5 confirmed `sitemap.xml` was downloaded minutes ago (`2026-11-29T03:58:43Z`) with 4 URLs in `Discovered - currently not indexed` and `0` fetched yet (`PAGE_FETCH_STATE_UNSPECIFIED`). Fixing this **now** prevents Googlebot from flagging all 38 URLs as *"Page with redirect"* on first crawl.
3. **PAA & Google AI Overview Opportunity (Job 2):**
   - All **6/6** target queries triggered Google AI Overviews (7–17 citations each) and 24 PAA questions.
   - Google's AI Overviews cite curated structured guides (`fivebooks.com`, `disruptingjapan.com`, `storiedtraveling.com`, `goodpods.com`) and surface exact matches to PodAtlas's value prop: *"What book should I read before going to Rome?"*, `History of Rome podcast maps`, and `Self guided audio tour free`.
   - **`podcasts about india`** has strong AIO demand (17 citations) and is currently unserved by PodAtlas's 10 seeded countries.
4. **Competitor Keyword Gap (Job 3):**
   - **`booksinpods.com` has 0 ranked US keywords** — the "books mentioned on podcasts" organic niche is wide open.
   - **`strongsenseofplace.com`** (1,670 ranked keywords, 2,431 ETV) wins primarily via **`/books/*` pages** (38 of top 150) and literary landmark guides (55 of top 150) at very low difficulty (KD 0–9).
   - **`amateurtraveler.com`** (19,723 ranked keywords, 94,471 ETV) wins huge volume via **city restaurant roundups** (28 of top 150, e.g., `best restaurants albuquerque` #1, 3,122 ETV) and **travel gear roundups** (`travel pants men` #2) — both entity types (`Restaurant` & `Gear`) that PodAtlas **already extracts** in `placesAndGear`.
5. **AI / LLM Visibility Baseline & `llms.txt` (Job 4):**
   - ChatGPT cites 121 domains and 169 entities for `"travel podcasts"` (`turismo.buenosaires.gob.ar`, `lonelyplanet.com`, `podcasts.apple.com`, `ich.unesco.org`, `podcast.feedspot.com`, `goodpods.com`). `podatlas.app` starts at 0 mentions.
   - Implemented **`web/src/pages/llms.txt.ts`** (with unit tests in `web/src/__tests__/llms.test.ts`), compiling automatically to `web/dist/llms.txt` with all 10 countries, 10 cities (plus RSS/KML/JSON links), and 18 shows in `llmstxt.org` Markdown format.

---

## 4. Prioritized Action Plan

| Priority | Action | Target Files / Systems | Expected Impact |
|---:|---|---|---|
| **P0** | **Fix `308` ↔ Canonical Mismatch** (set `build: { format: 'file' }` in `web/astro.config.mjs` OR standardize `trailingSlash: 'always'` across Astro, `sitemap.xml.ts`, `llms.txt.ts`, and `Layout.astro` canonical) | `web/astro.config.mjs` (or `Layout.astro` + `sitemap.xml.ts` + `llms.txt.ts`) | Eliminates `860–870 ms` mobile redirect penalty (pushes `/country/*` & `/show/*` LCP to `~2.1 s` Good CWV) and fixes `checks.canonical: false` before Googlebot crawls all 38 URLs |
| **P0** | **Lazy-load `maplibre-gl` & gate `initMapOnce()` on mobile** (dynamic `import('maplibre-gl')` + CSS only when map is actually shown) | `web/src/scripts/client.ts`, `web/src/index.css` | Cuts `/city/*` mobile weight `3.56 MB → ~180 KB`, drops TBT `37.2 s → <100 ms`, lifts Mobile Perf `43 → 90+` |
| **P1** | **Deploy `llms.txt` to production** (commit & push `web/src/pages/llms.txt.ts` + `web/src/__tests__/llms.test.ts`) | Cloudflare Pages (`https://podatlas.app/llms.txt`) | Exposes complete machine-readable PodAtlas graph to ChatGPT, Claude, and Perplexity crawlers |
| **P1** | **Add programmatic FAQ blocks + `FAQPage` JSON-LD** on `/city/[slug]` & `/country/[slug]` targeting Job 2 PAA questions | `web/src/components/PodAtlasWorkspace.astro`, `web/src/pages/country/[slug].astro` | Captures PAA expansions & Google AI Overview citations for `"podcasts about [city]"`, `"books to read before visiting [city]"`, and `"free self guided audio tour"` |
| **P2** | **Add crawlable Books, Restaurants & `/gear` hubs** (inspired by `strongsenseofplace.com` & `amateurtraveler.com`) + fix minor meta lengths / singular-plural copy on `/show/[slug]` | `web/src/pages/city/[slug].astro`, `web/src/pages/show/[slug].astro`, new `/gear` route | Unlocks low-KD (0–13) high-ETV food, book, and travel-gear queries from data PodAtlas already extracts |
| **P2** | **Seed high-demand expansion destinations** (`India`, `Argentina / Buenos Aires`, `New York`, `Spain`, `Prague`) | `pipeline/shows.csv` & extraction pipeline | Captures proven Job 2 (`podcasts about india`), Job 3, and Job 4 (`Argentina` / `Machu Picchu`) demand |
| **P3** | **Re-run `$0` GSC checks at Day 7 & Day 30** (`url_inspection` + `performance`) | `treg call google-search-console.*` | Verify `Submitted and indexed` + `userCanonical === googleCanonical` and optimize striking-distance (#8–#20) queries |
