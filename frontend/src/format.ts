import type { Schemas } from './api/client';

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });
// Intl rounds the decimal value (0.855 -> 0.86); toFixed would round the binary float down.
const scoreFormat = new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function formatDate(iso: string | null): string {
  return iso ? dateFormat.format(new Date(iso)) : '';
}

export function feedName(feed: Schemas['FeedResponse']): string {
  return feed.title ?? feed.feed_url;
}

export function formatScore(score: number): string {
  return scoreFormat.format(score);
}
