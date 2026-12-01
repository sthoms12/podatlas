import { describe, expect, it } from 'vitest';
import type { CityData } from '../types/podatlas';
import {
  buildRoadTripQueue,
  buildRoadTripRssXml,
  buildRoadTripText,
  flattenCitiesToRoadTripEpisodes,
  formatHoursMinutes,
} from '../lib/roadTripQueue';

const MOCK_CITIES: CityData[] = [
  {
    id: 'kyoto-japan',
    name: 'Kyoto',
    country: 'Japan',
    lat: 35.01,
    lon: 135.77,
    primaryCategory: 'History',
    tagline: 'Imperial capital.',
    episodes: [
      {
        id: 'ky-1',
        show: 'Show A',
        title: 'Kyoto History',
        category: 'History',
        audioUrl: 'https://example.com/ky-1.mp3',
        durationSec: 3600,
        publishedAt: '2026-09-14',
        summary: 'Edo Kyoto.',
        mentions: [],
      },
      {
        id: 'ky-2',
        show: 'Show A',
        title: 'Kyoto Part 2',
        category: 'History',
        audioUrl: '',
        durationSec: 3600,
        publishedAt: '2026-09-20',
        summary: 'More Kyoto.',
        mentions: [],
      },
    ],
    books: [],
    placesAndGear: [],
  },
  {
    id: 'rome-italy',
    name: 'Rome',
    country: 'Italy',
    lat: 41.9,
    lon: 12.49,
    primaryCategory: 'Food',
    tagline: 'Eternal city.',
    episodes: [
      {
        id: 'ro-1',
        show: 'Show B',
        title: 'Rome Markets',
        category: 'Food',
        audioUrl: 'https://example.com/ro-1.mp3',
        durationSec: 3000,
        publishedAt: '2026-10-01',
        summary: 'Testaccio food.',
        mentions: [],
      },
    ],
    books: [],
    placesAndGear: [],
  },
];

describe('roadTripQueue', () => {
  it('interleaves across shows and packs up to target duration', () => {
    const all = flattenCitiesToRoadTripEpisodes(MOCK_CITIES);
    const result = buildRoadTripQueue(all, { targetMinutes: 120, category: 'All' });
    expect(result.items).toHaveLength(2);
    expect(result.items[0].episode.show).toBe('Show A');
    expect(result.items[1].episode.show).toBe('Show B');
    expect(result.uniqueShows).toBe(2);
    expect(result.uniqueCities).toBe(2);
  });

  it('filters by category cleanly', () => {
    const all = flattenCitiesToRoadTripEpisodes(MOCK_CITIES);
    const result = buildRoadTripQueue(all, { targetMinutes: 120, category: 'Food' });
    expect(result.items).toHaveLength(1);
    expect(result.items[0].cityId).toBe('rome-italy');
  });

  it('builds valid road trip RSS XML and readable TXT summary', () => {
    const all = flattenCitiesToRoadTripEpisodes(MOCK_CITIES);
    const rss = buildRoadTripRssXml(all, '2 hr drive', 'https://podatlas.app');
    expect(rss).toContain('<rss version="2.0"');
    expect(rss).toContain('PodAtlas Road Trip Queue — 2 hr drive');
    expect(rss).toContain('<enclosure url="https://example.com/ky-1.mp3"');

    const txt = buildRoadTripText(all, '2 hr drive');
    expect(txt).toContain('PODATLAS ROAD TRIP & FLIGHT QUEUE — 2 HR DRIVE');
    expect(formatHoursMinutes(5400)).toBe('1h 30m');
  });
});
