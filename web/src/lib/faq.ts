import type { Category, CityData } from '../types/podatlas';
import type {
  CategorySummary,
  CountrySummary,
  GlobalBookEntry,
  GlobalGearItem,
  ShowSummary,
} from './staticData';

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
      question: `What are the best books set in ${city.name} to read before visiting?`,
      answer: `Podcasters and literary guides covering ${city.name} highlight ${city.books.length} ${bookLabel} set in or about ${city.name}, including ${formatList(topBooks)}. Each entry on PodAtlas includes ISBN verification, host quotes or context, and Bookshop.org and Amazon links.`,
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
      question: `What are the best books set in ${country.name} to read before visiting?`,
      answer: `Our ${country.name} reading list collects ${country.books.length} ${bookLabel} set in ${country.name} and recommended on air by travel and history podcasters, including ${formatList(topBooks)}, complete with host quotes and episode timestamps.`,
    });
  }

  faqs.push({
    question: `Which cities in ${country.name} are mapped on PodAtlas?`,
    answer: `PodAtlas currently maps ${country.cities.length} ${cityLabel} in ${country.name}: ${formatList(cityNames)}. Each city page includes an interactive 3D Story Map, free KML download for Google My Maps, and a playable RSS podcast feed.`,
  });

  return faqs;
}

export function buildShowFaqs(show: ShowSummary): FaqItem[] {
  const cityNames = show.cities.map((c) => c.name);
  const countryNames = Array.from(new Set(show.cities.map((c) => c.country)));
  const topBooks = show.books
    .slice(0, 3)
    .map(({ book }) => (book.author ? `"${book.title}" by ${book.author}` : `"${book.title}"`));
  const epLabel = show.episodes.length === 1 ? 'episode' : 'episodes';
  const cityLabel = show.cities.length === 1 ? 'city' : 'cities';

  const faqs: FaqItem[] = [
    {
      question: `Which destinations does ${show.name} cover on PodAtlas?`,
      answer: `PodAtlas currently maps ${show.episodes.length} ${epLabel} from ${show.name} across ${show.cities.length} ${cityLabel} (${formatList(cityNames)}) in ${formatList(countryNames)}. Each mapped episode connects directly to an interactive 3D Story Map with clickable audio timestamps.`,
    },
    {
      question: `What books and landmarks are mentioned on ${show.name}?`,
      answer:
        topBooks.length > 0
          ? `Across indexed episodes of ${show.name}, hosts mention ${show.books.length} verified ${show.books.length === 1 ? 'book' : 'books'} (including ${formatList(topBooks)}) and ${show.placesAndGear.length} ${show.placesAndGear.length === 1 ? 'landmark or spot' : 'landmarks and spots'}, each linked to the exact minute it appears on air.`
          : `PodAtlas extracts every landmark, restaurant, book, and travel recommendation mentioned on ${show.name} (${show.placesAndGear.length} mapped ${show.placesAndGear.length === 1 ? 'place' : 'places'} so far) and pins them to city Story Maps with Google Maps and KML export links.`,
    },
    {
      question: `Can I listen to ${show.name} episodes offline or export the mentioned places?`,
      answer: `Yes. Open any city covered by ${show.name} on PodAtlas to stream episodes in the built-in player, subscribe to a free destination RSS feed in Apple Podcasts or Overcast, or download a KML file to load all mentioned landmarks into Google My Maps.`,
    },
  ];

  return faqs;
}

export function buildCategoryFaqs(category: Category, summary: CategorySummary): FaqItem[] {
  const lower = category.toLowerCase();
  const topShows = summary.shows.slice(0, 4).map((s) => s.name);
  const topCities = summary.cities.slice(0, 5).map((c) => c.name);
  const topBooks = summary.books
    .slice(0, 3)
    .map(({ book }) => (book.author ? `"${book.title}" by ${book.author}` : `"${book.title}"`));

  return [
    {
      question: `What are the best ${lower} podcasts mapped on PodAtlas?`,
      answer: `PodAtlas indexes ${summary.episodes.length} curated ${lower} podcast episodes across ${summary.shows.length} shows—including ${formatList(topShows)}—pinned to ${summary.cities.length} destinations worldwide with clickable audio timestamps.`,
    },
    {
      question: `Which cities and destinations have the most ${lower} podcast episodes?`,
      answer: `Top destinations in our ${lower} podcast index include ${formatList(topCities)}. Every city page pairs its episodes with an interactive 3D Story Map, free RSS feed, and downloadable Google My Maps KML file.`,
    },
    {
      question: `What books are most recommended on ${lower} podcasts?`,
      answer:
        topBooks.length > 0
          ? `${category} podcast hosts on PodAtlas have recommended ${summary.books.length} verified books on air, including ${formatList(topBooks)}, each linked to its exact episode timestamp.`
          : `PodAtlas extracts every book, landmark, and restaurant recommended on ${lower} podcasts and verifies ISBNs against Open Library.`,
    },
  ];
}

export function buildBooksLeaderboardFaqs(
  books: GlobalBookEntry[],
  showCount: number,
  cityCount: number
): FaqItem[] {
  const topBooks = books
    .slice(0, 3)
    .map((b) => (b.author ? `"${b.title}" by ${b.author}` : `"${b.title}"`));

  return [
    {
      question: 'How does PodAtlas rank the best travel and history books?',
      answer: `PodAtlas extracts books recommended on air across ${showCount} travel, history, food, and culture podcasts covering ${cityCount} cities, verifies each title and ISBN against Open Library, and ranks them by cross-show consensus and host endorsement.`,
    },
    {
      question: 'What are the most-recommended travel and history books on podcasts right now?',
      answer:
        topBooks.length > 0
          ? `Top-ranked podcast picks currently include ${formatList(topBooks)}, along with ${books.length} total verified books across dozens of destinations.`
          : `PodAtlas tracks ${books.length} verified books recommended on travel and history podcasts.`,
    },
    {
      question: 'Can I jump directly to the podcast clip where each book is discussed?',
      answer: 'Yes. Every book card includes a "Hear clip" link that opens the destination Story Map and lets you jump straight to the exact audio timestamp where the host recommends the book.',
    },
  ];
}

export function buildGearFaqs(gearItems: GlobalGearItem[]): FaqItem[] {
  const sampleNames = gearItems.slice(0, 4).map((g) => g.name);
  const uniqueCities = Array.from(new Set(gearItems.map((g) => g.cityName)));

  return [
    {
      question: 'What travel gear do travel and history podcasters actually recommend?',
      answer:
        sampleNames.length > 0
          ? `PodAtlas extracts field-tested travel gear mentioned on air by podcast hosts—including ${formatList(sampleNames)}—with the exact audio timestamp and destination context for why each item matters.`
          : 'PodAtlas extracts travel gear mentioned on air by travel and history podcasters with exact audio timestamps.',
    },
    {
      question: 'How is gear on PodAtlas different from generic packing lists?',
      answer: `Every item in this ${gearItems.length}-item index comes directly from a real podcast episode covering destinations like ${formatList(uniqueCities.slice(0, 4))}, so you can hear the host explain the recommendation in context before buying.`,
    },
    {
      question: 'Can I listen to the exact moment each piece of gear is mentioned?',
      answer: 'Yes. Click "Hear mention" on any gear card to open that city on PodAtlas and jump to the timestamp in the episode where the host discusses it.',
    },
  ];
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

