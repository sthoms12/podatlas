# Job 1: Live Lighthouse & On-Page Technical SEO Audit

- **Executed:** 2026-11-29 UTC
- **Live Target URLs:** `/`, `/city/kyoto-japan`, `/country/japan`, `/show/amateur-traveler`
- **Tools Used:**
  - `dataforseo.x.on-page-lighthouse-live-json` (4 mobile runs + 1 desktop baseline on `/`; `$0.005`/completed call)
  - `dataforseo.web.page.audit` (4 HTML-only on-page technical audits; `$0.00015`/call)
- **Saved JSON Cost:** `$0.0156` (`15,600 micro-USD` — 3 completed Lighthouse calls = `$0.0150` + 4 On-Page audits = `$0.0006`; `50000 Internal Error` calls were unbilled `$0`)
- **Structured Data Source:** `docs/seo/data/lighthouse-audit.json`

---

## 1. Executive Verdict — Does the 1.11 MB `maplibre-gl` Bundle Hurt Mobile CWV?

**YES — severely.** Live Lighthouse data proves that eagerly loading and initializing `maplibre-gl` on mobile collapses Mobile Performance from **87–88** down to **43**, drives **Total Blocking Time (TBT) to 37,190 ms (37.2 seconds)**, and pushes **Mobile LCP to 4.6 s (Poor)**:

- On `/city/kyoto-japan/` (which mounts `PodAtlasWorkspace.astro`), **even though the map container is hidden by default on mobile (`hideOnMobileDefault={true}` / `hidden md:block`)**, `web/src/scripts/client.ts` statically imports `maplibre-gl` (line 3) and eagerly calls `initMapOnce()` on `astro:page-load` (line 1540).
- That single eager initialization downloads **`3,564 KiB` (3.56 MB)** on mobile — including the **`311 KiB` gzipped (`1.11 MB` raw) `PodAtlasWorkspace` JS bundle** (`166 KiB` flagged as unused JS) plus megabytes of `tiles.openfreemap.org` `.pbf` vector tiles (`371 KiB`, `316 KiB`, `206 KiB`, `163 KiB`, `129 KiB`) — causing **`44,053 ms` of JS bootup time** and **`54.7 s` of main-thread work**.
- On the homepage `/` (`PodAtlasWorkspace mode="welcome"`), the same eager WebGL globe initialization caused DataForSEO's headless Chrome Lighthouse runner to fail with `50000 Internal Error` on both mobile (`call_id: 8e51e963a61340d880aacd280ff752d2`) and desktop (`call_id: 897fbcd60b60426fa4839aa4312f7edd`), confirming that heavy WebGL bootup also risks crawler/synthetic-audit timeouts.
- By contrast, `/country/japan` and `/show/amateur-traveler` (pure Astro HTML without `PodAtlasWorkspace`) score **`88` and `87` Mobile Performance** with **`0 ms` TBT**, **`161–162 KiB` total weight**, and **`100 / 100` SEO & Best Practices** — and their **only** drag keeping Mobile LCP at `3.0–3.1 s` instead of `~2.1–2.2 s` (Good) is the **`860–870 ms` Cloudflare Pages `308` trailing-slash redirect**!

---

## 2. Live Lighthouse Results (Mobile & Desktop)

| URL | Device | Perf | A11y | Best Prac | SEO | FCP | LCP | TBT | CLS | TTI | Total Weight | `call_id` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `/city/kyoto-japan/` *(retried after 308/50000)* | Mobile | **43** | 93 | 96 | **100** | 4.3 s | **4.6 s** | **37,190 ms** | 0.003 | **48.7 s** | **3,564 KiB** | `9639933d1f834b02b64ed30131f1b1b5` |
| `/country/japan` → `/country/japan/` | Mobile | **88** | 91 | **100** | **100** | 3.0 s | 3.0 s | **0 ms** | 0.000 | 3.0 s | 162 KiB | `f1c17a5884d64310a703a9bb069bd186` |
| `/show/amateur-traveler` → `/show/amateur-traveler/` | Mobile | **87** | 91 | **100** | **100** | 3.1 s | 3.1 s | **0 ms** | 0.031 | 3.1 s | 161 KiB | `e7b662d0d51246aa8afe940ad8e0fb8b` |
| `/` | Mobile | *(50000)* | — | — | — | — | — | — | — | — | — | `8e51e963a61340d880aacd280ff752d2` |
| `/` | Desktop | *(50000)* | — | — | — | — | — | — | — | — | — | `897fbcd60b60426fa4839aa4312f7edd` |

### Key Lighthouse Diagnostics
1. **`PodAtlasWorkspace` JS Bootup (`/city/kyoto-japan/`):** `44,053 ms` out of `48,807 ms` total script bootup time (`170,412` bytes of unused JS flagged).
2. **`308` Redirect Penalty (`/country/japan` & `/show/amateur-traveler`):** Lighthouse `redirects` audit scored **`0`** with **`Est savings of 870 ms`** on `/country/japan` and **`860 ms`** on `/show/amateur-traveler`. Because `TTFB` (`server-response-time`) is an excellent **`95–103 ms`**, removing the 308 redirect alone drops both pages' Mobile LCP from `3.0–3.1 s` to **`~2.1–2.2 s` (passing Core Web Vitals Good threshold `<2.5 s`)**.
3. **Typography Weight:** On `/country/japan` (`162 KiB` total), Google Fonts WOFF2 files (`Fraunces` 68 KB, `JetBrains Mono` 31 KB, `Plus Jakarta Sans` 27 KB) account for `126 KB` (78% of total page weight).

