# Job 2: People Also Ask (PAA) & Google AI Overview Mining

- **Executed:** 2026-11-29 UTC
- **Tools Used:** `cloro.google.serp.organic` (`gl: "US"`, `hl: "en"`, `pages: 1`, 6 calls) + `litescrape.google.serp.ai_overview` (`gl=us`, `hl=en`, 6 calls)
- **Total Cost:** `$0.0129` (`12,900 micro-USD` — 6 × `$0.002` Cloro + 6 × `$0.00015` Litescrape; 0 fallbacks required)
- **Structured Data Source:** `docs/seo/data/paa-ai-overviews.json`

---

## 1. Executive Summary

All **6 of 6** target queries returned both **People Also Ask (4 questions each = 24 PAA questions)** and a live **Google AI Overview (`ai_overview_state: "served"`)** with 7–17 cited sources per query.

Key takeaways for `podatlas.app`:
1. **Reddit + Apple Podcasts + Spotify dominate organic top-5**, while **Google AI Overviews heavily cite curated listicles and structured niche directories** (e.g., `disruptingjapan.com`, `fivebooks.com`, `storiedtraveling.com`, `goodpods.com`, `podcast.feedspot.com`, `angieaway.com`). PodAtlas's structured city/country guides with timestamped book + landmark citations directly fit the pattern Google's AI Overview selects.
2. **High-intent gap on `"podcasts about india"`**: Google's AI Overview cites 17 sources (`goodpods.com`, `podcast.feedspot.com`, Apple Podcasts, Spotify, *The History of India Podcast*, *Empire*), yet PodAtlas currently has **no `/country/india` page** (10 countries seeded). Adding India (e.g., Delhi, Jaipur, Mumbai, or Varanasi) is an immediate expansion win.
3. **Direct alignment on `"best books about rome"`**: The #2 PAA question is *"What book should I read before going to Rome?"* and the AI Overview cites `fivebooks.com` and `storiedtraveling.com/blog/books-to-read-before-visiting-rome`. PodAtlas's `/city/rome-italy` and `/country/italy` pages already aggregate books recommended by podcasts, which can be framed directly around *"Books to read before visiting Rome (recommended by historians & travel podcasters)"* with `FAQPage` JSON-LD.

---

## 2. Query-by-Query SERP, PAA & AI Overview Breakdown

| Query | Organic Top 3 | PAA Count | AIO Blocks / Citations | Cloro `call_id` | Litescrape `call_id` | Cost |
|---|---|---:|---:|---|---|---:|
| `podcasts about rome` | Apple Podcasts (*History of Rome*), Reddit (`r/podcasts`), Spotify | 4 | 6 blocks / 7 refs | `275b139af2f3418a98f253882560a093` | `75ecf717d4804677a440b2330a182468` | `$0.00215` |
| `podcasts about japan` | Disrupting Japan, Apple Podcasts (*History of Japan*), Reddit (`r/podcasts`) | 4 | 8 blocks / 8 refs | `755fa81c41094c89a6e0a072dbcd5338` | `35f0c39e538c44db8c0648c44aef8f9f` | `$0.00215` |
| `podcasts about india` | Spotify (*History of India*), Reddit (`r/IndianHistory`), Apple Podcasts | 4 | 10 blocks / 17 refs | `468b76fa2b064182b27659c4042e972a` | `89c737e821204cb29a1aee92a7e122d4` | `$0.00215` |
| `best books about rome` | Reddit (`r/ancientrome`), Five Books, Storied Traveling | 4 | 17 blocks / 12 refs | `e212f44958da4586acf61984cd67f644` | `d3b411b8a245410b81640cfd2e912efb` | `$0.00215` |
| `self guided audio tour` | VoiceMap, GuideAlong, NPS (`nps.gov`) | 4 | 7 blocks / 7 refs | `cdeb81e802e64477b959a4d2f209af83` | `6f1a670d5f01458fbd1c70ebf594bfe9` | `$0.00215` |
| `best travel podcasts` | Reddit (`r/travel`), Angie Away, Apple Podcasts (*Thoughtful Travel*) | 4 | 8 blocks / 9 refs | `c62a9768fe4c4b01a525fd2b678372cf` | `5115a866730d471188e240184e63755f` | `$0.00215` |

---

## 3. People Also Ask (PAA) & Related Searches by Query

