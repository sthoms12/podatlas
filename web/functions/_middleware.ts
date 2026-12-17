import { fetchWall, wallToHtml } from '@submitator/badges';

interface HTMLRewriterElement {
  setInnerContent: (content: string, options?: { html?: boolean }) => void;
  remove: () => void;
}

declare class HTMLRewriter {
  on(selector: string, handlers: { element?: (element: HTMLRewriterElement) => void }): HTMLRewriter;
  transform(response: Response): Response;
}

interface PagesContext {
  request: Request;
  env: {
    ASSETS: {
      fetch: (input: RequestInfo | URL) => Promise<Response>;
    };
  };
  next: () => Promise<Response>;
}

const SUBMITATOR_PROJECT_ID = 'b79e7068-86a3-4167-8e1c-98891efc3bcc';

const LINK_HEADER =
  '</llms.txt>; rel="describedby"; type="text/plain", ' +
  '</.well-known/api-catalog>; rel="api-catalog"; type="application/linkset+json", ' +
  '</.well-known/agent-skills/index.json>; rel="https://agentskills.io/rel/index"; type="application/json", ' +
  '</sitemap.xml>; rel="sitemap"; type="application/xml"';

function prefersMarkdown(acceptHeader: string | null): boolean {
  if (!acceptHeader) return false;
  const lower = acceptHeader.toLowerCase();
  return lower.includes('text/markdown');
}

function estimateTokens(text: string): string {
  return String(Math.max(1, Math.ceil(text.length / 4)));
}

function formatTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function renderCityMarkdown(city: {
  id: string;
  name: string;
  country: string;
  tagline: string;
  episodes: Array<{ show: string; title: string; category: string; summary: string; audioUrl?: string }>;
  books: Array<{ title: string; author: string; isbn?: string | null; show: string; timestampSec: number; quote?: string }>;
  placesAndGear: Array<{ name: string; type: string; note: string; timestampSec: number }>;
}): string {
  const lines: string[] = [
    `# ${city.name}, ${city.country} — PodAtlas`,
    '',
    `> ${city.tagline}`,
    '',
    `- **Canonical URL:** https://podatlas.app/city/${city.id}`,
    `- **Playable RSS Feed:** https://podatlas.app/feeds/${city.id}.xml`,
    `- **Google My Maps KML:** https://podatlas.app/maps/${city.id}.kml`,
    `- **Raw JSON:** https://podatlas.app/data/${city.id}.json`,
    '',
    `## Podcast Episodes (${city.episodes.length})`,
    '',
    ...city.episodes.map(
      (ep) => `- **${ep.title}** (*${ep.show}*, ${ep.category}) — ${ep.summary}`
    ),
    '',
  ];

  if (city.books.length > 0) {
    lines.push(`## Books Mentioned (${city.books.length})`, '');
    for (const b of city.books) {
      const isbnPart = b.isbn ? ` (ISBN: ${b.isbn})` : '';
      const quotePart = b.quote ? ` — "${b.quote}"` : '';
      lines.push(
        `- **${b.title}** by ${b.author}${isbnPart} — mentioned on *${b.show}* at ${formatTime(b.timestampSec)}${quotePart}`
      );
    }
    lines.push('');
  }

  if (city.placesAndGear.length > 0) {
    lines.push(`## Landmarks, Food & Gear (${city.placesAndGear.length})`, '');
    for (const p of city.placesAndGear) {
      lines.push(`- **[${p.type}] ${p.name}** (${formatTime(p.timestampSec)}) — ${p.note}`);
    }
    lines.push('');
  }

  return lines.join('\n');
}

function htmlToSimpleMarkdown(html: string, url: string): string {
  const titleMatch = html.match(/<title>(.*?)<\/title>/i);
  const descMatch = html.match(/<meta\s+name="description"\s+content="(.*?)"/i);
  const mainMatch = html.match(/<main[^>]*>([\s\S]*?)<\/main>/i);
  const bodyHtml = mainMatch ? mainMatch[1] : html;

  const cleaned = bodyHtml
    .replace(/<script[\s\S]*?<\/script>/gi, '')
    .replace(/<style[\s\S]*?<\/style>/gi, '')
    .replace(/<svg[\s\S]*?<\/svg>/gi, '')
    .replace(/<h1[^>]*>([\s\S]*?)<\/h1>/gi, '\n# $1\n')
    .replace(/<h2[^>]*>([\s\S]*?)<\/h2>/gi, '\n## $1\n')
    .replace(/<h3[^>]*>([\s\S]*?)<\/h3>/gi, '\n### $1\n')
    .replace(/<li[^>]*>([\s\S]*?)<\/li>/gi, '\n- $1')
    .replace(/<p[^>]*>([\s\S]*?)<\/p>/gi, '\n$1\n')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  const header: string[] = [];
  if (titleMatch) header.push(`# ${titleMatch[1].replace(/&amp;/g, '&')}`, '');
  if (descMatch) header.push(`> ${descMatch[1].replace(/&amp;/g, '&')}`, '');
  header.push(`Source: ${url}`, '');
  return `${header.join('\n')}${cleaned}\n`;
}

