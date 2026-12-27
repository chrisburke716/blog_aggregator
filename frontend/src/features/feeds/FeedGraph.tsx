import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import { useTheme } from '@mui/material/styles';
import Typography from '@mui/material/Typography';
import { useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D, { type ForceGraphMethods, type NodeObject } from 'react-force-graph-2d';
import type { Schemas } from '../../api/client';

type Node = Schemas['FeedGraphNode'];
type Edge = Schemas['FeedGraphEdge'];
type Props = { graph: Schemas['FeedGraphResponse']; onOpenFeed: (id: number) => void };

const NODE_SIZE = 4; // radius of a never-cited node; area grows with times cited

const name = (node: Node) => node.title || node.site_url || `Feed ${node.id}`;
// The library's hover tooltip renders a string as (DOMPurify-sanitized) HTML, so titles are escaped to stay text.
const escapeHtml = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Force-directed graph of which feeds link to which: click a feed to open its page. */
export function FeedGraph({ graph, onOpenFeed }: Props) {
  const theme = useTheme();
  const box = useRef<HTMLDivElement>(null);
  const graphRef = useRef<ForceGraphMethods<NodeObject<Node>, Edge> | undefined>(undefined);
  const fitted = useRef(false);
  const [size, setSize] = useState({ width: 0, height: 0 });
  // Copied and memoized: the library mutates its data (positions, links to node objects) and restarts the
  // layout whenever the object changes, so a resize must not hand it a new one.
  const data = useMemo(
    () => ({ nodes: graph.nodes.map((n) => ({ ...n })), links: graph.edges.map((e) => ({ ...e })) }),
    [graph],
  );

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

  const followedColor = theme.palette.primary.main;
  const candidateColor = theme.palette.secondary.main;
  const colorOf = (node: Node) => (node.status === 'candidate' ? candidateColor : followedColor);

  const drawLabel = (node: NodeObject<Node>, ctx: CanvasRenderingContext2D, scale: number) => {
    const fontSize = 12 / scale;
    ctx.font = `${fontSize}px ${theme.typography.fontFamily}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillStyle = theme.palette.text.primary;
    ctx.fillText(name(node), node.x ?? 0, (node.y ?? 0) + Math.sqrt(1 + node.cited) * NODE_SIZE + 2);
  };

  return (
    <Stack spacing={1}>
      <Stack direction="row" spacing={3} sx={{ alignItems: 'center' }}>
        <Legend color={followedColor} label="Followed" />
        <Legend color={candidateColor} label="Not followed" />
        <Typography variant="body2" color="text.secondary">
          Size: times cited · Line: linking articles
        </Typography>
      </Stack>
      <Box
        ref={box}
        role="img"
        aria-label="Feed citation graph (mouse only; the same feeds are in the Feeds sidebar)"
        sx={{ height: '70vh', bgcolor: 'background.paper', borderRadius: 1 }}
      >
        <ForceGraph2D<Node, Edge>
          ref={graphRef}
          graphData={data}
          width={size.width}
          height={size.height}
          nodeId="id"
          nodeRelSize={NODE_SIZE}
          nodeVal={(node) => 1 + node.cited}
          nodeColor={colorOf}
          nodeLabel={(node) => escapeHtml(name(node))}
          nodeCanvasObjectMode={(node: Node) => (node.status === 'candidate' ? undefined : 'after')}
          nodeCanvasObject={drawLabel}
          linkWidth={(link) => Math.sqrt(link.articles)}
          linkColor={() => theme.palette.grey[500]}
          linkDirectionalArrowLength={4}
          linkDirectionalArrowRelPos={1}
          onNodeClick={(node) => onOpenFeed(node.id)}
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

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
      <Box
        sx={{
          width: (t) => t.spacing(1.5),
          height: (t) => t.spacing(1.5),
          borderRadius: '50%',
          bgcolor: color,
        }}
      />
      <Typography variant="body2">{label}</Typography>
    </Stack>
  );
}
