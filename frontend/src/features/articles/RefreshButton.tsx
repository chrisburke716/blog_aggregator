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
  const [notice, setNotice] = useState<Notice | null>(null);

  function handleClick() {
    refresh.mutate(undefined, {
      onSuccess: (results) => {
        setNotice(summarize(results));
        onRefreshed();
      },
      onError: (error) => setNotice({ severity: 'error', text: `Refresh failed (${error.message})` }),
    });
  }

  return (
    <>
      <Button variant="outlined" disabled={refresh.isPending} onClick={handleClick}>
        {refresh.isPending ? 'Refreshing…' : 'Refresh'}
      </Button>
      <Snackbar open={notice !== null} autoHideDuration={6000} onClose={() => setNotice(null)}>
        {/* Snackbar needs a child element even while closed, so keep the Alert mounted. */}
        <Alert severity={notice?.severity ?? 'info'} onClose={() => setNotice(null)} variant="filled">
          {notice?.text}
        </Alert>
      </Snackbar>
    </>
  );
}

function summarize(results: Schemas['RefreshResponse'][]): Notice {
  const added = results.reduce((sum, r) => sum + r.new, 0);
  const failed = results.filter((r) => r.status === 'error').map((r) => r.feed_title ?? `feed ${r.feed_id}`);
  const parts = [added === 0 ? 'No new articles' : `${added} new article${added === 1 ? '' : 's'}`];
  if (failed.length) parts.push(`Failed: ${failed.join(', ')}`);
  return { severity: failed.length ? 'warning' : 'success', text: parts.join('. ') };
}
