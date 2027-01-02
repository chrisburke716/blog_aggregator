import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import { alpha, useTheme } from '@mui/material/styles';
import { forceCollide } from 'd3-force-3d';
import { useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D, { type ForceGraphMethods, type NodeObject } from 'react-force-graph-2d';
import type { Schemas } from '../../api/client';
import { GraphLegend } from './GraphLegend';
import { describeFeed, linkWidth, neighbours, radius, showsLabel } from './graphStyle';

type Node = Schemas['FeedGraphNode'];
// `from`/`to` keep the ids: the library replaces `source`/`target` with node objects once it starts.
type Edge = Schemas['FeedGraphEdge'] & { from: number; to: number; toFollowed: boolean };
type Props = { graph: Schemas['FeedGraphResponse']; onOpenFeed: (id: number) => void };

// The library has no double-click callback and fires clicks on pointerup with no click count (`detail`).
const DOUBLE_CLICK_MS = 400;

const name = (node: Node) => node.title || node.site_url || `Feed ${node.id}`;
// The library's hover tooltip renders a string as (DOMPurify-sanitized) HTML, so titles are escaped to stay text.
const escapeHtml = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Force-directed graph of which feeds link to which: hover or click a feed to see its links. */
export function FeedGraph({ graph, onOpenFeed }: Props) {
  const theme = useTheme();
  const box = useRef<HTMLDivElement>(null);
  const graphRef = useRef<ForceGraphMethods<NodeObject<Node>, Edge> | undefined>(undefined);
  const fitted = useRef(false);
  const lastClick = useRef<{ id: number; at: number } | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [hovered, setHovered] = useState<number | null>(null);
  const [pinned, setPinned] = useState<number | null>(null);

  // Copied and memoized: the library mutates its data (positions, links to node objects) and restarts the
  // layout whenever the object changes, so a resize or hover must not hand it a new one.
  const { data, ids, nbrs, sources } = useMemo(() => {
    const followed = new Set(graph.nodes.filter((n) => n.status !== 'candidate').map((n) => n.id));
    const links = graph.edges
      .map((e) => ({ ...e, from: e.source, to: e.target, toFollowed: followed.has(e.target) }))
      // Canvas draws in order: followed→followed last, so it sits on top.
      .sort((a, b) => Number(a.toFollowed) - Number(b.toFollowed));
    const sources = new Map<number, Set<number>>();
    for (const e of graph.edges) sources.set(e.target, (sources.get(e.target) ?? new Set()).add(e.source));
    return {
      data: { nodes: graph.nodes.map((n) => ({ ...n })), links },
      ids: new Set(graph.nodes.map((n) => n.id)),
      nbrs: neighbours(graph.edges),
      sources,
    };
  }, [graph]);

  // Syncs the canvas size with its box: the library can't size itself to a container.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setSize({ width: entry.contentRect.width, height: entry.contentRect.height });
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Configures the library's d3 forces (a third-party widget): no overlap, and suggested feeds pulled close
  // to the feeds that cite them so each followed feed gathers its own cluster. Values tuned by eye on ~460
  // real feeds; T-045's build log has the settings that failed.
  useEffect(() => {
    const fg = graphRef.current;
    if (!fg) return;
    fg.d3Force(
      'collide',
      forceCollide<Node>((n) => radius(n.cited) + 1),
    );
    fg.d3Force('charge')?.strength(-80).distanceMax(400);
    fg.d3Force('link')?.distance((l: Edge) => (l.toFollowed ? 120 : 8));
    fg.d3ReheatSimulation();
  }, [data]);

  // A refetch can drop the pinned or hovered feed; a missing id would fade everything.
  const highlighted = [pinned, hovered].find((id) => id !== null && ids.has(id)) ?? null;
  const focus = highlighted === null ? null : (nbrs.get(highlighted) ?? new Set([highlighted]));
  const followedColor = theme.palette.primary.main;
  const candidateColor = theme.palette.secondary.main;
  const lineColor = alpha(theme.palette.grey[500], 0.35);
  const fadedColor = alpha(theme.palette.grey[400], 0.08);
  const fillOf = (node: Node) =>
    focus && !focus.has(node.id) ? fadedColor : node.status === 'candidate' ? candidateColor : followedColor;
  const linkFaded = (l: Edge) => highlighted !== null && l.from !== highlighted && l.to !== highlighted;

  const drawNode = (node: NodeObject<Node>, ctx: CanvasRenderingContext2D, scale: number) => {
    const [x, y, r] = [node.x ?? 0, node.y ?? 0, radius(node.cited)];
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 2 * Math.PI);
    ctx.fillStyle = fillOf(node);
    ctx.fill();
    if (!showsLabel(node, scale, highlighted, focus)) return;
    ctx.font = `${12 / scale}px ${theme.typography.fontFamily}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    // An outline keeps the label readable where it crosses dark links and dots.
    ctx.lineJoin = 'round';
    ctx.lineWidth = 3 / scale;
    ctx.strokeStyle = theme.palette.background.paper;
    ctx.strokeText(name(node), x, y + r + 2 / scale);
    ctx.fillStyle = theme.palette.text.primary;
    ctx.fillText(name(node), x, y + r + 2 / scale);
  };

  const onNodeClick = (node: Node) => {
    const now = Date.now();
    const last = lastClick.current;
    lastClick.current = { id: node.id, at: now };
    if (last?.id === node.id && now - last.at < DOUBLE_CLICK_MS) return onOpenFeed(node.id);
    setPinned((p) => (p === node.id ? null : node.id));
  };

  return (
    <Stack spacing={1}>
      <GraphLegend
        followedColor={followedColor}
        candidateColor={candidateColor}
        lineColor={theme.palette.grey[500]}
      />
      <Box
        ref={box}
        role="img"
        aria-label="Feed citation graph (mouse only; the same feeds are in the Feeds sidebar)"
        sx={{ height: '70vh', bgcolor: 'background.paper', borderRadius: 1 }}
        // The library keeps hit-testing the last pointer position after the mouse leaves the canvas.
        onPointerLeave={() => setHovered(null)}
      >
        <ForceGraph2D<Node, Edge>
          ref={graphRef}
          graphData={data}
          width={size.width}
          height={size.height}
          nodeId="id"
          nodeColor={fillOf}
          // The library sizes arrowheads and the hover area from nodeVal: keep it in step with drawNode.
          nodeRelSize={1}
          nodeVal={(n) => radius(n.cited) ** 2}
          nodeLabel={(n) => `${escapeHtml(name(n))}<br>${describeFeed(n, sources.get(n.id)?.size ?? 0)}`}
          nodeCanvasObjectMode={() => 'replace'}
          nodeCanvasObject={drawNode}
          linkColor={(l) => (linkFaded(l) ? fadedColor : l.toFollowed ? followedColor : lineColor)}
          linkWidth={(l) => linkWidth(l.articles, l.toFollowed)}
          linkDirectionalArrowLength={(l) => (l.toFollowed ? 4 : 0)}
          linkDirectionalArrowRelPos={1}
          onNodeHover={(node) => setHovered(node?.id ?? null)}
          onNodeClick={onNodeClick}
          onBackgroundClick={() => setPinned(null)}
          showPointerCursor={(obj) => obj !== undefined}
          // Only the first settle: later ones follow a drag, and refitting would undo the user's zoom.
          onEngineStop={() => {
            if (fitted.current) return;
            fitted.current = true;
            graphRef.current?.zoomToFit(400, 20);
          }}
        />
      </Box>
    </Stack>
  );
}
