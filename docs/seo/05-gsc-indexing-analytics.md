# Job 5: Google Search Console Indexing & Search Analytics Audit

- **Executed:** 2026-11-29 UTC
- **Property:** `sc-domain:podatlas.app` (verified `siteOwner`)
- **Tools Used:** Connected `google-search-console` own tool (`sites`, `sitemaps`, 10× `url_inspection`, 4× `performance`)
- **Total Cost:** `$0.00` (`0 micro-USD`, `$0` own OAuth tool)
- **Structured Data Source:** `docs/seo/data/gsc-inspection.json`

---

## 1. Executive Summary

1. **Property & Sitemap Verified:** `sc-domain:podatlas.app` is active with `siteOwner` permission (`call_id: 408f9f3a65084bd38c19cb573b0159e7`). The sitemap `https://podatlas.app/sitemap.xml` was submitted and downloaded cleanly on **`2026-11-29T03:58:43.343Z`** (`0` warnings, `0` errors, **`39` URLs submitted**, `0` indexed yet; `call_id: f8ba6313194b43c3bd10a97e2e11cc76`).
2. **Early Discovery Already Underway (4 of 10 inspected URLs):** Within ~20 minutes of sitemap submission, Google has already moved 4 non-trailing-slash sitemap URLs (`/city/rome-italy`, `/country/japan`, `/country/italy`, `/show/the-rest-is-history`) into **`Discovered - currently not indexed`**, while all 3 trailing-slash variants (`/city/kyoto-japan/`, `/country/japan/`, `/show/amateur-traveler/`) remain `URL is unknown to Google`.
3. **Critical Pre-Crawl Window to Fix the `308` ↔ Canonical Mismatch:** Because Googlebot has **not yet fetched (`PAGE_FETCH_STATE_UNSPECIFIED`)** any of the 39 URLs, fixing the Cloudflare Pages `308` trailing-slash redirect vs. non-trailing-slash `<link rel="canonical">` + `sitemap.xml` mismatch **right now** will prevent Google from classifying all 38 non-root sitemap URLs as *"Page with redirect"* on first crawl!
4. **Search Analytics Baseline:** All 4 `searchAnalytics/query` calls (`2026-11-01` to `2026-11-29`, `dataState: "all"`) returned `0` rows (expected — site was just submitted to GSC today).

---

## 2. Sitemap Status (`google-search-console.sitemaps`)

| Field | Value |
|---|---|
| Sitemap Path | `https://podatlas.app/sitemap.xml` |
| Type | `sitemap` (`isPending: false`) |
| Last Submitted | `2026-11-29T03:58:42.010Z` |
| Last Downloaded | `2026-11-29T03:58:43.343Z` |
| Warnings / Errors | `0` / `0` |
| Web URLs Submitted | `39` |
| Web URLs Indexed | `0` |

---

## 3. Live URL Inspection Results (10 Representative URLs)

Tested 7 sitemap URLs (no trailing slash on non-root paths) + 3 trailing-slash counterparts (`/city/kyoto-japan/`, `/country/japan/`, `/show/amateur-traveler/`) to monitor how Google handles Cloudflare Pages' `308` redirect behavior:

| Inspected URL | In Sitemap? | Verdict | Coverage State | Page Fetch State | User / Google Canonical | `call_id` |
|---|---|---|---|---|---|---|
| `https://podatlas.app/` | Yes | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `03a4d04fea4b47d084991290453e509b` |
| `https://podatlas.app/city/kyoto-japan` | Yes | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `4afea1d6956b41f9b160f78c6ed3dbc9` |
| `https://podatlas.app/city/kyoto-japan/` | No (308 target) | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `1ffe358d27f54641b334dbca049ea926` |
| `https://podatlas.app/city/rome-italy` | Yes | `NEUTRAL` | **`Discovered - currently not indexed`** | `UNSPECIFIED` | `None` / `None` | `792a934156af419691b8501d69a85a1f` |
| `https://podatlas.app/country/japan` | Yes | `NEUTRAL` | **`Discovered - currently not indexed`** | `UNSPECIFIED` | `None` / `None` | `5668d4f0b4bf4c52a36c915436e73273` |
| `https://podatlas.app/country/japan/` | No (308 target) | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `3423f9dc690540d99bd1e11588ea5a1b` |
| `https://podatlas.app/country/italy` | Yes | `NEUTRAL` | **`Discovered - currently not indexed`** | `UNSPECIFIED` | `None` / `None` | `20a6609022444f1c9130cff5897c26f8` |
| `https://podatlas.app/show/amateur-traveler` | Yes | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `4cb5958341e847299f45ead81ec269a8` |
| `https://podatlas.app/show/amateur-traveler/` | No (308 target) | `NEUTRAL` | `URL is unknown to Google` | `UNSPECIFIED` | `None` / `None` | `a4d40a49cf3b40f6887a07caa5df4914` |
| `https://podatlas.app/show/the-rest-is-history` | Yes | `NEUTRAL` | **`Discovered - currently not indexed`** | `UNSPECIFIED` | `None` / `None` | `67281eb6c66a4621aff414b126627d2f` |

---

## 4. Search Analytics Baseline (`2026-11-01` to `2026-11-29`, `dataState: "all"`)

| Query Slice | Aggregation Type | Rows Returned | Clicks / Impressions | `call_id` |
|---|---|---:|---|---|
| Site Total (no dimensions) | `byProperty` | 0 | `0 / 0` | `9f93890382df4053a26a1079abd4320d` |
| By `query` (`rowLimit: 100`) | `byProperty` | 0 | `0 / 0` | `6d67c1db9ffe4ce58f242d8e5f98790a` |
| By `page` (`rowLimit: 100`) | `byPage` | 0 | `0 / 0` | `4fb7621489894109bac9160fdc08b417` |
| By `query × page` (`rowLimit: 100`) | `byPage` | 0 | `0 / 0` | `8943639c82834cc89db50f363d0e4a1d` |

---

## 5. Recommended Follow-Up Cadence (All `$0` via `treg`)

1. **Before Googlebot crawls (Immediate):** Resolve the `308` redirect vs. `<link rel="canonical">` / `sitemap.xml` trailing-slash mismatch (either configure Astro `build: { format: 'file' }` so Cloudflare Pages serves `/city/kyoto-japan` directly as `200`, OR standardize `sitemap.xml`, `llms.txt`, internal links, and `<link rel="canonical">` to trailing slashes `/city/kyoto-japan/`).
2. **Day 3–7 post-deploy:** Re-run `google-search-console.url_inspection` on these same 10 URLs to confirm:
   - `verdict: "PASS"` (`Submitted and indexed`)
   - `userCanonical === googleCanonical` (no canonical override)
   - `richResultsResult.verdict === "PASS"` for `BreadcrumbList`, `PodcastEpisode`, `Book`, and `TouristDestination` JSON-LD.
3. **Day 14–30 post-deploy:** Re-run the 4 `google-search-console.performance` queries to identify:
   - **Striking-distance keywords (position 8–20)** where adding FAQ blocks / H2 headings pushes pages into the top 5.
   - **Low-CTR pages (<2% CTR with >100 impressions)** for `<title>` and `<meta name="description">` rewrites.
