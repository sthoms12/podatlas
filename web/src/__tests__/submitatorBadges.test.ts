import fs from 'node:fs';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { onRequest } from '../../functions/_middleware';

const PROJECT_ID = 'b79e7068-86a3-4167-8e1c-98891efc3bcc';

describe('Submitator badges integration', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('includes the Submitator badge and live slot in built dist/index.html', () => {
    const indexPath = path.resolve(process.cwd(), 'dist/index.html');
    if (!fs.existsSync(indexPath)) return;

    const html = fs.readFileSync(indexPath, 'utf-8');
    expect(html).toContain('data-submitator-badges-slot');
    expect(html).toMatch(new RegExp(`data-sbm-ref="?${PROJECT_ID}`));
  });

  it('sets short Cache-Control and rewrites the badge slot on homepage GET requests', async () => {
    let capturedSelector = '';
    let injectedHtml: string | null = null;
    let removed = false;

    class MockHTMLRewriter {
      private handler: ((el: { setInnerContent: (s: string) => void; remove: () => void }) => void) | null = null;

      on(selector: string, handlers: { element?: (el: { setInnerContent: (s: string) => void; remove: () => void }) => void }) {
        capturedSelector = selector;
        this.handler = handlers.element ?? null;
        return this;
      }

      transform(response: Response) {
        this.handler?.({
          setInnerContent: (content: string) => {
            injectedHtml = content;
          },
          remove: () => {
            removed = true;
          },
        });
        return response;
      }
    }

    vi.stubGlobal('HTMLRewriter', MockHTMLRewriter);

    const res = await onRequest({
      request: new Request('https://podatlas.app/'),
      env: {
        ASSETS: {
          fetch: async () => new Response(''),
        },
      },
      next: async () =>
        new Response('<html><body><footer data-submitator-badges-slot>old</footer></body></html>', {
          status: 200,
          headers: { 'Content-Type': 'text/html; charset=utf-8' },
        }),
    });

    expect(res.status).toBe(200);
    expect(res.headers.get('Cache-Control')).toBe('public, max-age=0, must-revalidate');
    expect(capturedSelector).toBe('[data-submitator-badges-slot]');
    expect(removed).toBe(false);
    expect(injectedHtml).toBeTruthy();
    expect(injectedHtml).toMatch(new RegExp(`data-sbm-ref="?${PROJECT_ID}`));
  });
});
