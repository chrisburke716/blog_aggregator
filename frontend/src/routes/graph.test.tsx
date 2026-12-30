import { fireEvent, screen, waitFor } from '@testing-library/react';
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

// jsdom has no canvas: the stub draws each node as a button and each link as a list item, using the same
// accessors and handlers the canvas would.
vi.mock('react-force-graph-2d', () => ({
  default: ({
    graphData,
    nodeLabel,
    nodeColor,
    linkColor,
    linkWidth,
    linkDirectionalArrowLength,
    onNodeClick,
    onNodeHover,
    onBackgroundClick,
  }: Props) => (
    <div>
      {graphData?.nodes.map((node) => (
        <button
          key={String(node.id)}
          type="button"
          data-color={typeof nodeColor === 'function' ? nodeColor(node) : nodeColor}
          onClick={(e) => onNodeClick?.(node, e.nativeEvent)}
          onMouseEnter={() => onNodeHover?.(node, null)}
          onMouseLeave={() => onNodeHover?.(null, node)}
        >
          {typeof nodeLabel === 'function' ? String(nodeLabel(node)) : ''}
        </button>
      ))}
      <button type="button" onClick={(e) => onBackgroundClick?.(e.nativeEvent)}>
        background
      </button>
      <ul>
        {graphData?.links.map((link) => (
          <li
            key={`${String(link.source)}-${String(link.target)}`}
            data-color={typeof linkColor === 'function' ? linkColor(link) : linkColor}
            data-width={typeof linkWidth === 'function' ? linkWidth(link) : linkWidth}
            data-arrow={
              typeof linkDirectionalArrowLength === 'function'
                ? linkDirectionalArrowLength(link)
                : linkDirectionalArrowLength
            }
          >
            {`${String(link.source)}->${String(link.target)}`}
          </li>
        ))}
      </ul>
      <span>{graphData?.links.length} links</span>
    </div>
  ),
}));

// The tooltip label is "<escaped name><br><counts>"; feeds are found by the name before the break.
const feed = (name: string) =>
  screen.findByRole('button', { name: (label) => label.startsWith(`${name}<br>`) });
const link = (from: number, to: number) => screen.getByText(`${from}->${to}`);

const graph = (body: Schemas['FeedGraphResponse']) =>
  http.get('/api/feeds/graph', () => HttpResponse.json(body));

