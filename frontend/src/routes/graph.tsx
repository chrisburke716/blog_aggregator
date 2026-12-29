import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Container from '@mui/material/Container';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { useFeedGraph } from '../api/feeds';
import { FeedGraph } from '../features/feeds/FeedGraph';
import { rootRoute } from './__root';

export const graphRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/graph',
  component: GraphPage,
});

function GraphPage() {
  return (
    <Container maxWidth="xl">
      <Stack spacing={2}>
        <Typography variant="h1">Feed graph</Typography>
        <GraphView />
      </Stack>
    </Container>
  );
}

function GraphView() {
  const { data, error, isPending, isFetching, refetch } = useFeedGraph();
  const navigate = graphRoute.useNavigate();

  if (isPending)
    return <Skeleton variant="rounded" height={480} role="status" aria-label="Loading feed graph" />;
  if (error && data === undefined)
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load the feed graph ({error.message})
      </Alert>
    );
  if (data.edges.length === 0)
    return (
      <Typography color="text.secondary">
        No feed links to show yet: a feed appears here once articles from feeds you follow link to it twice.
      </Typography>
    );
  return (
    <FeedGraph
      graph={data}
      onOpenFeed={(id) => navigate({ to: '/feeds/$feedId', params: { feedId: String(id) } })}
    />
  );
}
