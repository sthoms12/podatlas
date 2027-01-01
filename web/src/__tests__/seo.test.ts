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
    const lastmods = Array.from(xml.matchAll(/<lastmod>([^<]+)<\/lastmod>/g), (m) => m[1].trim());
    expect(lastmods.length).toBe(locs.size);
    for (const lm of lastmods) {
      expect(lm).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    }

    for (const core of [
      'https://podatlas.app/',
      'https://podatlas.app/history-podcasts',
      'https://podatlas.app/travel-podcasts',
      'https://podatlas.app/food-podcasts',
      'https://podatlas.app/books',
      'https://podatlas.app/road-trip-podcasts',
      'https://podatlas.app/gear',
      'https://podatlas.app/compare',
      'https://podatlas.app/compare/city-podcast-apps',
      'https://podatlas.app/compare/travel-podcast-apps',
      'https://podatlas.app/compare/history-podcast-apps',
      'https://podatlas.app/compare/food-podcast-apps',
      'https://podatlas.app/changelog',
    ]) {
      expect(locs.has(core), `Missing core hub in sitemap: ${core}`).toBe(true);
    }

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

  it('enforces noindex on 404, sitewide Organization JSON-LD, no deprecated FAQPage, rel="sponsored" on affiliate links, non-thin show pages, and trailing slash on BreadcrumbList root', () => {
    const distDir = path.resolve(process.cwd(), 'dist');
    const htmlFiles = walkHtmlFiles(distDir);
    if (htmlFiles.length === 0) return;

    const notFoundHtml = fs.readFileSync(path.join(distDir, '404.html'), 'utf-8');
    expect(notFoundHtml).toContain('<meta name="robots" content="noindex, nofollow">');
    expect(notFoundHtml).not.toContain('<link rel="canonical"');

    for (const hub of [
      'books.html',
      'road-trip-podcasts.html',
      'history-podcasts.html',
      'travel-podcasts.html',
      'food-podcasts.html',
      'gear.html',
      'compare.html',
      'compare/city-podcast-apps.html',
      'compare/travel-podcast-apps.html',
      'compare/history-podcast-apps.html',
      'compare/food-podcast-apps.html',
    ]) {
      const html = fs.readFileSync(path.join(distDir, hub), 'utf-8');
      expect(html, `${hub} missing JSON-LD`).toContain('application/ld+json');
    }

    const missingSponsored: string[] = [];
    const badBreadcrumbRoot: string[] = [];
    const thinShowPages: string[] = [];
    const missingOrganization: string[] = [];
    const deprecatedFaqPage: string[] = [];
    const leakedPersonalInfo: string[] = [];

    for (const file of htmlFiles) {
      const html = fs.readFileSync(file, 'utf-8');
      const rel = path.relative(distDir, file);
      if (rel !== '404.html' && !html.includes('"@type":"Organization"')) {
        missingOrganization.push(rel);
      }
      if (html.includes('"@type":"FAQPage"')) {
        deprecatedFaqPage.push(rel);
      }
      for (const ldMatch of html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/gi)) {
        const ldBody = ldMatch[1];
        if (/github\.com\/sthoms|@gmail\.com/i.test(ldBody)) {
          leakedPersonalInfo.push(rel);
        }
      }
      for (const match of html.matchAll(/<a\b[^>]*href="https:\/\/(?:www\.)?(?:amazon\.com|bookshop\.org|viator\.com)[^"]*"[^>]*>/gi)) {
        const tag = match[0];
        if (!/rel="[^"]*\bsponsored\b[^"]*"/i.test(tag)) {
          missingSponsored.push(`${rel}: ${tag.slice(0, 120)}`);
        }
      }
      if (html.includes('"item":"https://podatlas.app"')) {
        badBreadcrumbRoot.push(rel);
      }
      if (rel.startsWith('show' + path.sep)) {
        const bodyMatch = html.match(/<main[^>]*>([\s\S]*?)<\/main>/i);
        const text = (bodyMatch ? bodyMatch[1] : html)
          .replace(/<script[\s\S]*?<\/script>/gi, ' ')
          .replace(/<style[\s\S]*?<\/style>/gi, ' ')
          .replace(/<svg[\s\S]*?<\/svg>/gi, ' ')
          .replace(/<[^>]+>/g, ' ');
        const wordCount = text.trim().split(/\s+/).filter(Boolean).length;
        if (wordCount < 180) {
          thinShowPages.push(`${rel} (${wordCount} words)`);
        }
      }
    }
    expect(missingOrganization, `Indexable pages missing Organization JSON-LD:\n${missingOrganization.slice(0, 5).join('\n')}`).toEqual([]);
    expect(deprecatedFaqPage, `Pages still emitting deprecated FAQPage JSON-LD:\n${deprecatedFaqPage.slice(0, 5).join('\n')}`).toEqual([]);
    expect(leakedPersonalInfo, `Personal info found in JSON-LD:\n${leakedPersonalInfo.slice(0, 5).join('\n')}`).toEqual([]);
    expect(missingSponsored, `Affiliate links missing rel="sponsored":\n${missingSponsored.slice(0, 5).join('\n')}`).toEqual([]);
    expect(badBreadcrumbRoot, `BreadcrumbList root missing trailing slash:\n${badBreadcrumbRoot.slice(0, 5).join('\n')}`).toEqual([]);
    expect(thinShowPages, `Thin show pages (<180 words):\n${thinShowPages.join('\n')}`).toEqual([]);

    const zeroCountMetas: string[] = [];
    for (const file of htmlFiles) {
      const html = fs.readFileSync(file, 'utf-8');
      const rel = path.relative(distDir, file);
      const metaMatch = html.match(/<meta name="description" content="([^"]*)"/i);
      if (metaMatch && /\b0 (?:books?|landmarks?|places?)\b/i.test(metaMatch[1])) {
        zeroCountMetas.push(`${rel}: ${metaMatch[1]}`);
      }
    }
    expect(zeroCountMetas, `Pages with zero-count meta descriptions:\n${zeroCountMetas.slice(0, 5).join('\n')}`).toEqual([]);

    const egyptPath = path.join(distDir, 'country', 'egypt.html');
    if (fs.existsSync(egyptPath)) {
      const egyptHtml = fs.readFileSync(egyptPath, 'utf-8');
      expect(egyptHtml).toContain('Ancient Egypt');
    }
    const byzPath = path.join(distDir, 'show', 'the-history-of-byzantium.html');
    if (fs.existsSync(byzPath)) {
      const byzHtml = fs.readFileSync(byzPath, 'utf-8');
      expect(byzHtml).toContain('Podcast Map');
    }
  });
});
