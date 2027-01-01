import { fitMetaDescription, fitTitle } from './format';
import type { CategorySummary, CountrySummary, ShowSummary } from './staticData';
import type { Category, CityData } from '../types/podatlas';

const plural = (n: number, singular: string, pluralForm = `${singular}s`): string =>
  `${n} ${n === 1 ? singular : pluralForm}`;

function joinNatural(items: string[]): string {
  if (items.length === 0) return '';
  if (items.length === 1) return items[0];
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(', ')}, and ${items[items.length - 1]}`;
}

function uniqueShowNames(episodes: Array<{ show: string }>, limit = 3): string[] {
  const counts = new Map<string, number>();
  for (const ep of episodes) {
    const name = ep.show?.trim();
    if (!name) continue;
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  return Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([name]) => name);
}

function buildExtrasPhrase(bookCount: number, placeCount: number): string {
  const parts: string[] = [];
  if (bookCount > 0) parts.push(plural(bookCount, 'book'));
  if (placeCount > 0) parts.push(plural(placeCount, 'landmark'));
  return joinNatural(parts);
}

export function buildCitySeoCopy(city: CityData): {
  title: string;
  description: string;
  answerSummary: string;
} {
  const titleBase =
    city.books.length > 0
      ? `Best ${city.name} Podcasts — Audio Guide & Books`
      : `Best ${city.name} Podcasts — Mapped Audio Guide`;
  const title = fitTitle(titleBase, ' | PodAtlas', 60);

  const extras = buildExtrasPhrase(city.books.length, city.placesAndGear.length);
  const rawDesc = extras
    ? `Listen to ${plural(city.episodes.length, 'curated podcast')} about ${city.name}, ${city.country}, plus ${extras} & free RSS/KML maps.`
    : `Listen to ${plural(city.episodes.length, 'curated podcast')} about ${city.name}, ${city.country}, with interactive Story Maps & free RSS/KML exports.`;
  const description = fitMetaDescription(rawDesc, 155);

  const topShows = uniqueShowNames(city.episodes, 3);
  const showsClause = topShows.length > 0 ? `, featuring ${joinNatural(topShows)}` : '';
  const extrasClause = extras ? ` paired with ${extras}` : '';
  const answerSummary = `PodAtlas maps ${plural(city.episodes.length, 'curated podcast episode')} about ${city.name}${showsClause}${extrasClause}—ready to stream with timestamps or export as free RSS and Google Maps KML.`;

  return { title, description, answerSummary };
}

export function buildCountrySeoCopy(country: CountrySummary): {
  title: string;
  description: string;
  answerSummary: string;
} {
  const isEgypt = country.slug === 'egypt';
  const titleBase = isEgypt
    ? 'Best Podcasts About Egypt & Ancient Egypt'
    : country.books.length > 0
      ? `Best Podcasts & Books About ${country.name}`
      : `Best Podcasts About ${country.name} — Mapped Guide`;
  const title = fitTitle(titleBase, ' | PodAtlas', 60);

  const cityNames = country.cities.slice(0, 4).map((c) => c.name);
  const cityList = cityNames.length > 0 ? ` across ${joinNatural(cityNames)}` : '';
  const extras = buildExtrasPhrase(country.books.length, country.placesAndGear.length);

  const rawDesc = isEgypt
    ? `Listen to ${plural(country.episodes.length, 'curated podcast')} about Ancient Egypt and modern ${country.name}${extras ? `, mapped to ${extras}` : ''} on PodAtlas's interactive 3D world map.`
    : `Explore ${plural(country.episodes.length, 'curated podcast')} about ${country.name}${extras ? `, plus ${extras}` : ''}${cityList} on PodAtlas's interactive world map.`;
  const description = fitMetaDescription(rawDesc, 155);

  const topShows = uniqueShowNames(
    country.episodes.map((e) => e.episode),
    3
  );
  const showLead =
    topShows.length > 0
      ? isEgypt
        ? `Start with ${joinNatural(topShows)} for deep coverage of Ancient Egypt and modern ${country.name}`
        : `Top picks include ${joinNatural(topShows)}`
      : `Explore ${plural(country.episodes.length, 'curated podcast episode')} about ${country.name}`;
  const detailParts: string[] = [
    plural(country.episodes.length, 'mapped episode'),
    plural(country.cities.length, 'city', 'cities'),
  ];
  if (country.books.length > 0) detailParts.push(plural(country.books.length, 'recommended book'));
  if (country.placesAndGear.length > 0) {
    detailParts.push(plural(country.placesAndGear.length, 'pinned landmark'));
  }

  const answerSummary = `${showLead}, covering ${joinNatural(detailParts)} you can browse on the 3D globe or export as free RSS and KML.`;

  return { title, description, answerSummary };
}

