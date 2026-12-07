import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  buildGlobalBooksLeaderboard,
  canonicalShowName,
  loadAllCitiesSync,
  loadAllCountriesSync,
  loadAllShowsSync,
  slugify,
} from '../lib/staticData';

function walkHtmlFiles(dir: string): string[] {
  if (!fs.existsSync(dir)) return [];
  const results: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkHtmlFiles(full));
    } else if (entry.isFile() && entry.name.endsWith('.html')) {
      results.push(full);
    }
  }
  return results;
}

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

  it('keeps public/sitemap.xml in parity with all city, country, and show hubs', () => {
    const sitemapPath = path.resolve(process.cwd(), 'public/sitemap.xml');
    const xml = fs.readFileSync(sitemapPath, 'utf-8');
    const locs = new Set(Array.from(xml.matchAll(/<loc>([^<]+)<\/loc>/g), (m) => m[1].trim()));

    for (const city of loadAllCitiesSync()) {
      expect(locs.has(`https://podatlas.app/city/${city.id}`), `Missing city in sitemap: ${city.id}`).toBe(true);
    }
    for (const country of loadAllCountriesSync()) {
      expect(
        locs.has(`https://podatlas.app/country/${country.slug}`),
        `Missing country in sitemap: ${country.slug}`
      ).toBe(true);
    }
    for (const show of loadAllShowsSync()) {
      expect(
        locs.has(`https://podatlas.app/show/${show.slug}`),
        `Missing show in sitemap: ${show.slug}`
      ).toBe(true);
    }
  });

  it('contains zero broken /city/, /country/, or /show/ internal links in built dist/ HTML', () => {
    const distDir = path.resolve(process.cwd(), 'dist');
    const htmlFiles = walkHtmlFiles(distDir);
    if (htmlFiles.length === 0) return;

    const validCityIds = new Set(loadAllCitiesSync().map((c) => c.id));
    const validCountrySlugs = new Set(loadAllCountriesSync().map((c) => c.slug));
    const validShowSlugs = new Set(loadAllShowsSync().map((s) => s.slug));

    const broken: string[] = [];
    for (const file of htmlFiles) {
      const html = fs.readFileSync(file, 'utf-8');
      const rel = path.relative(distDir, file);
      for (const match of html.matchAll(/href="(\/(?:city|country|show)\/[^"#?]*)"/g)) {
        const href = match[1];
        const [, kind, rawSlug] = href.split('/');
        const slug = decodeURIComponent(rawSlug || '');
        if (!slug) {
          broken.push(`${rel} -> ${href} (empty slug)`);
          continue;
        }
        if (kind === 'city' && !validCityIds.has(slug)) {
          broken.push(`${rel} -> ${href}`);
        } else if (kind === 'country' && !validCountrySlugs.has(slug)) {
          broken.push(`${rel} -> ${href}`);
        } else if (kind === 'show' && !validShowSlugs.has(slug)) {
          broken.push(`${rel} -> ${href}`);
        }
      }
    }
    expect(broken, `Broken internal links found:\n${broken.join('\n')}`).toEqual([]);
  });

  it('enforces noindex on 404, JSON-LD on hub pages, rel="sponsored" on affiliate links, and trailing slash on BreadcrumbList root', () => {
    const distDir = path.resolve(process.cwd(), 'dist');
    const htmlFiles = walkHtmlFiles(distDir);
    if (htmlFiles.length === 0) return;

    const notFoundHtml = fs.readFileSync(path.join(distDir, '404.html'), 'utf-8');
    expect(notFoundHtml).toContain('<meta name="robots" content="noindex, nofollow">');
    expect(notFoundHtml).not.toContain('<link rel="canonical"');

    for (const hub of ['books.html', 'road-trip-podcasts.html']) {
      const html = fs.readFileSync(path.join(distDir, hub), 'utf-8');
      expect(html, `${hub} missing JSON-LD`).toContain('application/ld+json');
    }

    const missingSponsored: string[] = [];
    const badBreadcrumbRoot: string[] = [];
    for (const file of htmlFiles) {
      const html = fs.readFileSync(file, 'utf-8');
      const rel = path.relative(distDir, file);
      for (const match of html.matchAll(/<a\b[^>]*href="https:\/\/(?:www\.)?(?:amazon\.com|bookshop\.org|viator\.com)[^"]*"[^>]*>/gi)) {
        const tag = match[0];
        if (!/rel="[^"]*\bsponsored\b[^"]*"/i.test(tag)) {
          missingSponsored.push(`${rel}: ${tag.slice(0, 120)}`);
        }
      }
      if (html.includes('"item":"https://podatlas.app"')) {
        badBreadcrumbRoot.push(rel);
      }
    }
    expect(missingSponsored, `Affiliate links missing rel="sponsored":\n${missingSponsored.slice(0, 5).join('\n')}`).toEqual([]);
    expect(badBreadcrumbRoot, `BreadcrumbList root missing trailing slash:\n${badBreadcrumbRoot.slice(0, 5).join('\n')}`).toEqual([]);
  });
});
