import { describe, expect, it } from 'vitest';
import type { CityData } from '../types/podatlas';
import { buildGlobalBooksLeaderboard } from '../lib/staticData';

const MOCK_CITIES: CityData[] = [
  {
    id: 'kyoto-japan',
    name: 'Kyoto',
    country: 'Japan',
    lat: 35.01,
    lon: 135.77,
    primaryCategory: 'History',
    tagline: 'Former imperial capital.',
    episodes: [],
    books: [
      {
        title: 'Kyoto: A Cultural History',
        author: 'John Dougill',
        isbn: '9780195301380',
        episodeId: 'ky-1',
        show: 'History of Japan Podcast',
        timestampSec: 840,
        quote: 'Best primer.',
        endorsement: 'strong_rec',
        uniqueShowCount: 2,
        mentionedByShows: ['History of Japan Podcast', 'Zero to Travel'],
      },
    ],
    placesAndGear: [],
  },
  {
    id: 'lisbon-portugal',
    name: 'Lisbon',
    country: 'Portugal',
    lat: 38.72,
    lon: -9.14,
    primaryCategory: 'Travel',
    tagline: 'Tile-covered hills.',
    episodes: [],
    books: [
      {
        title: 'The Last Day',
        author: 'Nicholas Shrady',
        isbn: '9780143114604',
        episodeId: 'li-1',
        show: 'The Rest Is History',
        timestampSec: 500,
        quote: 'Great 1755 history.',
        endorsement: 'casual_mention',
        uniqueShowCount: 1,
        mentionedByShows: ['The Rest Is History'],
      },
    ],
    placesAndGear: [],
  },
];

describe('buildGlobalBooksLeaderboard', () => {
  it('ranks books globally by cross-show consensus and endorsement', () => {
    const books = buildGlobalBooksLeaderboard(MOCK_CITIES);
    expect(books).toHaveLength(2);
    expect(books[0].title).toBe('Kyoto: A Cultural History');
    expect(books[0].uniqueShowCount).toBe(2);
    expect(books[1].title).toBe('The Last Day');
  });

  it('excludes wikidata cold-start books from the podcast leaderboard', () => {
    const withWikidata: CityData[] = [
      ...MOCK_CITIES,
      {
        id: 'athens-greece',
        name: 'Athens',
        country: 'Greece',
        lat: 37.98,
        lon: 23.72,
        primaryCategory: 'Travel',
        tagline: 'Rebetiko and ruins.',
        episodes: [],
        books: [
          {
            title: 'Asterix at the Olympic Games',
            author: 'René Goscinny',
            source: 'wikidata',
            episodeId: '',
            show: '',
            timestampSec: 0,
            quote: 'Set in Athens (Wikidata narrative location).',
            endorsement: 'casual_mention',
            mentionedByShows: [],
          },
        ],
        placesAndGear: [],
      },
    ];
    const books = buildGlobalBooksLeaderboard(withWikidata);
    expect(books).toHaveLength(2);
    expect(books.map((b) => b.title)).not.toContain('Asterix at the Olympic Games');
  });
});
