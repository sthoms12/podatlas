import type { Category } from '../types/podatlas';
import type { FaqItem } from './faq';

export interface ComparisonRow {
  tool: string;
  isPodAtlas?: boolean;
  pricing: string;
  mapDiscovery: string;
  timestampedRefs: string;
  exports: string;
  bestFor: string;
}

export interface AlternativeCard {
  name: string;
  summary: string;
  whereItWins: string;
  wherePodAtlasWins: string;
}

export interface ComparisonGuide {
  slug: string;
  shortLabel: string;
  category?: Category;
  hubHref: string;
  hubLabel: string;
  eyebrow: string;
  title: string;
  headline: string;
  description: string;
  intro: string;
  matrix: ComparisonRow[];
  alternatives: AlternativeCard[];
  faqs: FaqItem[];
}

export const COMPARISON_GUIDES: readonly ComparisonGuide[] = [
  {
    slug: 'city-podcast-apps',
    shortLabel: 'City Podcasts',
    hubHref: '/',
    hubLabel: 'Interactive 3D World Map',
    eyebrow: 'City Audio Guide Comparison',
    title: 'Best City Podcast Apps & Audio Tour Alternatives | PodAtlas',
    headline: 'Best City Podcast Apps & Self-Guided Audio Tour Alternatives',
    description:
      'Compare PodAtlas against VoiceMap, Rick Steves Audio Europe, Apple Podcasts, and Spotify for discovering city podcasts, landmarks, and self-guided audio maps.',
    intro:
      'Most podcast players sort episodes by show title rather than geography, while walking-tour apps lock you into single-narrator scripts behind per-city paywalls. Here is how PodAtlas compares to popular city audio guides and podcast players when you want to explore a destination by ear.',
    matrix: [
      {
        tool: 'PodAtlas',
        isPodAtlas: true,
        pricing: 'Free (no account)',
        mapDiscovery: '3D globe + city Story Maps',
        timestampedRefs: 'Books, landmarks & restaurants pinned to exact timestamps',
        exports: 'Free city RSS feed + Google My Maps KML',
        bestFor: 'Hearing multiple independent podcasts about one city and saving mentioned spots to a map',
      },
      {
        tool: 'VoiceMap',
        pricing: 'Paid per tour (~$5–$12/city)',
        mapDiscovery: 'GPS-triggered walking routes',
        timestampedRefs: 'Turn-by-turn scripted stops',
        exports: 'In-app offline tour only',
        bestFor: 'Hands-free GPS walking tours with turn-by-turn directions',
      },
      {
        tool: 'Rick Steves Audio Europe',
        pricing: 'Free',
        mapDiscovery: 'Curated European city list',
        timestampedRefs: 'Museum & neighborhood walk scripts',
        exports: 'In-app offline downloads',
        bestFor: 'Classic European museum and historic-center audio walks',
      },
      {
        tool: 'Apple Podcasts / Spotify',
        pricing: 'Free / Subscription',
        mapDiscovery: 'Keyword search only (no map)',
        timestampedRefs: 'Show notes vary; rarely geocoded',
        exports: 'Platform queue only',
        bestFor: 'Following subscribed shows once you already know which episodes to play',
      },
    ],
    alternatives: [
      {
        name: 'VoiceMap',
        summary: 'GPS-triggered self-guided audio walking tours narrated by local writers and guides.',
        whereItWins:
          'Automatic GPS playback as you walk street-to-street, with turn-by-turn routing built into the mobile app.',
        wherePodAtlasWins:
          'Free to browse and stream with no per-tour paywall, brings together multiple independent shows per city, and exports a KML file you can layer into Google My Maps.',
      },
      {
        name: 'Rick Steves Audio Europe',
        summary: 'Free audio walking tours and museum guides focused on major European destinations.',
        whereItWins:
          'Purpose-built for standing inside specific European museums and monuments with a consistent single-guide style.',
        wherePodAtlasWins:
          'Covers destinations worldwide beyond Europe, pairs audio with ISBN-verified books and restaurant recommendations, and generates a subscribable RSS playlist for any podcast app.',
      },
      {
        name: 'Apple Podcasts & Spotify',
        summary: 'General-purpose podcast players with massive catalogs and mobile offline queues.',
        whereItWins:
          'Best daily listening apps for syncing playback across phone, car, and watch once you have a feed.',
        wherePodAtlasWins:
          'PodAtlas is a geographic discovery layer that works alongside your player: find city episodes on the 3D map, inspect every mentioned place, then export the city RSS feed straight into Apple Podcasts or Overcast.',
      },
    ],
    faqs: [
      {
        question: 'Does PodAtlas replace Apple Podcasts, Overcast, or Pocket Casts?',
        answer:
          'No—PodAtlas complements your existing podcast app. You can stream directly in the browser to preview timestamped mentions, then subscribe to any city RSS feed in Apple Podcasts, Overcast, or Pocket Casts for offline listening.',
      },
      {
        question: 'How is PodAtlas different from a GPS walking-tour app like VoiceMap?',
        answer:
          'Walking-tour apps sell scripted turn-by-turn routes by a single narrator. PodAtlas maps real independent travel, history, food, and culture podcast episodes to cities, extracts every mentioned book and landmark to its timestamp, and lets you export a free KML map for Google My Maps.',
      },
      {
        question: 'Can I use PodAtlas city maps offline while traveling?',
        answer:
          'Yes. Every city page includes a free downloadable KML file for Google My Maps and a playable RSS podcast feed so you can download episodes in your preferred podcast app before a flight.',
      },
    ],
  },
  {
    slug: 'travel-podcast-apps',
    shortLabel: 'Travel Podcasts',
    category: 'Travel',
    hubHref: '/travel-podcasts',
    hubLabel: 'Best Travel Podcasts Hub',
    eyebrow: 'Travel Podcast Discovery Comparison',
    title: 'Best Travel Podcast Apps & Discovery Alternatives | PodAtlas',
    headline: 'Best Travel Podcast Discovery Tools & Alternatives',
    description:
      'Compare PodAtlas against Listen Notes, Spotify, Apple Podcasts, and Pocket Casts for planning trips with travel podcasts, destination reading lists, and road trip queues.',
    intro:
      'Searching for a destination in a standard podcast app returns a noisy mix of news clips, unrelated episode titles, and buried show notes. Here is how PodAtlas compares to podcast search engines and players when planning an upcoming trip or road trip.',
    matrix: [
      {
        tool: 'PodAtlas',
        isPodAtlas: true,
        pricing: 'Free (no sign-up)',
        mapDiscovery: 'Map-first by country & city + Road Trip Queue Builder',
        timestampedRefs: 'Timestamped landmarks, neighborhoods, books & gear',
        exports: 'Destination RSS feeds + KML maps + trip packs',
        bestFor: 'Pre-trip research: turning destination podcasts into a listening queue, reading list, and map',
      },
      {
        tool: 'Listen Notes',
        pricing: 'Free search / Paid API & Pro',
        mapDiscovery: 'Text search & curated listen lists',
        timestampedRefs: 'Full-text transcript search (no map pins)',
        exports: 'RSS playlists (Listen Later)',
        bestFor: 'Deep keyword search across millions of podcast episodes and transcripts',
      },
      {
        tool: 'Pocket Casts / Overcast',
        pricing: 'Free / Plus subscription',
        mapDiscovery: 'Directory charts & manual search',
        timestampedRefs: 'Episode chapters if provided by host',
        exports: 'OPML subscriptions',
        bestFor: 'Power-user mobile playback, smart speed, and voice boost on flights or drives',
      },
      {
        tool: 'Spotify',
        pricing: 'Free / Premium',
        mapDiscovery: 'Algorithmic recommendations & search',
        timestampedRefs: 'Auto-transcripts on select shows',
        exports: 'In-app playlists only (no open RSS)',
        bestFor: 'Casual all-in-one music and podcast streaming inside a single app',
      },
    ],
    alternatives: [
      {
        name: 'Listen Notes',
        summary: 'Search engine for the entire open podcast ecosystem with episode and transcript search.',
        whereItWins:
          'Unmatched breadth when searching for obscure topics, guest interviews, or exact spoken phrases across millions of feeds.',
        wherePodAtlasWins:
          'Curated specifically for travel planning: filters out noise, pins episodes to cities and countries, verifies recommended books with ISBNs, and geocodes mentioned spots onto a downloadable KML map.',
      },
      {
        name: 'Pocket Casts & Overcast',
        summary: 'Dedicated mobile podcast players loved by frequent travelers for offline reliability.',
        whereItWins:
          'Superior mobile playback features like trim silence, voice boost, CarPlay support, and reliable offline episode downloads.',
        wherePodAtlasWins:
          'Built for destination discovery before you hit download—use PodAtlas to pick cities or build a 1–8 hour Road Trip Queue, then import the RSS feed into Pocket Casts or Overcast.',
      },
      {
        name: 'Spotify',
        summary: 'Mainstream audio platform combining music, podcasts, and audiobooks.',
        whereItWins:
          'Convenient if you already keep all your travel playlists and podcasts in one subscription app.',
        wherePodAtlasWins:
          'Open web access with zero login wall, geographic browsing across countries and cities, and open RSS + KML exports instead of a closed walled garden.',
      },
    ],
    faqs: [
      {
        question: 'What is the best way to find podcasts about a specific trip destination?',
        answer:
          'Start on a map-first index like PodAtlas to see curated travel, history, and food episodes already grouped by country and city, along with the books and landmarks mentioned in each episode. Then export the city RSS feed to your mobile player for offline listening.',
      },
      {
        question: 'Can I build a timed podcast playlist for a flight or road trip?',
        answer:
          'Yes. PodAtlas includes a free Road Trip & Flight Podcast Queue Builder that assembles 1, 2, 4, or 8-hour destination playlists you can stream immediately or export.',
      },
      {
        question: 'Does PodAtlas include travel gear mentioned on podcasts?',
        answer:
          'Yes. PodAtlas tracks field-tested travel gear mentioned on air by hosts and links every item back to the exact episode timestamp where it is discussed.',
      },
    ],
  },
  {
    slug: 'history-podcast-apps',
    shortLabel: 'History Podcasts',
    category: 'History',
    hubHref: '/history-podcasts',
    hubLabel: 'Best History Podcasts Hub',
    eyebrow: 'History Podcast Index Comparison',
    title: 'Best History Podcast Indexes & Listening Guides | PodAtlas',
    headline: 'Best History Podcast Indexes & Listening Guide Alternatives',
    description:
      'Compare PodAtlas against History Hit, Apple Podcasts, Spotify, and Goodreads for exploring history podcasts by place, empire, and cross-show book recommendations.',
    intro:
      'Great history podcasts cite dozens of primary sources, biographies, and historic sites in every series—but those references disappear as soon as the episode ends. Here is how PodAtlas compares to history networks, podcast apps, and reading lists.',
    matrix: [
      {
        tool: 'PodAtlas',
        isPodAtlas: true,
        pricing: 'Free (open web)',
        mapDiscovery: 'Episodes pinned to cities & empires on a 3D globe',
        timestampedRefs: 'ISBN-verified books & historic landmarks linked to audio timestamps',
        exports: 'City RSS feeds + KML maps',
        bestFor: 'Connecting independent history shows by geography and finding the books historians recommend most',
      },
      {
        tool: 'History Hit',
        pricing: 'Paid subscription',
        mapDiscovery: 'Original network catalog by era/topic',
        timestampedRefs: 'Companion articles & documentaries',
        exports: 'Subscriber app & private feeds',
        bestFor: 'Ad-free original documentaries and exclusive series from one dedicated history network',
      },
      {
        tool: 'Apple Podcasts / Spotify',
        pricing: 'Free / Subscription',
        mapDiscovery: 'Category charts & show pages',
        timestampedRefs: 'Text show notes (no cross-show book index)',
        exports: 'In-app queues',
        bestFor: 'Subscribing to and listening through long narrative history series in order',
      },
      {
        tool: 'Goodreads / Wikipedia Lists',
        pricing: 'Free',
        mapDiscovery: 'Static reading lists (no audio)',
        timestampedRefs: 'Community book shelves without podcast context',
        exports: 'Reading shelves',
        bestFor: 'Tracking personal reading logs and browsing reader reviews',
      },
    ],
    alternatives: [
      {
        name: 'History Hit',
        summary: 'Subscription history network offering original podcasts, documentaries, and articles.',
        whereItWins:
          'High-production original video documentaries and an ad-free catalog under one roof.',
        wherePodAtlasWins:
          'Indexes independent history shows across multiple networks side by side—mapping episodes to cities and surfacing cross-show book consensus for free.',
      },
      {
        name: 'Apple Podcasts & Spotify',
        summary: 'Standard podcast players where most history listeners subscribe to individual shows.',
        whereItWins:
          'Seamless multi-part series playback and automatic episode downloads.',
        wherePodAtlasWins:
          'Answers questions players cannot, like "which episodes across all history podcasts cover Constantinople or Rome?" and "which books do multiple history hosts agree are essential?"',
      },
      {
        name: 'Goodreads & Static Reading Lists',
        summary: 'Book discovery sites and blog reading lists organized by country or era.',
        whereItWins:
          'Large community ratings, shelf tracking, and user reviews for individual titles.',
        wherePodAtlasWins:
          'Every book on PodAtlas is tied to the exact podcast clip where a historian or host recommends it, so you can hear why a book matters before buying it.',
      },
    ],
    faqs: [
      {
        question: 'How does PodAtlas find books recommended on history podcasts?',
        answer:
          'PodAtlas extracts book recommendations directly from indexed history episodes, verifies titles and ISBNs against Open Library, links each book to the exact timestamp where the host discusses it, and ranks books by cross-show consensus.',
      },
      {
        question: 'Can I browse history podcasts by city or country instead of by show name?',
        answer:
          'Yes. Every city and country page on PodAtlas brings together history episodes from multiple independent shows covering that destination, pinned to an interactive 3D Story Map.',
      },
      {
        question: 'Is PodAtlas affiliated with a single podcast network?',
        answer:
          'No. PodAtlas is an independent geographic index covering multiple history, travel, food, and culture shows across the open podcast RSS ecosystem.',
      },
    ],
  },
  {
    slug: 'food-podcast-apps',
    shortLabel: 'Food Podcasts',
    category: 'Food',
    hubHref: '/food-podcasts',
    hubLabel: 'Best Food Podcasts Hub',
    eyebrow: 'Food & Culinary Podcast Comparison',
    title: 'Best Food Podcast Maps & Culinary Guide Alternatives | PodAtlas',
    headline: 'Best Food & Culinary Podcast Maps & Alternatives',
    description:
      'Compare PodAtlas against Eater maps, The Infatuation, Google Maps lists, and podcast apps for discovering culinary podcasts, timestamped restaurant picks, and food history.',
    intro:
      'Food podcasts are full of unforgettable stories about neighborhood markets, street-food stalls, and regional dishes—but you rarely remember the restaurant name when you finally land in the city. Here is how PodAtlas compares to dining map sites and podcast players.',
    matrix: [
      {
        tool: 'PodAtlas',
        isPodAtlas: true,
        pricing: 'Free (no account)',
        mapDiscovery: 'Culinary episodes + geocoded restaurants & markets on a map',
        timestampedRefs: 'Every mentioned restaurant, market & food book linked to its timestamp',
        exports: 'Google My Maps KML + city RSS feed',
        bestFor: 'Turning food & culinary history podcasts into a mappable shortlist of spots and books',
      },
      {
        tool: 'Eater / The Infatuation',
        pricing: 'Free (ad-supported)',
        mapDiscovery: 'Editorial city restaurant maps',
        timestampedRefs: 'Written reviews & neighborhood guides (no audio)',
        exports: 'In-site bookmarks',
        bestFor: 'Up-to-the-minute restaurant openings, reservations, and neighborhood dining roundups',
      },
      {
        tool: 'Google Maps Saved Lists',
        pricing: 'Free',
        mapDiscovery: 'Personal pins & crowdsourced reviews',
        timestampedRefs: 'Manual notes only (no podcast audio links)',
        exports: 'Shared Maps links',
        bestFor: 'Navigating on foot once you already know which restaurants to pin',
      },
      {
        tool: 'Apple Podcasts / Spotify',
        pricing: 'Free / Subscription',
        mapDiscovery: 'No map or restaurant pins',
        timestampedRefs: 'Spoken mentions only (easy to forget)',
        exports: 'In-app queues',
        bestFor: 'Listening to weekly food shows without needing a map of mentioned spots',
      },
    ],
    alternatives: [
      {
        name: 'Eater & The Infatuation',
        summary: 'Editorial dining publications with city restaurant maps and neighborhood guides.',
        whereItWins:
          'Frequent local dining coverage, hours, price tiers, and reservation tips for trendy new openings.',
        wherePodAtlasWins:
          'Adds the cultural and culinary backstory behind dishes and markets through long-form food podcasts, plus timestamped audio clips and KML exports you own.',
      },
      {
        name: 'Google Maps Saved Lists',
        summary: 'The default navigation map for saving restaurants and checking live hours.',
        whereItWins:
          'Live walking directions, opening hours, and photos when you are deciding where to eat right now.',
        wherePodAtlasWins:
          'Feeds your Google Maps workflow: export any PodAtlas city KML file into Google My Maps so every podcast-recommended market and eatery shows up with episode context.',
      },
      {
        name: 'Spotify & Apple Podcasts',
        summary: 'General podcast players for streaming culinary shows.',
        whereItWins:
          'Great for subscribing to your favorite food hosts on your commute.',
        wherePodAtlasWins:
          'Captures every restaurant, market, and cookbook mentioned on air and pins it to a city map so you never have to scrub back through an hour-long episode to find a name.',
      },
    ],
    faqs: [
      {
        question: 'How do I save restaurants mentioned on food podcasts to Google Maps?',
        answer:
          'Open any city page on PodAtlas and click the KML export button. You can import that free KML file directly into Google My Maps with every geocoded restaurant, market, and landmark already pinned.',
      },
      {
        question: 'Does PodAtlas only cover restaurant reviews or also food history?',
        answer:
          'Both. PodAtlas indexes culinary history, regional food culture, and travel-eating episodes—connecting dishes, markets, restaurants, and food books back to exact audio timestamps.',
      },
      {
        question: 'Can I jump straight to the moment a host talks about a specific dish or market?',
        answer:
          'Yes. Every extracted place and book on a PodAtlas city page includes a clickable timestamp that jumps the built-in audio player directly to that moment in the episode.',
      },
    ],
  },
];

export const COMPARISON_SLUGS = COMPARISON_GUIDES.map((g) => g.slug);

export function getComparisonBySlug(slug: string): ComparisonGuide | undefined {
  return COMPARISON_GUIDES.find((g) => g.slug === slug);
}
