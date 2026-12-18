import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { ArticlesView } from '../features/articles/ArticlesView';
import { RefreshButton } from '../features/articles/RefreshButton';
import { feedsLayoutRoute, validatePageSearch } from './feeds';

export const indexRoute = createRoute({
  getParentRoute: () => feedsLayoutRoute,
  path: '/',
  validateSearch: validatePageSearch,
  component: AllFeedsPage,
});

function AllFeedsPage() {
  const { page = 1 } = indexRoute.useSearch();
  const navigate = indexRoute.useNavigate();
  const goToPage = (p: number) => navigate({ search: { page: p > 1 ? p : undefined } });

  return (
    <Stack spacing={3}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h1">All feeds</Typography>
        {/* Back to page 1: new articles shift every later page. */}
        <RefreshButton onRefreshed={() => goToPage(1)} />
      </Stack>
      <ArticlesView page={page} onPageChange={goToPage} />
    </Stack>
  );
}
