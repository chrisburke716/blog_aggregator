import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { ArticlesView } from '../features/articles/ArticlesView';
import { rootRoute } from './__root';
import { validateListSearch } from './feeds';

export const suggestionsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  validateSearch: (search: Record<string, unknown>) => ({ page: validateListSearch(search).page }),
  component: SuggestionsPage,
});

// Unscored articles predate the scoring cutoff, so they stay in Feeds only.
const filters = { triage: 'new', done: false, scored: true, sort: 'priority' } as const;

function SuggestionsPage() {
  const { page = 1 } = suggestionsRoute.useSearch();
  const navigate = suggestionsRoute.useNavigate();

  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        <Typography variant="h1">Suggestions</Typography>
        <ArticlesView
          filters={filters}
          page={page}
          onPageChange={(p) => navigate({ search: { page: p > 1 ? p : undefined } })}
          undoable
          emptyText="Nothing to triage. New articles show up here once they're scored."
        />
      </Stack>
    </Container>
  );
}
