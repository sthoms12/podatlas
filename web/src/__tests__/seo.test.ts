import { describe, expect, it } from 'vitest';
import {
  buildGlobalBooksLeaderboard,
  canonicalShowName,
  loadAllCitiesSync,
  loadAllCountriesSync,
  loadAllShowsSync,
  slugify,
} from '../lib/staticData';

describe('SEO data integrity', () => {
  it('canonicalizes known duplicate show name aliases', () => {
    expect(canonicalShowName('History of Byzantium')).toBe('The History of Byzantium');
    expect(canonicalShowName('The History of Byzantium')).toBe('The History of Byzantium');
    expect(canonicalShowName('  The Rest Is History  ')).toBe('The Rest Is History');
  });

  it('produces unique show slugs without duplicate Byzantium entries', () => {
    const shows = loadAllShowsSync();
    const slugs = shows.map((s) => s.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    expect(slugs).not.toContain('history-of-byzantium');
    expect(slugs).toContain('the-history-of-byzantium');
  });

  it('resolves every book show link on country and books pages to an existing show slug', () => {
    const validShowSlugs = new Set(loadAllShowsSync().map((s) => s.slug));
    const countries = loadAllCountriesSync();
    for (const country of countries) {
      for (const { book } of country.books) {
        if (!book.show || book.source === 'wikidata') continue;
        expect(validShowSlugs.has(slugify(book.show)), `Missing show slug for "${book.show}"`).toBe(
          true
        );
      }
    }

    const leaderboard = buildGlobalBooksLeaderboard(loadAllCitiesSync());
    for (const entry of leaderboard) {
      for (const showName of entry.mentionedByShows) {
        expect(
          validShowSlugs.has(slugify(showName)),
          `Missing leaderboard show slug for "${showName}"`
        ).toBe(true);
      }
    }
  });
});