export async function onRequest(context: PagesContext): Promise<Response> {
  const { request, env, next } = context;
  const url = new URL(request.url);

  // Consolidate www host onto canonical apex domain to prevent duplicate indexing
  if (url.hostname === 'www.podatlas.app') {
    const canonical = new URL(url.pathname + url.search, 'https://podatlas.app');
    return Response.redirect(canonical.toString(), 301);
  }

  const pathname = url.pathname;

  // Skip static files / well-known / feeds / maps / assets / analytics proxy
  if (
    pathname.startsWith('/_a/') ||
    pathname.startsWith('/_astro/') ||
    pathname.startsWith('/.well-known/') ||
    pathname.startsWith('/data/') ||
    pathname.startsWith('/feeds/') ||
    pathname.startsWith('/maps/') ||
    /\.(?:xml|json|txt|jpg|jpeg|png|webp|svg|ico|css|js|kml|geojson)$/i.test(pathname)
  ) {
    return next();
  }

  if ((request.method === 'GET' || request.method === 'HEAD') && prefersMarkdown(request.headers.get('Accept'))) {
    let markdown: string | null = null;

    if (pathname === '/' || pathname === '/index.html') {
      const llmsRes = await env.ASSETS.fetch(new URL('/llms.txt', url.origin));
      if (llmsRes.ok) {
        markdown = await llmsRes.text();
      }
    } else if (pathname.startsWith('/city/')) {
      const slug = pathname.slice('/city/'.length).replace(/\/+$/, '').replace(/\.html$/, '');
      if (slug) {
        const jsonRes = await env.ASSETS.fetch(new URL(`/data/${encodeURIComponent(slug)}.json`, url.origin));
        if (jsonRes.ok) {
          const city = await jsonRes.json();
          markdown = renderCityMarkdown(city);
        }
      }
    } else if (
      pathname.startsWith('/country/') ||
      pathname.startsWith('/show/') ||
      pathname === '/books' ||
      pathname === '/road-trip-podcasts' ||
      pathname === '/changelog' ||
      pathname === '/history-podcasts' ||
      pathname === '/travel-podcasts' ||
      pathname === '/food-podcasts' ||
      pathname === '/gear'
    ) {
      const htmlRes = await next();
      if (htmlRes.ok && (htmlRes.headers.get('content-type') || '').includes('text/html')) {
        const html = await htmlRes.text();
        markdown = htmlToSimpleMarkdown(html, url.toString());
      } else {
        return htmlRes;
      }
    }

    if (markdown !== null) {
      const headers = new Headers({
        'Content-Type': 'text/markdown; charset=utf-8',
        Vary: 'Accept',
        'x-markdown-tokens': estimateTokens(markdown),
        'Cache-Control': 'public, max-age=300',
      });
      if (pathname === '/' || pathname === '/index.html') {
        headers.set('Link', LINK_HEADER);
      }
      return new Response(request.method === 'HEAD' ? null : markdown, {
        status: 200,
        headers,
      });
    }
  }

  const response = await next();
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('text/html')) {
    const headers = new Headers(response.headers);
    headers.set('Vary', 'Accept');
    const isHomepage = pathname === '/' || pathname === '/index.html';
    if (isHomepage) {
      headers.set('Link', LINK_HEADER);
      headers.set('Cache-Control', 'public, max-age=0, must-revalidate');
    }

    const htmlResponse = new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });

    if (isHomepage && request.method === 'GET' && response.ok && typeof HTMLRewriter !== 'undefined') {
      const wall = await fetchWall({ project: SUBMITATOR_PROJECT_ID, framework: 'astro' });
      const badgesHtml = wallToHtml(wall);
      return new HTMLRewriter()
        .on('[data-submitator-badges-slot]', {
          element(element) {
            if (badgesHtml) {
              element.setInnerContent(badgesHtml, { html: true });
            } else {
              element.remove();
            }
          },
        })
        .transform(htmlResponse);
    }

    return htmlResponse;
  }
  return response;
}