test('the app bar opens the graph, which draws every feed and link', async () => {
  renderRoute('/');
  await userEvent.click(await screen.findByRole('link', { name: 'Graph' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Feed graph' })).toBeInTheDocument();
  expect(await feed('Metadata')).toBeInTheDocument();
  expect(await feed('Linked Blog')).toBeInTheDocument();
  expect(screen.getByText(`${feedGraph.edges.length} links`)).toBeInTheDocument();
});

test('followed and candidate feeds get different colours', async () => {
  renderRoute('/graph');
  const followed = await feed('Metadata');
  const candidate = await feed('Linked Blog');
  expect(followed.dataset.color).toBeTruthy();
  expect(candidate.dataset.color).toBeTruthy();
  expect(followed.dataset.color).not.toBe(candidate.dataset.color);
});

// The stub prints the label string the tooltip would get; the tooltip renders it as HTML, so escaped = shown as text.
test('a feed title with markup is shown as text', async () => {
  const [followed, candidate] = feedGraph.nodes;
  server.use(graph({ ...feedGraph, nodes: [followed!, { ...candidate!, title: '<b>C++</b> & co' }] }));
  renderRoute('/graph');
  expect(await feed('&lt;b&gt;C++&lt;/b&gt; &amp; co')).toBeInTheDocument();
});

test('a feed with an empty title is named by its site', async () => {
  const [followed, candidate] = feedGraph.nodes;
  server.use(graph({ ...feedGraph, nodes: [followed!, { ...candidate!, title: '' }] }));
  renderRoute('/graph');
  expect(await feed('https://linked.example')).toBeInTheDocument();
});

// Two followed feeds linking each other's way and one suggested feed; the followed→followed edge comes first.
const twoFollowed: Schemas['FeedGraphResponse'] = {
  nodes: [
    ...feedGraph.nodes,
    { id: 2, title: 'Other', site_url: 'https://other.example', status: 'active', cited: 0 },
  ],
  edges: [{ source: 2, target: 1, articles: 2 }, ...feedGraph.edges],
};

test('the hover card gives the counts that put a feed on the graph', async () => {
  renderRoute('/graph');
  expect(await feed('Linked Blog')).toHaveAccessibleName('Linked Blog<br>suggested · cited 4 · 1 source');
});

test('links between followed feeds stand out and are drawn on top', async () => {
  server.use(graph(twoFollowed));
  renderRoute('/graph');
  await feed('Other');
  const between = link(2, 1);
  const toSuggested = link(1, 9);
  expect(between.dataset.color).not.toBe(toSuggested.dataset.color);
  expect(Number(between.dataset.width)).toBeGreaterThan(Number(toSuggested.dataset.width));
  expect(Number(between.dataset.arrow)).toBeGreaterThan(0);
  expect(Number(toSuggested.dataset.arrow)).toBe(0);
  const items = screen.getAllByRole('listitem').map((li) => li.textContent);
  expect(items).toEqual(['1->9', '2->1']);
});

test('hovering a feed fades links that do not touch it until the mouse leaves', async () => {
  server.use(graph(twoFollowed));
  renderRoute('/graph');
  const suggested = await feed('Linked Blog');
  const before = link(2, 1).dataset.color;
  const ownBefore = link(1, 9).dataset.color;
  await userEvent.hover(suggested);
  expect(link(2, 1).dataset.color).not.toBe(before);
  expect(link(1, 9).dataset.color).toBe(ownBefore);
  await userEvent.unhover(suggested);
  expect(link(2, 1).dataset.color).toBe(before);
});

test('hovering a feed fades the feeds it does not link to', async () => {
  server.use(graph(twoFollowed));
  renderRoute('/graph');
  const suggested = await feed('Linked Blog');
  const other = await feed('Other');
  const before = other.dataset.color;
  await userEvent.hover(suggested);
  expect(other.dataset.color).not.toBe(before);
});

// The library keeps hit-testing the last pointer position, so leaving the canvas from a feed never unhovers it.
test('moving the mouse off the graph clears the hover highlight', async () => {
  server.use(graph(twoFollowed));
  renderRoute('/graph');
  const suggested = await feed('Linked Blog');
  const before = link(2, 1).dataset.color;
  await userEvent.hover(suggested);
  fireEvent.pointerLeave(screen.getByRole('img', { name: /Feed citation graph/ }));
  expect(link(2, 1).dataset.color).toBe(before);
});

describe('pinning', () => {
  // Clicks seconds apart, so two clicks never count as a double-click.
  beforeEach(() => {
    let now = 0;
    vi.spyOn(Date, 'now').mockImplementation(() => (now += 5000));
  });
  afterEach(() => vi.restoreAllMocks());

  test('a click pins the highlight: it outlasts the mouse and ignores hovering elsewhere', async () => {
    server.use(graph(twoFollowed));
    const { router } = renderRoute('/graph');
    const suggested = await feed('Linked Blog');
    const unfaded = link(2, 1).dataset.color;
    await userEvent.click(suggested);
    await userEvent.unhover(suggested);
    await userEvent.hover(await feed('Other'));
    expect(link(2, 1).dataset.color).not.toBe(unfaded);
    expect(router.state.location.pathname).toBe('/graph');
  });

  test('clicking the pinned feed again or the background unpins it', async () => {
    server.use(graph(twoFollowed));
    renderRoute('/graph');
    const suggested = await feed('Linked Blog');
    const unfaded = link(2, 1).dataset.color;
    await userEvent.click(suggested);
    await userEvent.click(suggested);
    await userEvent.unhover(suggested);
    expect(link(2, 1).dataset.color).toBe(unfaded);
    await userEvent.click(suggested);
    await userEvent.unhover(suggested);
    await userEvent.click(screen.getByRole('button', { name: 'background' }));
    expect(link(2, 1).dataset.color).toBe(unfaded);
  });

  test('a pinned feed that drops out of the graph stops fading the rest', async () => {
    server.use(graph(twoFollowed));
    const { queryClient } = renderRoute('/graph');
    const suggested = await feed('Linked Blog');
    const unfaded = link(2, 1).dataset.color;
    await userEvent.click(suggested);
    await userEvent.unhover(suggested);
    server.use(
      graph({
        nodes: twoFollowed.nodes.filter((n) => n.id !== 9),
        edges: [{ source: 2, target: 1, articles: 2 }],
      }),
    );
    await queryClient.invalidateQueries();
    await waitFor(() => expect(screen.queryByText('1->9')).not.toBeInTheDocument());
    expect(link(2, 1).dataset.color).toBe(unfaded);
  });
});

test('double-clicking a feed opens its page', async () => {
  const { router } = renderRoute('/graph');
  await userEvent.dblClick(await feed('Linked Blog'));
  expect(router.state.location.pathname).toBe('/feeds/9');
});

test('the legend explains the lines and how to use the graph', async () => {
  renderRoute('/graph');
  expect(await screen.findByText('Between followed feeds')).toBeInTheDocument();
  expect(screen.getByText('To suggested feeds')).toBeInTheDocument();
  expect(screen.getByText(/click to pin · double-click to open/)).toBeInTheDocument();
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
  await feed('Metadata');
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
  expect(await feed('Metadata')).toBeInTheDocument();
});