### 3.1 `podcasts about rome`
- **PAA Questions:**
  1. *What is the best podcast about ancient Rome?*
  2. *Is there a podcast about the fall of Rome?*
  3. *At what age did Roman girls usually marry?* *(off-intent historical trivia)*
  4. *What did Romans call blacks?* *(off-intent historical trivia)*
- **Related Searches:** `Mike Duncan`, `History of Rome podcast`, `Best Roman history podcast`, `History of Rome podcast Mike Duncan`, `History of Rome podcast maps`, `History of Rome podcast spotify`.
- **AI Overview Citations:** Apple Podcasts (*The Fall of Rome Podcast*, *The History of Rome*), BBC, `rome-podcast.com`, Wikipedia, Reddit (`r/podcasts`), Spotify.
- **PodAtlas Signal:** Notice **`History of Rome podcast maps`** in Related Searches — PodAtlas literally provides a 3D map + KML export for Rome (`/city/rome-italy`), which directly answers that search intent.

### 3.2 `podcasts about japan`
- **PAA Questions:**
  1. *What are the most popular podcasts in Japan?*
  2. *What was Japan called before Japan?*
  3. *What podcasts can I listen to to learn Japanese?*
  4. *What are the best documentaries about Japan?*
- **Related Searches:** `Podcasts about japan reddit`, `Spotify podcasts about japan`, `Best podcasts about japan`, `Podcasts about Japan Travel`, `Podcasts about Japanese history`, `Native Japanese podcasts`.
- **AI Overview Citations:** `disruptingjapan.com/the-best-podcasts-about-japan/`, `uncannyjapan.com`, `tokyo-podcast.com`, Apple Podcasts (*History of Japan*), `ikigaitribe.com`, `sightseeingjapanpodcast.com`, Reddit (`r/podcasts`), YouTube.
- **PodAtlas Signal:** PodAtlas already indexes *History of Japan Podcast* (`/show/history-of-japan-podcast`) and `/country/japan` + `/city/kyoto-japan`. Adding a concise categorized summary ("History", "Travel & Culture", "Food") at the top of `/country/japan` mirrors the structure Google cites from `disruptingjapan.com`.

### 3.3 `podcasts about india`
- **PAA Questions:**
  1. *What are the top 5 podcasts in India?*
  2. *What is the best podcast about Indian history?*
  3. *What are some good news podcasts about India?*
  4. *Who is the Indian No. 1 podcaster?*
- **Related Searches:** `Echoes of India podcast`, `History of India podcast`, `History of India podcast by Kit Patrick`, `Best Indian podcasts on spotify`, `History podcast on spotify`, `Podcast India famous`.
- **AI Overview Citations (17 refs):** Apple Podcasts Charts & *The History of India Podcast* & *Empire* (*The East India Company*), Goodpods, FeedSpot, Spotify, Facebook.
- **PodAtlas Signal:** High-value unserved country in PodAtlas. Seeding India (Delhi, Jaipur, Varanasi, Mumbai) with shows like *The History of India Podcast*, *Echoes of India*, and *Empire* directly targets this query cluster.

### 3.4 `best books about rome`
- **PAA Questions:**
  1. *What book should I read before going to Rome?*
  2. *What are some good books about the city of Rome?*
  3. *What is the best book to learn about the Roman Empire?*
  4. *What are the best books to learn about the book of Romans?* *(biblical disambiguation)*
- **Related Searches:** `Best books about rome reddit`, `Best books on Roman History Goodreads`, `SPQR A history of ancient Rome`, `Roman history books for beginners`, `History of Rome book pdf`, `SPQR a history of ancient Rome by Mary Beard`.
- **AI Overview Citations (12 refs):** `fivebooks.com/books/ancient-rome/`, `storiedtraveling.com/blog/books-to-read-before-visiting-rome`, Goodreads, Penguin Random House, The Guardian, Reddit (`r/ancientrome`), Instagram.
- **PodAtlas Signal:** Google's AI Overview explicitly separates *"books to read before visiting Rome"* from *"books on ancient Rome"* and cites curated editorial lists with author + brief rationale. PodAtlas's `/city/rome-italy` already has book title, author, ISBN, and podcast host quote — surfacing a dedicated H2 *"Books to Read Before Visiting Rome"* makes this immediately extractable.

