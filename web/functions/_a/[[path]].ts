interface AnalyticsEnv {
  ANALYTICS?: {
    fetch: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
  };
  ANALYTICS_ORIGIN?: string;
}

interface PagesContext {
  request: Request;
  env: AnalyticsEnv;
}

export async function onRequest(context: PagesContext): Promise<Response> {
  const { request, env } = context;
  const incomingUrl = new URL(request.url);
  const strippedPath = incomingUrl.pathname.replace(/^\/_a(?=\/|$)/, '') || '/';

  const forwardHeaders = new Headers(request.headers);
  forwardHeaders.delete('host');
  const clientIp = request.headers.get('cf-connecting-ip');
  if (clientIp && !forwardHeaders.has('x-forwarded-for')) {
    forwardHeaders.set('x-forwarded-for', clientIp);
  }

  const init: RequestInit = {
    method: request.method,
    headers: forwardHeaders,
    redirect: 'manual',
  };
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    init.body = request.body;
  }

  let upstreamResponse: Response;

  if (env.ANALYTICS) {
    const upstreamUrl = new URL(strippedPath + incomingUrl.search, 'https://analytics.internal');
    upstreamResponse = await env.ANALYTICS.fetch(new Request(upstreamUrl.toString(), init));
  } else if (env.ANALYTICS_ORIGIN) {
    const origin = env.ANALYTICS_ORIGIN.replace(/\/+$/, '');
    const upstreamUrl = new URL(strippedPath + incomingUrl.search, `${origin}/`);
    upstreamResponse = await fetch(upstreamUrl.toString(), init);
  } else {
    return new Response('Analytics proxy not configured', {
      status: 503,
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
        'Cache-Control': 'no-store',
      },
    });
  }

  const responseHeaders = new Headers(upstreamResponse.headers);
  responseHeaders.delete('set-cookie');

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    statusText: upstreamResponse.statusText,
    headers: responseHeaders,
  });
}
