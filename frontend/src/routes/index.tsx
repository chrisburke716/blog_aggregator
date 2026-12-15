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
  const { data, error, isPending, refetch } = useHealth();

  if (isPending) return <Skeleton variant="rounded" height={48} aria-label="Checking backend" />;
  if (error)
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" onClick={() => refetch()}>
            Retry
          </Button>
        }
      >
        Backend unavailable ({error.message})
      </Alert>
    );
  return <Alert severity="success">Backend OK{data.database ? ', database connected' : ''}</Alert>;
}
