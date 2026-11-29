import type { CityData } from '../types/podatlas';
import type { CountrySummary } from './staticData';

export interface FaqItem {
  question: string;
  answer: string;
}

function formatList(items: string[]): string {
  if (items.length === 0) return '';
  if (items.length === 1) return items[0];
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(', ')}, and ${items[items.length - 1]}`;
}

export function buildCityFaqs(city: CityData): FaqItem[] {
  const uniqueShows = Array.from(new Set(city.episodes.map((ep) => ep.show))).slice(0, 4);
  const topBooks = city.books
    .slice(0, 3)
    .map((b) => (b.author ? `"${b.title}" by ${b.author}` : `"${b.title}"`));
  const geocodedCount = city.placesAndGear.filter(
    (p) => p.type !== 'Gear' && p.lat != null && p.lon != null
  ).length;
  const epLabel = city.episodes.length === 1 ? 'episode' : 'episodes';

  const faqs: FaqItem[] = [
    {
      question: `What are the best podcasts about ${city.name}, ${city.country}?`,
      answer:
        uniqueShows.length > 0
          ? `PodAtlas maps ${city.episodes.length} curated ${epLabel} about ${city.name} from shows including ${formatList(uniqueShows)}. Every episode includes clickable timestamps for mentioned books, restaurants, and landmarks, plus a free RSS feed you can subscribe to in any podcast app.`
          : `PodAtlas curates travel, history, food, and culture podcast episodes about ${city.name}, ${city.country}, with clickable timestamps for mentioned books, landmarks, and restaurants.`,
    },
  ];

  if (topBooks.length > 0) {
    const bookLabel = city.books.length === 1 ? 'book' : 'books';
    faqs.push({
      question: `What books should I read before visiting ${city.name}?`,
      answer: `Podcasters covering ${city.name} recommend ${city.books.length} ${bookLabel} on air, including ${formatList(topBooks)}. Each entry on PodAtlas includes the exact audio timestamp, host quote, ISBN, and Bookshop.org and Amazon links.`,
    });
  }

  faqs.push({
    question: `Is there a free self-guided audio tour map for ${city.name}?`,
    answer:
      geocodedCount > 0
        ? `Yes. PodAtlas turns ${city.name} podcast episodes into an interactive Story Map with ${geocodedCount} geocoded landmarks and restaurants, plus a free downloadable KML map for Google My Maps and a playable RSS podcast playlist for offline listening.`
        : `Yes. PodAtlas pairs ${city.name} podcast episodes with an interactive Story Map and a free playable RSS playlist and KML export you can load into Google My Maps or Apple Podcasts for offline listening.`,
  });

  return faqs;
}

export function buildCountryFaqs(country: CountrySummary): FaqItem[] {
  const topShows = country.shows.slice(0, 4);
  const topBooks = country.books
    .slice(0, 3)
    .map(({ book }) => (book.author ? `"${book.title}" by ${book.author}` : `"${book.title}"`));
  const cityNames = country.cities.map((c) => c.name);
  const epLabel = country.episodes.length === 1 ? 'episode' : 'episodes';
  const cityLabel = country.cities.length === 1 ? 'city' : 'cities';

  const faqs: FaqItem[] = [
    {
      question: `What are the best travel and history podcasts about ${country.name}?`,
      answer:
        topShows.length > 0
          ? `PodAtlas indexes ${country.episodes.length} curated ${epLabel} about ${country.name} across shows such as ${formatList(topShows)}, linking every mentioned book, restaurant, and landmark to its exact audio timestamp.`
          : `PodAtlas curates travel, history, food, and culture podcasts about ${country.name} with timestamped book and landmark indexes.`,
    },
  ];

  if (topBooks.length > 0) {
    const bookLabel = country.books.length === 1 ? 'book' : 'books';
    faqs.push({
      question: `What books should I read before visiting ${country.name}?`,
      answer: `Our ${country.name} reading list extracts ${country.books.length} ${bookLabel} recommended on air by travel and history podcasters, including ${formatList(topBooks)}, complete with host quotes and episode timestamps.`,
    });
  }

  faqs.push({
    question: `Which cities in ${country.name} are mapped on PodAtlas?`,
    answer: `PodAtlas currently maps ${country.cities.length} ${cityLabel} in ${country.name}: ${formatList(cityNames)}. Each city page includes an interactive 3D Story Map, free KML download for Google My Maps, and a playable RSS podcast feed.`,
  });

  return faqs;
}

export function buildFaqJsonLd(faqs: FaqItem[]): Record<string, unknown> {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map((faq) => ({
      '@type': 'Question',
      name: faq.question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: faq.answer,
      },
    })),
  };
}
