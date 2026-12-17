import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';

export const articleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/articles/$documentId',
  component: ArticlePage,
});

function ArticlePage() {
  return null;
}
