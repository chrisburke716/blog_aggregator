import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { createLink, createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { validateListSearch } from './feeds';

type LibrarySearch = { tab?: 'done'; page?: number };

export const libraryRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/library',
  // Queue is the bare URL, like page 1.
  validateSearch: (search: Record<string, unknown>): LibrarySearch => ({
    tab: search.tab === 'done' ? 'done' : undefined,
    page: validateListSearch(search).page,
  }),
  component: LibraryPage,
});

const TabLink = createLink(Tab);

function LibraryPage() {
  const { tab } = libraryRoute.useSearch();

  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        <Typography variant="h1">Library</Typography>
        <Tabs value={tab ?? 'queue'}>
          <TabLink value="queue" label="Queue" to="/library" search={{}} />
          <TabLink value="done" label="Done" to="/library" search={{ tab: 'done' }} />
        </Tabs>
      </Stack>
    </Container>
  );
}
