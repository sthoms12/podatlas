import type { Category } from '../types/podatlas';

export const CATEGORY_COLORS: Record<Category, string> = {
  Travel: '#0284c7',   // ocean blue
  History: '#d97706',  // warm amber
  Food: '#e11d48',     // terracotta rose
  Culture: '#059669',  // botanical emerald
};

export function formatTime(sec: number): string {
  const clamped = Math.max(0, Math.floor(sec));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  }
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

export function formatCoords(lat: number, lon: number): string {
  const latStr = `${Math.abs(lat).toFixed(2)}°${lat >= 0 ? 'N' : 'S'}`;
  const lonStr = `${Math.abs(lon).toFixed(2)}°${lon >= 0 ? 'E' : 'W'}`;
  return `${latStr}, ${lonStr}`;
}

function trimOnWordBoundary(text: string, maxLen: number): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  if (clean.length <= maxLen) return clean;
  const slice = clean.slice(0, Math.max(1, maxLen - 1));
  const lastSpace = slice.lastIndexOf(' ');
  const cut = lastSpace > maxLen * 0.55 ? slice.slice(0, lastSpace) : slice;
  return `${cut.replace(/[,:;—–-]+$/, '').trim()}…`;
}

export function fitTitle(primary: string, suffix = ' | PodAtlas', maxLen = 60): string {
  const cleanPrimary = primary.replace(/\s+/g, ' ').trim();
  const full = `${cleanPrimary}${suffix}`;
  if (full.length <= maxLen) return full;
  const budget = maxLen - suffix.length;
  if (budget < 12) return trimOnWordBoundary(full, maxLen);
  return `${trimOnWordBoundary(cleanPrimary, budget)}${suffix}`;
}

export function fitMetaDescription(text: string, maxLen = 155): string {
  return trimOnWordBoundary(text, maxLen);
}
