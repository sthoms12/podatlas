import type { Category, CategoryFilter, CityData, EpisodeRecord } from '../types/podatlas';
import { formatTime } from './format';

export interface RoadTripEpisodeItem {
  episode: EpisodeRecord;
  cityId: string;
  cityName: string;
  country: string;
}

export interface RoadTripQueueOptions {
  targetMinutes: number;
  category?: CategoryFilter;
  offset?: number;
}

export interface RoadTripQueueResult {
  items: RoadTripEpisodeItem[];
  totalSec: number;
  targetSec: number;
  uniqueCities: number;
  uniqueShows: number;
}

function escapeXml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

export function flattenCitiesToRoadTripEpisodes(cities: CityData[]): RoadTripEpisodeItem[] {
  const items: RoadTripEpisodeItem[] = [];
  for (const city of cities) {
    for (const episode of city.episodes) {
      items.push({
        episode,
        cityId: city.id,
        cityName: city.name,
        country: city.country,
      });
    }
  }
  return items;
}

/**
 * Interleaves episodes across shows (round-robin) so long road-trip queues stay varied,
 * then packs episodes up to the requested drive/flight duration.
 */
export function buildRoadTripQueue(
  allEpisodes: RoadTripEpisodeItem[],
  options: RoadTripQueueOptions
): RoadTripQueueResult {
  const targetSec = Math.max(15, options.targetMinutes) * 60;
  const cat = options.category ?? 'All';
  const filtered =
    cat === 'All'
      ? allEpisodes
      : allEpisodes.filter((item) => item.episode.category === (cat as Category));

  // Group by show and interleave round-robin for variety
  const byShow = new Map<string, RoadTripEpisodeItem[]>();
  for (const item of filtered) {
    const list = byShow.get(item.episode.show) ?? [];
    list.push(item);
    byShow.set(item.episode.show, list);
  }
  const showBuckets = Array.from(byShow.values());
  const interleaved: RoadTripEpisodeItem[] = [];
  let round = 0;
  while (true) {
    let added = false;
    for (const bucket of showBuckets) {
      if (round < bucket.length) {
        interleaved.push(bucket[round]);
        added = true;
      }
    }
    if (!added) break;
    round += 1;
  }

  const offset =
    interleaved.length > 0 ? ((options.offset ?? 0) % interleaved.length + interleaved.length) % interleaved.length : 0;
  const rotated =
    offset === 0
      ? interleaved
      : [...interleaved.slice(offset), ...interleaved.slice(0, offset)];

  const picked: RoadTripEpisodeItem[] = [];
  let totalSec = 0;
  const toleranceSec = 10 * 60; // Allow up to +10 min overflow so a great episode fits cleanly

  for (const item of rotated) {
    const dur = Math.max(300, item.episode.durationSec || 1800);
    if (picked.length === 0 || totalSec + dur <= targetSec + toleranceSec) {
      picked.push(item);
      totalSec += dur;
      if (totalSec >= targetSec) break;
    }
  }

  return {
    items: picked,
    totalSec,
    targetSec,
    uniqueCities: new Set(picked.map((i) => i.cityId)).size,
    uniqueShows: new Set(picked.map((i) => i.episode.show)).size,
  };
}

export function formatHoursMinutes(totalSec: number): string {
  const totalMin = Math.round(Math.max(0, totalSec) / 60);
  const hrs = Math.floor(totalMin / 60);
  const mins = totalMin % 60;
  if (hrs === 0) return `${mins}m`;
  if (mins === 0) return `${hrs}h`;
  return `${hrs}h ${mins}m`;
}

export function buildRoadTripRssXml(
  items: RoadTripEpisodeItem[],
  label: string,
  siteBaseUrl = 'https://podatlas.app'
): string {
  const cleanBase = siteBaseUrl.replace(/\/+$/, '');
  const itemBlocks = items
    .map(({ episode, cityId, cityName, country }) => {
      const cityUrl = `${cleanBase}/city/${cityId}`;
      const pubDate = new Date(episode.publishedAt).toUTCString();
      const validPubDate =
        pubDate === 'Invalid Date' ? new Date('2026-01-01T00:00:00Z').toUTCString() : pubDate;
      const lines = [
        '    <item>',
        `      <title>${escapeXml(`${episode.show} — ${episode.title} (${cityName})`)}</title>`,
        `      <guid isPermaLink="false">podatlas:roadtrip:${escapeXml(cityId)}:${escapeXml(episode.id)}</guid>`,
        `      <link>${escapeXml(cityUrl)}</link>`,
        `      <pubDate>${escapeXml(validPubDate)}</pubDate>`,
        `      <description>${escapeXml(`${cityName}, ${country} — ${episode.summary}`)}</description>`,
        `      <itunes:author>${escapeXml(episode.show)}</itunes:author>`,
        `      <itunes:duration>${Math.max(0, Math.floor(episode.durationSec))}</itunes:duration>`,
      ];
      if (episode.audioUrl) {
        lines.push(`      <enclosure url="${escapeXml(episode.audioUrl)}" length="0" type="audio/mpeg" />`);
      }
      lines.push('    </item>');
      return lines.join('\n');
    })
    .join('\n');

  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">',
    '  <channel>',
    `    <title>PodAtlas Road Trip Queue — ${escapeXml(label)}</title>`,
    `    <link>${escapeXml(`${cleanBase}/road-trip-podcasts`)}</link>`,
    `    <description>Custom road trip &amp; flight podcast playlist generated by PodAtlas.</description>`,
    '    <language>en-us</language>',
    '    <itunes:author>PodAtlas</itunes:author>',
    itemBlocks,
    '  </channel>',
    '</rss>',
    '',
  ].join('\n');
}

export function buildRoadTripText(items: RoadTripEpisodeItem[], label: string): string {
  const totalSec = items.reduce((sum, i) => sum + (i.episode.durationSec || 0), 0);
  const lines = [
    `PODATLAS ROAD TRIP & FLIGHT QUEUE — ${label.toUpperCase()}`,
    `Total runtime: ${formatHoursMinutes(totalSec)} · ${items.length} episodes`,
    '============================================================',
    '',
    ...items.map(
      ({ episode, cityName, country }, idx) =>
        `${idx + 1}. [${formatTime(episode.durationSec)}] ${episode.show}: ${episode.title} (${cityName}, ${country})${episode.audioUrl ? `\n   Audio: ${episode.audioUrl}` : ''}`
    ),
    '',
    'Generated by PodAtlas — https://podatlas.app/road-trip-podcasts',
  ];
  return lines.join('\n');
}
