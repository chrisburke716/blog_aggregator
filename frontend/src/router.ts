import { createRouter } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { articleRoute } from './routes/article';
import { indexRoute } from './routes/index';

export const routeTree = rootRoute.addChildren([indexRoute, articleRoute]);

export const router = createRouter({ routeTree });

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
