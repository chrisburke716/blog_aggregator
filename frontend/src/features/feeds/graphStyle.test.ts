import type { Schemas } from '../../api/client';
import { describeFeed, MAX_RADIUS, MIN_RADIUS, neighbours, radius, showsLabel } from './graphStyle';

type Node = Schemas['FeedGraphNode'];

const followed: Node = { id: 1, title: 'A', site_url: null, status: 'active', cited: 0 };
const candidate: Node = { id: 9, title: 'B', site_url: null, status: 'candidate', cited: 4 };

test('a feed cited more is drawn bigger', () => {
  expect(radius(10)).toBeGreaterThan(radius(4));
});

test('a feed cited 1000 times is no bigger than the cap', () => {
  expect(radius(1000)).toBe(MAX_RADIUS);
});

test('a never-cited feed still gets the minimum size', () => {
  expect(radius(0)).toBe(MIN_RADIUS);
});

test('each feed neighbours itself and both ends of its edges', () => {
  const map = neighbours([
    { source: 1, target: 9, articles: 4 },
    { source: 2, target: 1, articles: 1 },
  ]);
  expect(map.get(1)).toEqual(new Set([1, 9, 2]));
  expect(map.get(9)).toEqual(new Set([9, 1]));
  expect(map.get(2)).toEqual(new Set([2, 1]));
});

test('the hover card says whether a feed is followed, how often it is cited and by how many feeds', () => {
  expect(describeFeed(candidate, 1)).toBe('suggested · cited 4 · 1 source');
  expect(describeFeed(followed, 3)).toBe('followed · cited 0 · 3 sources');
});

test('followed feeds are always labelled, suggested ones only when zoomed in', () => {
  expect(showsLabel(followed, 1, null)).toBe(true);
  expect(showsLabel(candidate, 1, null)).toBe(false);
  expect(showsLabel(candidate, 3, null)).toBe(true);
});

test('while a feed is highlighted, its neighbours are labelled and faded feeds are not', () => {
  const focus = new Set([9]);
  expect(showsLabel(candidate, 1, focus)).toBe(true);
  expect(showsLabel(followed, 1, focus)).toBe(false);
});
