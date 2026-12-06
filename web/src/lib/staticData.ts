import fs from 'node:fs';
import path from 'node:path';
import type { CitiesGeoJSON, CityData } from '../types/podatlas';

const PUBLIC_DIR = path.resolve(process.cwd(), 'public');
const DATA_DIR = path.join(PUBLIC_DIR, 'data');

export function loadAllCitiesSync(): CityData[] {
  if (!fs.existsSync(DATA_DIR)) return [];
  const files = fs.readdirSync(DATA_DIR).filter((f) => f.endsWith('.json')).sort();
  return files.map((file) => {
    const raw = fs.readFileSync(path.join(DATA_DIR, file), 'utf-8');
    return JSON.parse(raw) as CityData;
  });
}

export function loadCityBySlugSync(slug: string): CityData | null {
  const filePath = path.join(DATA_DIR, `${slug}.json`);
  if (!fs.existsSync(filePath)) return null;
  return JSON.parse(fs.readFileSync(filePath, 'utf-8')) as CityData;
}

export function loadCitiesGeoJsonSync(): CitiesGeoJSON {
  const filePath = path.join(PUBLIC_DIR, 'cities.geojson');
  if (!fs.existsSync(filePath)) {
    return { type: 'FeatureCollection', features: [] };
  }
  return JSON.parse(fs.readFileSync(filePath, 'utf-8')) as CitiesGeoJSON;
}

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export interface CountryEpisodeItem {
  cityId: string;
  cityName: string;
  episode: CityData['episodes'][number];
}

export interface CountryBookItem {
  cityId: string;
  cityName: string;
  book: CityData['books'][number];
}

export interface CountryPlaceItem {
  cityId: string;
  cityName: string;
  place: CityData['placesAndGear'][number];
}

export interface CountrySummary {
  slug: string;
  name: string;
  cities: CityData[];
  episodes: CountryEpisodeItem[];
  books: CountryBookItem[];
  placesAndGear: CountryPlaceItem[];
  shows: string[];
}

export interface ShowSummary {
  slug: string;
  name: string;
  categories: string[];
  cities: Array<{ id: string; name: string; country: string }>;
  episodes: CountryEpisodeItem[];
  books: CountryBookItem[];
  placesAndGear: CountryPlaceItem[];
}

const SHOW_NAME_ALIASES: Record<string, string> = {
  'history of byzantium': 'The History of Byzantium',
};

export function canonicalShowName(showName: string): string {
  const trimmed = showName.trim();
  if (!trimmed) return '';
  return SHOW_NAME_ALIASES[trimmed.toLowerCase()] ?? trimmed;
}

export function loadAllCountriesSync(): CountrySummary[] {
  const cities = loadAllCitiesSync();
  const bySlug = new Map<string, CountrySummary>();

  for (const city of cities) {
    const slug = slugify(city.country);
    if (!slug) continue;
    let entry = bySlug.get(slug);
    if (!entry) {
      entry = {
        slug,
        name: city.country,
        cities: [],
        episodes: [],
        books: [],
        placesAndGear: [],
        shows: [],
      };
      bySlug.set(slug, entry);
    }
    entry.cities.push(city);
    const epShowById = new Map<string, string>();
    for (const episode of city.episodes) {
      const normalizedShow = canonicalShowName(episode.show);
      epShowById.set(episode.id, normalizedShow);
      entry.episodes.push({
        cityId: city.id,
        cityName: city.name,
        episode: normalizedShow === episode.show ? episode : { ...episode, show: normalizedShow },
      });
    }
    for (const book of city.books) {
      const resolvedShow = epShowById.get(book.episodeId) || canonicalShowName(book.show);
      const normalizedBook =
        resolvedShow && resolvedShow !== book.show ? { ...book, show: resolvedShow } : book;
      entry.books.push({ cityId: city.id, cityName: city.name, book: normalizedBook });
    }
    for (const place of city.placesAndGear) {
      entry.placesAndGear.push({ cityId: city.id, cityName: city.name, place });
    }
  }

  for (const entry of bySlug.values()) {
    const seenShows = new Set<string>();
    for (const item of entry.episodes) {
      seenShows.add(item.episode.show);
    }
    entry.shows = Array.from(seenShows).sort((a, b) => a.localeCompare(b));
  }

  return Array.from(bySlug.values()).sort((a, b) => a.name.localeCompare(b.name));
}