### 3.5 `self guided audio tour`
- **PAA Questions:**
  1. *What is a self-guided audio tour?*
  2. *What is the best self-guided tour app?*
  3. *Are smart guide audio tours free?*
  4. *Can you do the Sound of Music tour yourself?*
- **Related Searches:** `Self guided audio tour free`, `Best self guided audio tour`, `Free audio driving tour apps`, `Self-guided audio tours app`, `Audio tour guide`, `Best audio tour app`.
- **AI Overview Citations (7 refs):** Wikipedia, TravelMuse, Citywalks World, YouTube, Facebook (VoiceMap), Voxiness, Tour in a Box.
- **PodAtlas Signal:** Look at the #1 Related Search (`Self guided audio tour free`) and #3 PAA (`Are smart guide audio tours free?`). PodAtlas's **free KML map + RSS podcast playlist exports** per city are a genuine free alternative to paid GPS tour apps like VoiceMap and GuideAlong.

### 3.6 `best travel podcasts`
- **PAA Questions:**
  1. *What are the best travel podcasts to listen to in 2026?*
  2. *What is the best podcast to listen to on a road trip?*
  3. *What is the #1 podcast in the world?*
  4. *What are the top 10 most listened to podcasts?*
- **Related Searches:** `Best travel podcasts reddit`, `Zero to travel Podcast`, `Bad Travel podcast`, `The Thoughtful Travel Podcast`, `Best travel podcasts for women`, `Free travel podcasts`.
- **AI Overview Citations (9 refs):** *The New York Times* (`travel-podcasts-rick-steves.html`), `angieaway.com`, `zerototravel.com`, Spotify, Apple Podcasts, YouTube, Reddit (`r/travel`), Flash Pack.
- **PodAtlas Signal:** PodAtlas already indexes *Zero to Travel* (`/show/zero-to-travel`), *Travel with Rick Steves* (`/show/travel-with-rick-steves`), *Rick Steves Audio Europe* (`/show/rick-steves-audio-europe`), and *Women Who Travel* (`/show/women-who-travel`) — all four appear verbatim in the AIO/Related Searches!

---

## 4. Actionable FAQ & `FAQPage` JSON-LD Recommendations

To capture both People Also Ask expansions and Google AI Overview citations, add a compact, data-driven **FAQ section** (3–4 questions, 40–60 words per answer, citing exact episode/book counts) plus matching **`FAQPage` JSON-LD** to `/city/[slug]` and `/country/[slug]` templates:

### Recommended Programmatic FAQ Questions (per City / Country)
1. **City pages (`/city/[slug]`):**
   - *"What are the best podcasts about {City}?"* → Answer with top 3 indexed shows + episode count + link to the free RSS playlist (`/feeds/{slug}.xml`).
   - *"What books should I read before visiting {City}?"* → Answer with top 3 consensus-recommended books + authors from `city.books`.
   - *"Can I use PodAtlas as a free self-guided audio tour of {City}?"* → Explain the free KML landmark map (`/maps/{slug}.kml`) + podcast RSS playlist workflow for offline Google Maps / Apple Podcasts listening.
2. **Country pages (`/country/[slug]`):**
   - *"What are the best history and travel podcasts about {Country}?"* → Answer with indexed shows & episode count.
   - *"Which cities in {Country} have mapped podcast episodes and reading lists?"* → List covered cities with links.

### Example `FAQPage` JSON-LD Block for `/city/rome-italy`
```json
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "What is the best podcast about Rome and Roman history?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "PodAtlas maps top Rome history, food, and travel podcast episodes—including The Rest Is History, Fall of Civilizations, and Rick Steves Audio Europe—with timestamps for every landmark and book mentioned, plus a free RSS playlist."
      }
    },
    {
      "@type": "Question",
      "name": "What books should I read before going to Rome?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Our Rome reading list aggregates books recommended on air by historians and travel podcasters, complete with episode timestamps, host quotes, and ISBNs so you can pair each book with its podcast episode."
      }
    },
    {
      "@type": "Question",
      "name": "Is there a free self-guided audio tour map for Rome?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Yes. PodAtlas provides a free downloadable KML map of podcast-mentioned Roman landmarks alongside a playable RSS podcast playlist you can subscribe to offline in Apple Podcasts, Pocket Casts, or Overcast."
      }
    }
  ]
}
```
