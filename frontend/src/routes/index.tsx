import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Pagination from '@mui/material/Pagination';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { useDocuments } from '../api/documents';
import { NavLink } from '../components/NavLink';
import { ArticleList } from '../features/articles/ArticleList';
import { RefreshButton } from '../features/articles/RefreshButton';
import { rootRoute } from './__root';

const PAGE_SIZE = 25;

export const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  // Page 1 is the bare URL, so links to '/' and the default agree.
  validateSearch: (search: Record<string, unknown>): { page?: number } => {
    const page = Number(search.page);
    return { page: Number.isInteger(page) && page > 1 ? page : undefined };
  },
  component: HomePage,
});

function HomePage() {
  const { page = 1 } = indexRoute.useSearch();
  const navigate = indexRoute.useNavigate();
  const goToPage = (p: number) => navigate({ search: { page: p > 1 ? p : undefined } });

  return (
    <Stack spacing={3}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h1">Articles</Typography>
        {/* Back to page 1: new articles shift every later page. */}
        <RefreshButton onRefreshed={() => goToPage(1)} />
      </Stack>
      <ArticlesView page={page} onPageChange={goToPage} />
    </Stack>
  );
}

type ViewProps = { page: number; onPageChange: (page: number) => void };

function ArticlesView({ page, onPageChange }: ViewProps) {
  const { data, error, isPending, isFetching, isPlaceholderData, refetch } = useDocuments({
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });

  // Also covers Retry before the first success: a query that never had data goes back to `pending` on refetch.
  if (isPending)
    return (
      <Stack spacing={2} role="status" aria-label="Loading articles">
        {[1, 2, 3, 4, 5].map((n) => (
          <Skeleton key={n} variant="rounded" height={72} />
        ))}
      </Stack>
    );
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
        Couldn&apos;t load articles ({error.message})
      </Alert>
    );
  if (data.total === 0)
    return (
      <Typography color="text.secondary">No articles yet. Press Refresh to fetch your feeds.</Typography>
    );
  if (data.items.length === 0)
    return (
      <Typography color="text.secondary">
        This page is past the end of the list. <NavLink to="/">Go to the first page</NavLink>
      </Typography>
    );

  const pageCount = Math.ceil(data.total / PAGE_SIZE);
  return (
    <Stack spacing={2}>
      <ArticleList items={data.items} loading={isPlaceholderData} />
      {pageCount > 1 && (
        <Pagination
          count={pageCount}
          page={page}
          onChange={(_, p) => onPageChange(p)}
          sx={{ alignSelf: 'center' }}
        />
      )}
    </Stack>
  );
}