export function loadAllShowsSync(): ShowSummary[] {
  const cities = loadAllCitiesSync();
  const bySlug = new Map<
    string,
    {
      slug: string;
      name: string;
      categorySet: Set<string>;
      cityMap: Map<string, { id: string; name: string; country: string }>;
      episodes: CountryEpisodeItem[];
      books: CountryBookItem[];
      placesAndGear: CountryPlaceItem[];
    }
  >();

  const ensureShow = (showName: string) => {
    const canonical = canonicalShowName(showName);
    const slug = slugify(canonical);
    if (!slug) return null;
    let entry = bySlug.get(slug);
    if (!entry) {
      entry = {
        slug,
        name: canonical,
        categorySet: new Set<string>(),
        cityMap: new Map(),
        episodes: [],
        books: [],
        placesAndGear: [],
      };
      bySlug.set(slug, entry);
    }
    return entry;
  };

  for (const city of cities) {
    const epShowById = new Map<string, string>();
    for (const ep of city.episodes) {
      const canonical = canonicalShowName(ep.show);
      epShowById.set(ep.id, canonical);
      const entry = ensureShow(canonical);
      if (!entry) continue;
      entry.categorySet.add(ep.category);
      entry.cityMap.set(city.id, { id: city.id, name: city.name, country: city.country });
      entry.episodes.push({
        cityId: city.id,
        cityName: city.name,
        episode: canonical === ep.show ? ep : { ...ep, show: canonical },
      });
    }
    for (const book of city.books) {
      const canonicalShow = epShowById.get(book.episodeId) || canonicalShowName(book.show);
      const showNames = book.mentionedByShows?.length
        ? Array.from(
            new Set([canonicalShow, ...book.mentionedByShows.map((s) => canonicalShowName(s))])
          )
        : [canonicalShow];
      for (const showName of showNames) {
        const entry = bySlug.get(slugify(showName));
        if (!entry) continue;
        entry.cityMap.set(city.id, { id: city.id, name: city.name, country: city.country });
        entry.books.push({ cityId: city.id, cityName: city.name, book });
      }
    }
    for (const place of city.placesAndGear) {
      const canonicalShow = epShowById.get(place.episodeId) || canonicalShowName(place.show || '');
      const showNames = place.mentionedByShows?.length
        ? Array.from(
            new Set([
              ...(canonicalShow ? [canonicalShow] : []),
              ...place.mentionedByShows.map((s) => canonicalShowName(s)),
            ])
          )
        : canonicalShow
          ? [canonicalShow]
          : [];
      for (const showName of showNames) {
        const entry = bySlug.get(slugify(showName));
        if (!entry) continue;
        entry.cityMap.set(city.id, { id: city.id, name: city.name, country: city.country });
        entry.placesAndGear.push({ cityId: city.id, cityName: city.name, place });
      }
    }
  }

  return Array.from(bySlug.values())
    .filter((entry) => entry.episodes.length > 0)
    .map((entry) => ({
      slug: entry.slug,
      name: entry.name,
      categories: Array.from(entry.categorySet).sort(),
      cities: Array.from(entry.cityMap.values()).sort((a, b) => a.name.localeCompare(b.name)),
      episodes: entry.episodes,
      books: entry.books,
      placesAndGear: entry.placesAndGear,
    }))
    .sort((a, b) => b.episodes.length - a.episodes.length || a.name.localeCompare(b.name));
}

export interface GlobalBookEntry {
  key: string;
  title: string;
  author: string;
  isbn?: string | null;
  openLibraryKey?: string | null;
  quote: string;
  endorsement: 'strong_rec' | 'casual_mention';
  mentionCount: number;
  uniqueShowCount: number;
  mentionedByShows: string[];
  cities: Array<{ id: string; name: string; country: string }>;
  primaryCityId: string;
  primaryEpisodeId: string;
  timestampSec: number;
}

export function getBookCoverUrl(isbn?: string | null): string | null {
  if (!isbn) return null;
  const cleaned = isbn.replace(/[^0-9Xx]/g, '');
  return cleaned ? `https://covers.openlibrary.org/b/isbn/${cleaned}-M.jpg?default=false` : null;
}