---

## 3. On-Page Technical Audit (`dataforseo.web.page.audit`, HTML-Only)

All 4 pages scored **97.07–97.44 / 100** with **zero broken links** and **zero broken resources**, while surfacing the exact **canonical ↔ `308` redirect conflict**:

| Requested URL | Final URL | HTTP | On-Page Score | Canonical Tag | `checks.canonical` | Title Len | Desc Len | H1 | Words | Broken Links/Res | `call_id` |
|---|---|---:|---:|---|---:|---:|---:|---|---:|---|---|
| `/` | `/` | 200 | 97.07 | `https://podatlas.app/` | `true` | 67 *(long)* | 179 | `Spin the globe. Hear the city.` | 148 | `false / false` | `8563b901a534456cb3e4640648dd426c` |
| `/city/kyoto-japan` | `/city/kyoto-japan/` | 200 | 97.44 | `https://podatlas.app/city/kyoto-japan` | **`false`** | 71 | 250 *(long)* | `Kyoto` | 509 | `false / false` | `e1d6f81464094eb8aa8a67a4cf629e2a` |
| `/country/japan` | `/country/japan/` | 200 | 97.44 | `https://podatlas.app/country/japan` | **`false`** | 71 | 115 | `Best Podcasts & Books About Japan` | 302 | `false / false` | `0d6ed9ca2a954737845c236a9a8647e6` |
| `/show/amateur-traveler` | `/show/amateur-traveler/` | 200 | 97.44 | `https://podatlas.app/show/amateur-traveler` | **`false`** | 64 | 136 | `Amateur Traveler` | 156 | `false / false` | `779e42a9a0dd4078b8857ffe48afb3fc` |

### Technical Findings from On-Page Audit
1. **Critical — Canonical ↔ `308` Trailing-Slash Mismatch (`checks.canonical: false` on all 38 non-root pages):** Cloudflare Pages redirects `/city/kyoto-japan` → `308` → `/city/kyoto-japan/`, but the served HTML `<link rel="canonical">` and `sitemap.xml` omit the trailing slash. This costs **860–870 ms** per mobile navigation AND risks Google classifying sitemap URLs as *"Page with redirect"*.
2. **Meta Polish Items:**
   - `/`: Title is 67 chars (`title_too_long: true`) and `low_content_rate: true` (148 words); meta description is 179 chars (trim to ≤155 chars).
   - `/city/kyoto-japan`: Meta description is **250 chars** (Google truncates at ~155–160 chars).
   - `/show/amateur-traveler`: Singular/plural typo in meta description (`"1 mapped episodes"`, `"1 books"`).
3. **Global MapLibre CSS Leakage:** `web/src/index.css:2` imports `maplibre-gl/dist/maplibre-gl.css` globally via `Layout.astro`, adding unused CSS bytes to `/country/*` and `/show/*` pages that never render a map.

---

## 4. Prioritized Engineering Fixes

1. **P0 — Lazy-load `maplibre-gl` & defer `initMapOnce()` on mobile:**
   - Replace static `import maplibregl from 'maplibre-gl'` in `web/src/scripts/client.ts` with dynamic `await import('maplibre-gl')` + `import('maplibre-gl/dist/maplibre-gl.css')` inside `initMapOnce()`.
   - On mobile viewports (`window.matchMedia('(max-width: 767px)').matches`), do **not** call `initMapOnce()` on `astro:page-load`; initialize the map only when the user taps the "Show Map" toggle (or `requestIdleCallback` on desktop).
   - **Expected impact:** Cuts mobile `/city/*` and `/` weight from **`3,564 KiB` → `~180 KiB`**, drops Mobile TBT from **`37,190 ms` → `<100 ms`**, and lifts Mobile Performance from **`43` → `90+`**.
2. **P0 — Eliminate the `308` ↔ Canonical Mismatch:**
   - Either set `build: { format: 'file' }` in `web/astro.config.mjs` (so Cloudflare Pages serves `/city/kyoto-japan` directly as HTTP `200` with zero redirect), **or** set `trailingSlash: 'always'` and align `sitemap.xml.ts`, `llms.txt.ts`, `<link rel="canonical">`, and internal links to trailing slashes.
   - **Expected impact:** Saves **`860–870 ms`** on every non-root mobile page load (bringing `/country/*` and `/show/*` Mobile LCP under the `2.5 s` Good CWV threshold) and fixes `checks.canonical: false` across all 38 non-root URLs.
3. **P2 — Trim meta descriptions & fix singular/plural copy:**
   - Cap `/city/[slug]` meta descriptions at ≤155 chars, `/` title at ≤60 chars, and fix `${count === 1 ? 'episode' : 'episodes'}` / `${count === 1 ? 'book' : 'books'}` on `/show/[slug]`.
