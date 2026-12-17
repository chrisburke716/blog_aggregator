import Alert, { type AlertColor } from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Snackbar from '@mui/material/Snackbar';
import { useState } from 'react';
import type { Schemas } from '../../api/client';
import { useRefreshFeeds } from '../../api/feeds';

type Props = { onRefreshed: () => void };
type Notice = { severity: AlertColor; text: string };

export function RefreshButton({ onRefreshed }: Props) {
  const refresh = useRefreshFeeds();
  // Separate from `open`: the Alert keeps its text while the Snackbar fades out.
  const [notice, setNotice] = useState<Notice | null>(null);
  const [open, setOpen] = useState(false);

  function handleClick() {
    refresh.mutate(undefined, {
      onSuccess: (results) => {
        setNotice(summarize(results));
        setOpen(true);
        onRefreshed();
      },
      onError: (error) => {
        setNotice({ severity: 'error', text: `Refresh failed (${error.message})` });
        setOpen(true);
      },
    });
  }

  return (
    <>
      <Button variant="outlined" disabled={refresh.isPending} onClick={handleClick}>
        {refresh.isPending ? 'Refreshing…' : 'Refresh'}
      </Button>
      <Snackbar open={open} autoHideDuration={6000} onClose={() => setOpen(false)}>
        {/* Snackbar needs a child element even while closed, so keep the Alert mounted. */}
        <Alert severity={notice?.severity ?? 'info'} onClose={() => setOpen(false)} variant="filled">
          {notice?.text}
        </Alert>
      </Snackbar>
    </>
  );
}

function summarize(results: Schemas['RefreshResponse'][]): Notice {
  if (results.length === 0) return { severity: 'info', text: 'No active feeds to refresh' };
  const added = results.reduce((sum, r) => sum + r.new, 0);
  const failed = results.filter((r) => r.status === 'error').map((r) => r.feed_title ?? `feed ${r.feed_id}`);
  const parts = [added === 0 ? 'No new articles' : `${added} new article${added === 1 ? '' : 's'}`];
  if (failed.length) parts.push(`Failed: ${failed.join(', ')}`);
  return { severity: failed.length ? 'warning' : 'success', text: parts.join('. ') };
}
