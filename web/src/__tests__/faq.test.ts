import { describe, expect, it } from 'vitest';
import { buildCityFaqs, buildCountryFaqs, buildFaqJsonLd } from '../lib/faq';
import type { CityData } from '../types/podatlas';
import type { CountrySummary } from '../lib/staticData';

const SAMPLE_CITY: CityData = {
  id: 'rome-italy',
  name: 'Rome',
  country: 'Italy',
  lat: 41.9028,
  lon: 12.4964,
  primaryCategory: 'History',
  tagline: 'Ancient history and pasta.',
  episodes: [
    {
      id: 'ep-1',
      show: 'The Rest Is History',
      title: 'Julius Caesar',
      category: 'History',
      audioUrl: 'https://example.com/ep1.mp3',
      durationSec: 3200,
      publishedAt: '2026-01-01',
      summary: 'A deep dive into Rome.',
      mentions: [],
    },
  ],
  books: [
    {
      title: 'SPQR',
      author: 'Mary Beard',
      isbn: '9780871404237',
      episodeId: 'ep-1',
      show: 'The Rest Is History',
      timestampSec: 420,
      quote: 'Essential reading on Rome.',
    },
  ],
  placesAndGear: [
    {
      name: 'Pantheon',
      type: 'Landmark',
      note: 'Best-preserved Roman temple.',
      episodeId: 'ep-1',
      timestampSec: 900,
      lat: 41.8986,
      lon: 12.4769,
    },
  ],
};

describe('programmatic FAQ & FAQPage JSON-LD builders', () => {
  it('builds 3 city FAQs citing shows, books, and geocoded landmarks', () => {
    const faqs = buildCityFaqs(SAMPLE_CITY);
    expect(faqs).toHaveLength(3);
    expect(faqs[0].question).toContain('podcasts about Rome, Italy');
    expect(faqs[0].answer).toContain('The Rest Is History');
    expect(faqs[1].question).toContain('books set in Rome to read before visiting');
    expect(faqs[1].answer).toContain('"SPQR" by Mary Beard');
    expect(faqs[2].question).toContain('free self-guided audio tour map for Rome');
    expect(faqs[2].answer).toContain('1 geocoded landmarks');
  });

  it('builds 3 country FAQs and valid FAQPage JSON-LD', () => {
    const country: CountrySummary = {
      slug: 'italy',
      name: 'Italy',
      cities: [SAMPLE_CITY],
      episodes: [{ cityId: 'rome-italy', cityName: 'Rome', episode: SAMPLE_CITY.episodes[0] }],
      books: [{ cityId: 'rome-italy', cityName: 'Rome', book: SAMPLE_CITY.books[0] }],
      placesAndGear: [{ cityId: 'rome-italy', cityName: 'Rome', place: SAMPLE_CITY.placesAndGear[0] }],
      shows: ['The Rest Is History'],
    };

    const faqs = buildCountryFaqs(country);
    expect(faqs).toHaveLength(3);
    expect(faqs[0].question).toContain('podcasts about Italy');
    expect(faqs[2].answer).toContain('Rome');

    const schema = buildFaqJsonLd(faqs) as { '@type': string; mainEntity: Array<{ '@type': string }> };
    expect(schema['@type']).toBe('FAQPage');
    expect(schema.mainEntity).toHaveLength(3);
    expect(schema.mainEntity[0]['@type']).toBe('Question');
  });
});
