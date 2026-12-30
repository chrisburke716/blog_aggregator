import type { Schemas } from '../../api/client';

type Node = Schemas['FeedGraphNode'];
type Edge = Schemas['FeedGraphEdge'];

export const MIN_RADIUS = 4;
export const MAX_RADIUS = 14;
const LABEL_ZOOM = 2.5;

// Log, not area: a few feeds are cited hundreds of times and would cover their neighbours.
export const radius = (cited: number) => Math.min(MIN_RADIUS + 2 * Math.log2(1 + cited), MAX_RADIUS);

/** Each feed id mapped to itself and every feed it shares an edge with. */
export function neighbours(edges: Edge[]) {
  const map = new Map<number, Set<number>>();
  const add = (a: number, b: number) => map.set(a, (map.get(a) ?? new Set([a])).add(b));
  for (const { source, target } of edges) {
    add(source, target);
    add(target, source);
  }
  return map;
}

export const describeFeed = (node: Node, sources: number) =>
  `${node.status === 'candidate' ? 'suggested' : 'followed'} · cited ${node.cited} · ${sources} source${sources === 1 ? '' : 's'}`;

/** `focus`: the highlighted feed and its neighbours, or null when nothing is highlighted. */
export function showsLabel(node: Node, scale: number, focus: Set<number> | null) {
  if (focus) return focus.has(node.id);
  return node.status !== 'candidate' || scale > LABEL_ZOOM;
}
