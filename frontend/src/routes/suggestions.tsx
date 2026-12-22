import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { validateListSearch } from './feeds';

export const suggestionsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  validateSearch: (search: Record<string, unknown>) => ({ page: validateListSearch(search).page }),
  component: SuggestionsPage,
});

function SuggestionsPage() {
  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        <Typography variant="h1">Suggestions</Typography>
      </Stack>
    </Container>
  );
}
