import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Link from '@mui/material/Link';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import type { Schemas } from '../api/client';
import { useFeed } from '../api/feeds';
import { NavLink } from '../components/NavLink';
import { ArticlesView } from '../features/articles/ArticlesView';
import { RefreshButton } from '../features/articles/RefreshButton';
import { SortToggle } from '../features/articles/SortToggle';
import { FollowFeedButton } from '../features/feeds/FollowFeedButton';
import { RemoveFeedButton } from '../features/feeds/RemoveFeedButton';
import { feedName } from '../format';
import { feedsLayoutRoute, validateListSearch } from './feeds';

export const feedRoute = createRoute({
  getParentRoute: () => feedsLayoutRoute,
  path: '/feeds/$feedId',
  validateSearch: validateListSearch,
  component: FeedPage,
});

function FeedPage() {
  const { feedId } = feedRoute.useParams();
  return /^\d+$/.test(feedId) ? <FeedLookup key={feedId} id={Number(feedId)} /> : <NotFollowed />;
}

function FeedLookup({ id }: { id: number }) {
  const { data: feed, error, isPending, isFetching, refetch } = useFeed(id);

  if (isPending)
    return (
      <Stack spacing={2} role="status" aria-label="Loading feed">
        <Skeleton variant="text" height={56} width="60%" />
        <Skeleton variant="rounded" height={72} />
      </Stack>
    );
  // Only without data: a failed background refetch keeps the page.
  if (error && feed === undefined)
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load the feed ({error.message})
      </Alert>
    );
  // Re-following a removed feed isn't offered here: that is Add feed's job.
  if (!feed || feed.status === 'removed') return <NotFollowed />;
  return <FeedView feed={feed} />;
}

function NotFollowed() {
  return (
    <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
      <Typography variant="h1">You don&apos;t follow this feed</Typography>
      <NavLink to="/feeds">Back to all feeds</NavLink>
    </Stack>
  );
}

function FeedView({ feed }: { feed: Schemas['FeedResponse'] }) {
  const { page = 1, sort } = feedRoute.useSearch();
  const candidate = feed.status === 'candidate';
  const navigate = feedRoute.useNavigate();
  const goToPage = (p: number) => navigate({ search: { page: p > 1 ? p : undefined, sort } });

  return (
    <Stack spacing={3}>
      <Stack direction="row" spacing={2} sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Stack sx={{ minWidth: 0 }}>
          <Typography variant="h1" sx={{ overflowWrap: 'anywhere' }}>
            {feedName(feed)}
          </Typography>
          {candidate && <Typography color="text.secondary">Suggested feed: not followed</Typography>}
          {/* site_url is the feed's own <link>, unchecked: never put a javascript: URL in href. */}
          {feed.site_url && /^https?:\/\//i.test(feed.site_url) && (
            <Link href={feed.site_url} target="_blank" rel="noopener noreferrer">
              Visit site
            </Link>
          )}
        </Stack>
        <Stack direction="row" spacing={1} sx={{ flexShrink: 0 }}>
          <SortToggle value={sort} onChange={(s) => navigate({ search: { sort: s } })} />
          {candidate ? <FollowFeedButton feed={feed} /> : <RemoveFeedButton feed={feed} />}
          {!candidate && <RefreshButton onRefreshed={() => goToPage(1)} />}
        </Stack>
      </Stack>
      {feed.last_fetch_status === 'error' && (
        <Alert severity="warning">Last fetch failed: {feed.last_fetch_error ?? 'unknown error'}</Alert>
      )}
      <ArticlesView
        filters={{ feed_id: feed.id, sort }}
        page={page}
        onPageChange={goToPage}
        emptyText={
          candidate
            ? 'No articles from this feed yet. Follow it to fetch them.'
            : 'No articles yet. Press Refresh to fetch your feeds.'
        }
      />
    </Stack>
  );
}
