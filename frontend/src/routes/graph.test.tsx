import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { ComponentProps } from 'react';
import type ForceGraph2D from 'react-force-graph-2d';
import type { Schemas } from '../api/client';
import { hold } from '../test/hold';
import { feedGraph } from '../test/handlers';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

type Props = ComponentProps<typeof ForceGraph2D>;

// jsdom has no canvas: the stub draws each node as a button using the same accessors the canvas would.
vi.mock('react-force-graph-2d', () => ({
  default: ({ graphData, nodeLabel, nodeColor, onNodeClick }: Props) => (
    <div>
      {graphData?.nodes.map((node) => (
        <button
          key={String(node.id)}
          type="button"
          data-color={typeof nodeColor === 'function' ? nodeColor(node) : nodeColor}
          onClick={(e) => onNodeClick?.(node, e.nativeEvent)}
        >
          {typeof nodeLabel === 'function' ? String(nodeLabel(node)) : ''}
        </button>
      ))}
      <span>{graphData?.links.length} links</span>
    </div>
  ),
}));

const graph = (body: Schemas['FeedGraphResponse']) =>
  http.get('/api/feeds/graph', () => HttpResponse.json(body));

test('the app bar opens the graph, which draws every feed and link', async () => {
  renderRoute('/');
  await userEvent.click(await screen.findByRole('link', { name: 'Graph' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Feed graph' })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Metadata' })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Linked Blog' })).toBeInTheDocument();
  expect(screen.getByText(`${feedGraph.edges.length} links`)).toBeInTheDocument();
});

test('followed and candidate feeds get different colours', async () => {
  renderRoute('/graph');
  const followed = await screen.findByRole('button', { name: 'Metadata' });
  const candidate = screen.getByRole('button', { name: 'Linked Blog' });
  expect(followed.dataset.color).toBeTruthy();
  expect(candidate.dataset.color).toBeTruthy();
  expect(followed.dataset.color).not.toBe(candidate.dataset.color);
});

// The stub prints the label string the tooltip would get; the tooltip renders it as HTML, so escaped = shown as text.
test('a feed title with markup is shown as text', async () => {
  const [followed, candidate] = feedGraph.nodes;
  server.use(graph({ ...feedGraph, nodes: [followed!, { ...candidate!, title: '<b>C++</b> & co' }] }));
  renderRoute('/graph');
  expect(await screen.findByRole('button', { name: '&lt;b&gt;C++&lt;/b&gt; &amp; co' })).toBeInTheDocument();
});

test('a feed with an empty title is named by its site', async () => {
  const [followed, candidate] = feedGraph.nodes;
  server.use(graph({ ...feedGraph, nodes: [followed!, { ...candidate!, title: '' }] }));
  renderRoute('/graph');
  expect(await screen.findByRole('button', { name: 'https://linked.example' })).toBeInTheDocument();
});

test('clicking a feed opens its page', async () => {
  const { router } = renderRoute('/graph');
  await userEvent.click(await screen.findByRole('button', { name: 'Linked Blog' }));
  expect(router.state.location.pathname).toBe('/feeds/9');
});

test('the graph shows a skeleton while loading', async () => {
  const response = hold();
  server.use(
    http.get('/api/feeds/graph', async () => {
      await response.wait;
      return HttpResponse.json(feedGraph);
    }),
  );
  renderRoute('/graph');
  expect(await screen.findByLabelText('Loading feed graph')).toBeInTheDocument();
  response.release();
  await screen.findByRole('button', { name: 'Metadata' });
});

test('with no links to show, the graph says when feeds appear', async () => {
  server.use(graph({ nodes: [], edges: [] }));
  renderRoute('/graph');
  expect(await screen.findByText(/No feed links to show yet/)).toBeInTheDocument();
});

test('a failed load shows Retry, which loads the graph', async () => {
  server.use(http.get('/api/feeds/graph', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/graph');
  expect(await screen.findByText(/Couldn't load the feed graph \(500\)/)).toBeInTheDocument();
  server.use(graph(feedGraph));
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Metadata' })).toBeInTheDocument();
});
