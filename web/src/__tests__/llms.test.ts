import { describe, expect, it } from 'vitest';
import type { APIContext } from 'astro';
import { GET } from '../pages/llms.txt';
import {
  loadAllCitiesSync,
  loadAllCountriesSync,
  loadAllShowsSync,
} from '../lib/staticData';

function makeContext(site?: URL): APIContext {
  return { site } as APIContext;
}

describe('GET /llms.txt', () => {
  it('returns HTTP 200 with text/plain UTF-8 header and llmstxt.org structure', async () => {
    const response = await GET(makeContext(new URL('https://podatlas.app')));
    expect(response.status).toBe(200);
    expect(response.headers.get('Content-Type')).toBe('text/plain; charset=utf-8');

    const body = await response.text();
    expect(body.startsWith('# PodAtlas\n')).toBe(true);
    expect(body).toContain('\n> PodAtlas is an interactive 3D podcast world map');
    expect(body).toContain('## Core Pages');
    expect(body).toContain('## Country Audio & Reading Guides');
    expect(body).toContain('## City Podcast Maps & Guides');
    expect(body).toContain('## Indexed Podcast Shows');
    expect(body).toContain('## Optional');
  });

  it('includes every seeded country, city, show, and export URL with https://podatlas.app base', async () => {
    const cities = loadAllCitiesSync();
    const countries = loadAllCountriesSync();
    const shows = loadAllShowsSync();

    expect(countries.length).toBeGreaterThanOrEqual(10);
    expect(cities.length).toBeGreaterThanOrEqual(10);
    expect(shows.length).toBeGreaterThanOrEqual(18);

    const response = await GET(makeContext(undefined));
    const body = await response.text();

    expect(body).toContain('https://podatlas.app/');
    expect(body).toContain('https://podatlas.app/history-podcasts');
    expect(body).toContain('https://podatlas.app/travel-podcasts');
    expect(body).toContain('https://podatlas.app/food-podcasts');
    expect(body).toContain('https://podatlas.app/gear');
    expect(body).toContain('https://podatlas.app/books');
    expect(body).toContain('https://podatlas.app/road-trip-podcasts');
    expect(body).toContain('https://podatlas.app/compare');
    expect(body).toContain('https://podatlas.app/compare/city-podcast-apps');
    expect(body).toContain('https://podatlas.app/compare/travel-podcast-apps');
    expect(body).toContain('https://podatlas.app/compare/history-podcast-apps');
    expect(body).toContain('https://podatlas.app/compare/food-podcast-apps');
    expect(body).toContain('https://podatlas.app/changelog');
    expect(body).toContain('https://podatlas.app/sitemap.xml');

    for (const country of countries) {
      expect(body).toContain(`https://podatlas.app/country/${encodeURIComponent(country.slug)}`);
    }

    for (const city of cities) {
      const id = encodeURIComponent(city.id);
      expect(body).toContain(`https://podatlas.app/city/${id}`);
      expect(body).toContain(`https://podatlas.app/feeds/${id}.xml`);
      expect(body).toContain(`https://podatlas.app/maps/${id}.kml`);
      expect(body).toContain(`https://podatlas.app/data/${id}.json`);
    }

    for (const show of shows) {
      expect(body).toContain(`https://podatlas.app/show/${encodeURIComponent(show.slug)}`);
    }
  });

  it('normalizes trailing slashes on custom site URLs', async () => {
    const response = await GET(makeContext(new URL('https://staging.podatlas.app/')));
    const body = await response.text();
    expect(body).toContain('https://staging.podatlas.app/sitemap.xml');
    expect(body).not.toContain('https://staging.podatlas.app//');
  });
});
