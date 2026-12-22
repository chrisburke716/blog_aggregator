import { createRouter } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { allFeedsRoute } from './routes/allFeeds';
import { articleRoute } from './routes/article';
import { feedRoute } from './routes/feed';
import { feedsLayoutRoute } from './routes/feeds';
import { suggestionsRoute } from './routes/suggestions';

export const routeTree = rootRoute.addChildren([
  feedsLayoutRoute.addChildren([allFeedsRoute, feedRoute]),
  suggestionsRoute,
  articleRoute,
]);

export const router = createRouter({ routeTree });

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
