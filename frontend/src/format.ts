import type { Schemas } from './api/client';

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

export function formatDate(iso: string | null): string {
  return iso ? dateFormat.format(new Date(iso)) : '';
}

export function feedName(feed: Schemas['FeedResponse']): string {
  return feed.title ?? feed.feed_url;
}
