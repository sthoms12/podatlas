import type { APIRoute } from 'astro';
import { COMPARISON_GUIDES } from '../lib/comparisons';
import {
  loadAllCitiesSync,
  loadAllCountriesSync,
  loadAllShowsSync,
} from '../lib/staticData';

export const GET: APIRoute = ({ site }) => {
  const baseUrl = (site?.toString() || 'https://podatlas.app').replace(/\/+$/, '');
  const cities = loadAllCitiesSync();
  const countries = loadAllCountriesSync();
  const shows = loadAllShowsSync();

  const totalEpisodes = cities.reduce((sum, c) => sum + c.episodes.length, 0);
  const totalBooks = cities.reduce((sum, c) => sum + c.books.length, 0);
  const totalPlaces = cities.reduce((sum, c) => sum + c.placesAndGear.length, 0);

  const plural = (n: number, singular: string, pluralForm = `${singular}s`) =>
    `${n} ${n === 1 ? singular : pluralForm}`;

  const lines: string[] = [
    '# PodAtlas',
    '',
    '> PodAtlas is an interactive 3D podcast world map and timestamped travel-media index connecting travel, history, food, and culture podcast episodes to the books, landmarks, restaurants, and gear mentioned on air, with free RSS podcast playlists and KML map exports.',
    '',
    `Current index: ${plural(cities.length, 'city', 'cities')} across ${plural(countries.length, 'country', 'countries')}, ${plural(shows.length, 'podcast show')}, ${plural(totalEpisodes, 'episode')}, ${plural(totalBooks, 'recommended book')}, and ${plural(totalPlaces, 'landmark, restaurant, and gear item')}.`,
    '',
    '## Core Pages',
    '',
    `- [PodAtlas Interactive World Map](${baseUrl}/): Explore travel, history, food, and culture podcasts pinned to destinations worldwide.`,
    `- [Best History Podcasts](${baseUrl}/history-podcasts): History podcast episodes, shows, and recommended books pinned to cities and empires worldwide.`,
    `- [Best Travel Podcasts](${baseUrl}/travel-podcasts): Travel podcast episodes, shows, and destination reading lists with free RSS and KML exports.`,
    `- [Best Food Podcasts](${baseUrl}/food-podcasts): Food and culinary history podcasts mapped to restaurants, markets, and dishes.`,
    `- [Best Travel Gear on Podcasts](${baseUrl}/gear): Field-tested travel gear recommended on air by podcast hosts with episode timestamps.`,
    `- [Best Travel & History Books on Podcasts](${baseUrl}/books): Global leaderboard of books recommended across indexed podcasts, ranked by cross-show consensus.`,
    `- [Road Trip & Flight Podcast Queue Builder](${baseUrl}/road-trip-podcasts): Build a custom 1, 2, 4, or 8-hour driving or flight podcast playlist with downloadable RSS feeds.`,
    `- [PodAtlas vs. Podcast Apps & Audio Guides](${baseUrl}/compare): Side-by-side comparisons of PodAtlas against Apple Podcasts, Spotify, VoiceMap, Listen Notes, History Hit, and Eater maps.`,
    ...COMPARISON_GUIDES.map(
      (guide) => `- [${guide.headline}](${baseUrl}/compare/${guide.slug}): ${guide.description}`
    ),
    `- [Changelog](${baseUrl}/changelog): Recent cities, shows, episodes, books, and product updates added to PodAtlas.`,
    `- [XML Sitemap](${baseUrl}/sitemap.xml): Complete list of all indexed country, city, and podcast show pages.`,
    `- [Cities GeoJSON](${baseUrl}/cities.geojson): Geographic coordinates and summary counts for all indexed cities.`,
    `- [Search Index JSON](${baseUrl}/search-index.json): Client-side search index covering cities, episodes, books, and places.`,
    '',
    '## Country Audio & Reading Guides',
    '',
    ...countries.map((country) => {
      const cityList = country.cities.map((c) => c.name).join(', ');
      return `- [${country.name} Podcasts & Reading Guide](${baseUrl}/country/${encodeURIComponent(country.slug)}): ${plural(country.episodes.length, 'episode')}, ${plural(country.books.length, 'book')}, and ${plural(country.placesAndGear.length, 'place')} across ${plural(country.cities.length, 'city', 'cities')} (${cityList}).`;
    }),
    '',
    '## City Podcast Maps & Guides',
    '',
    ...cities.map((city) => {
      const id = encodeURIComponent(city.id);
      return `- [${city.name}, ${city.country}](${baseUrl}/city/${id}): ${city.tagline} (${plural(city.episodes.length, 'episode')}, ${plural(city.books.length, 'book')}, ${plural(city.placesAndGear.length, 'place')}; [RSS](${baseUrl}/feeds/${id}.xml), [KML](${baseUrl}/maps/${id}.kml))`;
    }),
    '',
    '## Indexed Podcast Shows',
    '',
    ...shows.map((show) => {
      const cats = show.categories.join(', ');
      const cityNames = show.cities.map((c) => c.name).join(', ');
      return `- [${show.name}](${baseUrl}/show/${encodeURIComponent(show.slug)}): ${cats} — ${plural(show.episodes.length, 'episode')} and ${plural(show.books.length, 'book')} covering ${cityNames}.`;
    }),
    '',
    '## Optional',
    '',
    ...cities.map((city) => {
      const id = encodeURIComponent(city.id);
      return `- [${city.name}, ${city.country} Structured Data (JSON)](${baseUrl}/data/${id}.json): Raw episodes, timestamped mentions, books, and geocoded places.`;
    }),
    '',
  ];

  return new Response(lines.join('\n'), {
    status: 200,
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
    },
  });
};
