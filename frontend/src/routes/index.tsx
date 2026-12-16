import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { useHealth } from '../api/health';
import { rootRoute } from './__root';

export const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: HomePage });

export function HomePage() {
  return (
    <Stack spacing={3}>
      <Typography variant="h1">Articles</Typography>
      <Typography color="text.secondary">Nothing here yet. Feeds arrive in M2.</Typography>
      <BackendStatus />
    </Stack>
  );
}

function BackendStatus() {
  const { error, isPending, isFetching, refetch } = useHealth();

  // Also covers Retry before the first success: a query that never had data goes back to `pending` on refetch.
  if (isPending)
    return <Skeleton variant="rounded" height={48} role="status" aria-label="Checking backend" />;
  if (error)
    return (
      <Alert
        severity="error"
        action={
          // Reached when a refetch fails after an earlier success: the query keeps its data and stays in `error`.
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Backend unavailable ({error.message})
      </Alert>
    );
  // A 2xx always means the database answered: the backend returns 503 otherwise.
  return <Alert severity="success">Backend OK, database connected</Alert>;
}
