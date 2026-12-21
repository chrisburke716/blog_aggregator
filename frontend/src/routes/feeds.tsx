import type { ListSort } from '../api/documents';
import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import { createRoute, Outlet } from '@tanstack/react-router';
import { FeedSidebar } from '../features/feeds/FeedSidebar';
import { rootRoute } from './__root';

/** Layout for the article list pages (All feeds, one feed): the feeds sidebar beside the list. */
export const feedsLayoutRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: 'feeds',
  component: FeedsLayout,
});

export type ListSearch = { page?: number; sort?: ListSort };

// Page 1 and Newest are the bare URL, so links without them and the defaults agree.
export function validateListSearch(search: Record<string, unknown>): ListSearch {
  const page = Number(search.page);
  return {
    page: Number.isInteger(page) && page > 1 ? page : undefined,
    sort: search.sort === 'priority' ? 'priority' : undefined,
  };
}

function FeedsLayout() {
  return (
    <Container maxWidth="lg">
      <Stack direction="row" spacing={4} sx={{ alignItems: 'flex-start' }}>
        <FeedSidebar />
        <Stack sx={{ flex: 1, minWidth: 0 }}>
          <Outlet />
        </Stack>
      </Stack>
    </Container>
  );
}
