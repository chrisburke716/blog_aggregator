import { createRouter } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { articleRoute } from './routes/article';
import { feedRoute } from './routes/feed';
import { feedsLayoutRoute } from './routes/feeds';
import { indexRoute } from './routes/index';

export const routeTree = rootRoute.addChildren([
  feedsLayoutRoute.addChildren([indexRoute, feedRoute]),
  articleRoute,
]);

export const router = createRouter({ routeTree });

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
