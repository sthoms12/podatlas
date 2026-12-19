import type { APIRoute } from 'astro';
import { COMPARISON_SLUGS } from '../lib/comparisons';
import {
  loadAllCitiesSync,
  loadAllCountriesSync,
  loadAllShowsSync,
  loadChangelogSync,
} from '../lib/staticData';

function latestIsoDate(dates: Array<string | undefined | null>, fallback: string): string {
  let best = '';
  for (const raw of dates) {
    if (!raw) continue;
    const match = raw.match(/^\d{4}-\d{2}-\d{2}/);
    if (match && match[0] > best) {
      best = match[0];
    }
  }
  return best || fallback;
}

export const GET: APIRoute = ({ site }) => {
  const baseUrl = (site?.toString() || 'https://podatlas.app').replace(/\/+$/, '');
  const cities = loadAllCitiesSync();
  const countries = loadAllCountriesSync();
  const shows = loadAllShowsSync();
  const changelog = loadChangelogSync();

  const allEpDates = cities.flatMap((c) => c.episodes.map((ep) => ep.publishedAt));
  const changelogDate = latestIsoDate(
    changelog.map((e) => e.date),
    latestIsoDate(allEpDates, new Date().toISOString().slice(0, 10))
  );
  const siteLastmod = latestIsoDate([changelogDate, ...allEpDates], changelogDate);

  const catLastmod = (category: string) =>
    latestIsoDate(
      cities.flatMap((c) =>
        c.episodes.filter((ep) => ep.category === category).map((ep) => ep.publishedAt)
      ),
      siteLastmod
    );

  const urls: Array<{ loc: string; lastmod: string; priority: string }> = [
    { loc: `${baseUrl}/`, lastmod: siteLastmod, priority: '1.0' },
    { loc: `${baseUrl}/history-podcasts`, lastmod: catLastmod('History'), priority: '0.9' },
    { loc: `${baseUrl}/travel-podcasts`, lastmod: catLastmod('Travel'), priority: '0.9' },
    { loc: `${baseUrl}/food-podcasts`, lastmod: catLastmod('Food'), priority: '0.9' },
    { loc: `${baseUrl}/books`, lastmod: siteLastmod, priority: '0.9' },
    { loc: `${baseUrl}/road-trip-podcasts`, lastmod: siteLastmod, priority: '0.9' },
    { loc: `${baseUrl}/gear`, lastmod: siteLastmod, priority: '0.8' },
    { loc: `${baseUrl}/compare`, lastmod: siteLastmod, priority: '0.8' },
    ...COMPARISON_SLUGS.map((slug) => ({
      loc: `${baseUrl}/compare/${slug}`,
      lastmod: siteLastmod,
      priority: '0.8',
    })),
    { loc: `${baseUrl}/changelog`, lastmod: changelogDate, priority: '0.6' },
    ...countries.map((c) => ({
      loc: `${baseUrl}/country/${encodeURIComponent(c.slug)}`,
      lastmod: latestIsoDate(
        c.episodes.map((e) => e.episode.publishedAt),
        siteLastmod
      ),
      priority: '0.9',
    })),
    ...cities.map((c) => ({
      loc: `${baseUrl}/city/${encodeURIComponent(c.id)}`,
      lastmod: latestIsoDate(
        c.episodes.map((ep) => ep.publishedAt),
        siteLastmod
      ),
      priority: '0.8',
    })),
    ...shows.map((s) => ({
      loc: `${baseUrl}/show/${encodeURIComponent(s.slug)}`,
      lastmod: latestIsoDate(
        s.episodes.map((e) => e.episode.publishedAt),
        siteLastmod
      ),
      priority: '0.7',
    })),
  ];

  const xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...urls.map(
      (u) =>
        `  <url><loc>${u.loc}</loc><lastmod>${u.lastmod}</lastmod><priority>${u.priority}</priority></url>`
    ),
    '</urlset>',
    '',
  ].join('\n');

  return new Response(xml, {
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
    },
  });
};
