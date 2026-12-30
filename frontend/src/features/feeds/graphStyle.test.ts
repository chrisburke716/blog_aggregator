import type { Schemas } from '../../api/client';
import {
  describeFeed,
  linkWidth,
  MAX_RADIUS,
  MIN_RADIUS,
  neighbours,
  radius,
  showsLabel,
} from './graphStyle';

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
  expect(showsLabel(followed, 1, null, null)).toBe(true);
  expect(showsLabel(candidate, 1, null, null)).toBe(false);
  expect(showsLabel(candidate, 3, null, null)).toBe(true);
});

// Labelling every neighbour of a hub at fit zoom piles a hundred names on top of each other.
test('while a feed is highlighted, it is labelled, faded feeds are not, and neighbours follow the zoom rule', () => {
  const focus = new Set([1, 9]);
  expect(showsLabel(candidate, 1, 9, focus)).toBe(true);
  expect(showsLabel(candidate, 1, 1, focus)).toBe(false);
  expect(showsLabel(followed, 1, 9, focus)).toBe(true);
  expect(showsLabel(followed, 1, 2, new Set([2, 9]))).toBe(false);
});

test('link width grows with linking articles up to a cap, wider between followed feeds', () => {
  expect(linkWidth(4, true)).toBeGreaterThan(linkWidth(1, true));
  expect(linkWidth(500, true)).toBe(linkWidth(5000, true));
  expect(linkWidth(500, false)).toBe(linkWidth(5000, false));
  expect(linkWidth(4, true)).toBeGreaterThan(linkWidth(4, false));
  expect(linkWidth(0, true)).toBeGreaterThan(0);
});
