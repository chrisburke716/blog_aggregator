import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { Schemas } from '../../api/client';
import { useAddFeed } from '../../api/feeds';

/** Follows a suggested feed. No confirm: Remove feed undoes it, and the page switching to Remove is the feedback. */
export function FollowFeedButton({ feed }: { feed: Schemas['FeedResponse'] }) {
  const follow = useAddFeed();
  return (
    <Stack sx={{ alignItems: 'flex-end' }}>
      <Button variant="contained" disabled={follow.isPending} onClick={() => follow.mutate(feed.feed_url)}>
        {follow.isPending ? 'Following…' : 'Follow feed'}
      </Button>
      {follow.error && (
        <Typography variant="body2" color="error" role="alert">
          {follow.error.message}
        </Typography>
      )}
    </Stack>
  );
}