export function buildGlobalBooksLeaderboard(cities: CityData[]): GlobalBookEntry[] {
  const validShowSlugs = new Set<string>();
  for (const city of cities) {
    for (const ep of city.episodes) {
      validShowSlugs.add(slugify(canonicalShowName(ep.show)));
    }
  }

  const groups = new Map<
    string,
    {
      lead: CityData['books'][number];
      leadCity: CityData;
      shows: Set<string>;
      cities: Map<string, { id: string; name: string; country: string }>;
      mentionCount: number;
      endorsement: 'strong_rec' | 'casual_mention';
      isbn?: string | null;
      openLibraryKey?: string | null;
    }
  >();

  for (const city of cities) {
    const cityRef = { id: city.id, name: city.name, country: city.country };
    const epShowById = new Map<string, string>();
    for (const ep of city.episodes) {
      epShowById.set(ep.id, canonicalShowName(ep.show));
    }
    for (const book of city.books) {
      if (book.source === 'wikidata') continue;
      const key =
        book.openLibraryKey?.trim().toLowerCase() ||
        book.isbn?.replace(/[^0-9Xx]/g, '').toLowerCase() ||
        `${slugify(book.title)}|${slugify(book.author)}`;
      const epShow = epShowById.get(book.episodeId);
      const rawShows =
        book.mentionedByShows && book.mentionedByShows.length > 0
          ? book.mentionedByShows.map((s) => {
              const canon = canonicalShowName(s);
              return validShowSlugs.has(slugify(canon)) ? canon : epShow || canon;
            })
          : epShow
            ? [epShow]
            : book.show
              ? [canonicalShowName(book.show)]
              : [];
      const bookShows = Array.from(new Set(rawShows.filter(Boolean)));
      const existing = groups.get(key);
      if (!existing) {
        groups.set(key, {
          lead: book,
          leadCity: city,
          shows: new Set(bookShows),
          cities: new Map([[city.id, cityRef]]),
          mentionCount: Math.max(1, book.mentionCount ?? 1),
          endorsement: book.endorsement ?? 'strong_rec',
          isbn: book.isbn,
          openLibraryKey: book.openLibraryKey,
        });
      } else {
        for (const s of bookShows) existing.shows.add(s);
        existing.cities.set(city.id, cityRef);
        existing.mentionCount += Math.max(1, book.mentionCount ?? 1);
        if ((book.endorsement ?? 'strong_rec') === 'strong_rec') {
          existing.endorsement = 'strong_rec';
        }
        if (!existing.isbn && book.isbn) existing.isbn = book.isbn;
        if (!existing.openLibraryKey && book.openLibraryKey) {
          existing.openLibraryKey = book.openLibraryKey;
        }
        if (book.quote.length > existing.lead.quote.length) {
          existing.lead = book;
          existing.leadCity = city;
        }
      }
    }
  }

  const entries: GlobalBookEntry[] = [];
  for (const [key, g] of groups.entries()) {
    const mentionedByShows = Array.from(g.shows);
    const uniqueShowCount = Math.max(mentionedByShows.length, g.lead.uniqueShowCount ?? 1, 1);
    entries.push({
      key,
      title: g.lead.title,
      author: g.lead.author,
      isbn: g.isbn ?? null,
      openLibraryKey: g.openLibraryKey ?? null,
      quote: g.lead.quote,
      endorsement: g.endorsement,
      mentionCount: g.mentionCount,
      uniqueShowCount,
      mentionedByShows,
      cities: Array.from(g.cities.values()),
      primaryCityId: g.leadCity.id,
      primaryEpisodeId: g.lead.episodeId,
      timestampSec: g.lead.timestampSec,
    });
  }

  return entries.sort((a, b) => {
    if (b.uniqueShowCount !== a.uniqueShowCount) return b.uniqueShowCount - a.uniqueShowCount;
    const aStrong = a.endorsement === 'strong_rec' ? 0 : 1;
    const bStrong = b.endorsement === 'strong_rec' ? 0 : 1;
    if (aStrong !== bStrong) return aStrong - bStrong;
    if (b.mentionCount !== a.mentionCount) return b.mentionCount - a.mentionCount;
    return a.title.localeCompare(b.title);
  });
}

export interface ChangelogLink {
  label: string;
  href: string;
}

export interface ChangelogEntry {
  date: string;
  kind: 'data' | 'feature';
  title: string;
  summary: string;
  links?: ChangelogLink[];
}

export function loadChangelogSync(): ChangelogEntry[] {
  const filePath = path.join(PUBLIC_DIR, 'changelog.json');
  if (!fs.existsSync(filePath)) return [];
  try {
    const parsed = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
    return Array.isArray(parsed) ? (parsed as ChangelogEntry[]) : [];
  } catch {
    return [];
  }
}
