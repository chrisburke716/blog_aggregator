import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { createLink, createRoute } from '@tanstack/react-router';
import { ArticlesView } from '../features/articles/ArticlesView';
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

// Every button shown takes its row out of the tab, which is what makes `undoable` right. No Dismiss in Queue
// (same as unsave here) and no Save in Done (doesn't change the list): settled in T-029.
// shortcut: Undo replays save/done, which restamps triaged_at/done_at, so the row comes back at the top of
// page 1 rather than where it was; restore the old timestamp in the backend if that bites.
const tabs = {
  queue: {
    filters: { triage: 'saved', done: false, sort: 'triaged' },
    actions: ['save', 'done'],
    emptyText: 'Nothing saved. Save articles from Suggestions or Feeds to read them later.',
  },
  done: {
    filters: { done: true, sort: 'done' },
    actions: ['done'],
    emptyText: 'Nothing done yet. Articles you mark done show up here.',
  },
} as const;

function LibraryPage() {
  const { tab = 'queue', page = 1 } = libraryRoute.useSearch();
  const navigate = libraryRoute.useNavigate();
  const { filters, actions, emptyText } = tabs[tab];

  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        <Typography variant="h1">Library</Typography>
        <Tabs value={tab}>
          <TabLink value="queue" label="Queue" to="/library" search={{}} />
          <TabLink value="done" label="Done" to="/library" search={{ tab: 'done' }} />
        </Tabs>
        <ArticlesView
          // Remount per tab so the undo snackbar doesn't carry over.
          key={tab}
          filters={filters}
          actions={actions}
          page={page}
          onPageChange={(p) => navigate({ search: (s) => ({ ...s, page: p > 1 ? p : undefined }) })}
          undoable
          emptyText={emptyText}
        />
      </Stack>
    </Container>
  );
}
