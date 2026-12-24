import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { ArticlesView } from '../features/articles/ArticlesView';
import { RefreshButton } from '../features/articles/RefreshButton';
import { SortToggle } from '../features/articles/SortToggle';
import { feedsLayoutRoute, validateListSearch } from './feeds';

export const allFeedsRoute = createRoute({
  getParentRoute: () => feedsLayoutRoute,
  path: '/feeds',
  validateSearch: validateListSearch,
  component: AllFeedsPage,
});

function AllFeedsPage() {
  const { page = 1, sort } = allFeedsRoute.useSearch();
  const navigate = allFeedsRoute.useNavigate();
  const goToPage = (p: number) => navigate({ search: { page: p > 1 ? p : undefined, sort } });

  return (
    <Stack spacing={3}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h1">All feeds</Typography>
        <Stack direction="row" spacing={1}>
          <SortToggle value={sort} onChange={(s) => navigate({ search: { sort: s } })} />
          {/* Back to page 1: new articles shift every later page. */}
          <RefreshButton onRefreshed={() => goToPage(1)} />
        </Stack>
      </Stack>
      <ArticlesView
        filters={{ sort, followed: true }}
        page={page}
        onPageChange={goToPage}
        emptyText="No articles yet. Press Refresh to fetch your feeds."
      />
    </Stack>
  );
}
