/**
 * Verified public brand profile and directory listing URLs for PodAtlas.
 * Privacy rule: never add personal names, personal emails, or personal GitHub URLs here.
 */
export const BRAND_SAME_AS: readonly string[] = [];

export function buildOrganizationJsonLd(siteOrigin: string): Record<string, unknown> {
  const cleanOrigin = siteOrigin.replace(/\/+$/, '');
  return {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    '@id': `${cleanOrigin}/#organization`,
    name: 'PodAtlas',
    alternateName: 'Podcast Atlas',
    url: `${cleanOrigin}/`,
    logo: {
      '@type': 'ImageObject',
      url: `${cleanOrigin}/apple-touch-icon.png`,
      width: 180,
      height: 180,
    },
    image: `${cleanOrigin}/og-image.jpg`,
    description:
      'Interactive 3D podcast world map connecting travel, history, food, and culture podcast episodes to timestamped books, landmarks, restaurants, and gear, with free RSS feeds and KML maps.',
    ...(BRAND_SAME_AS.length > 0 ? { sameAs: [...BRAND_SAME_AS] } : {}),
  };
}