export function buildShowSeoCopy(show: ShowSummary): {
  title: string;
  description: string;
  answerSummary: string;
} {
  const isByzantium = show.slug === 'the-history-of-byzantium';
  const hasPodcastWord = /\bpodcast\b/i.test(show.name);
  const titleBase = isByzantium
    ? 'The History of Byzantium Podcast Map & Episodes'
    : hasPodcastWord
      ? `${show.name} — Episodes & Cities`
      : `${show.name} Podcast — Episodes & Cities`;
  const title = fitTitle(titleBase, ' | PodAtlas', 60);

  const cityNames = show.cities.slice(0, 4).map((c) => c.name);
  const cityList = cityNames.length > 0 ? ` across ${joinNatural(cityNames)}` : '';
  const extras = buildExtrasPhrase(show.books.length, show.placesAndGear.length);

  const rawDesc = isByzantium
    ? `Explore ${plural(show.episodes.length, 'mapped episode')} of ${show.name} on PodAtlas's interactive 3D world map${cityList}${extras ? `, plus ${extras}` : ''}.`
    : `Explore ${show.name}: ${plural(show.episodes.length, 'mapped episode')}${cityList}${extras ? `, plus ${extras}` : ''} on PodAtlas's interactive world map.`;
  const description = fitMetaDescription(rawDesc, 155);

  const extrasClause = extras ? ` along with ${extras}` : '';
  const answerSummary = `Browse ${plural(show.episodes.length, 'mapped episode')} of ${show.name} pinned to ${plural(show.cities.length, 'historic and travel destination')}${cityNames.length > 0 ? ` (including ${joinNatural(cityNames)})` : ''}${extrasClause}, with direct streaming links and timestamps.`;

  return { title, description, answerSummary };
}

export function buildCategorySeoCopy(
  category: Category,
  summary: CategorySummary
): {
  description: string;
  answerSummary: string;
} {
  const catLower = category.toLowerCase();
  const booksClause =
    summary.books.length > 0
      ? `, with ${plural(summary.books.length, 'recommended book')} and interactive Story Maps.`
      : ', with interactive Story Maps and free RSS/KML exports.';
  const description = fitMetaDescription(
    `Explore ${plural(summary.episodes.length, `${catLower} podcast episode`)} across ${plural(summary.shows.length, 'show')} and ${plural(summary.cities.length, 'city', 'cities')}${booksClause}`,
    155
  );

  const topShows = summary.shows.slice(0, 4).map((s) => s.name);
  const showsClause = topShows.length > 0 ? `—including ${joinNatural(topShows)}—` : ' ';
  const booksSummary =
    summary.books.length > 0
      ? `each linked to ${plural(summary.books.length, 'recommended book')} and interactive Story Maps.`
      : 'each linked to exact geographic pins and interactive Story Maps.';
  const answerSummary = `Explore ${plural(summary.episodes.length, `${catLower} podcast episode`)} across ${plural(summary.shows.length, 'show')} and ${plural(summary.cities.length, 'city', 'cities')}${showsClause}${booksSummary}`;

  return { description, answerSummary };
}
