import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogContentText from '@mui/material/DialogContentText';
import DialogTitle from '@mui/material/DialogTitle';
import { useNavigate } from '@tanstack/react-router';
import { useState } from 'react';
import type { Schemas } from '../../api/client';
import { useRemoveFeed } from '../../api/feeds';
import { feedName } from '../../format';

type Props = { feed: Schemas['FeedResponse'] };

/** "Remove feed" with a confirm dialog; on success it goes back to All feeds. */
export function RemoveFeedButton({ feed }: Props) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  // Lifted from the dialog body: closing mid-request would unmount it and drop the navigation.
  const remove = useRemoveFeed();

  function close() {
    if (remove.isPending) return;
    remove.reset();
    setOpen(false);
  }

  return (
    <>
      <Button color="error" onClick={() => setOpen(true)}>
        Remove feed
      </Button>
      <Dialog open={open} onClose={close}>
        <DialogTitle>Stop following {feedName(feed)}?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Its articles are hidden; adding the feed again brings them back.
          </DialogContentText>
          {remove.error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              Couldn&apos;t remove the feed ({remove.error.message})
            </Alert>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={close} disabled={remove.isPending}>
            Cancel
          </Button>
          <Button
            color="error"
            variant="contained"
            disabled={remove.isPending}
            onClick={() => remove.mutate(feed.id, { onSuccess: () => void navigate({ to: '/feeds' }) })}
          >
            {remove.isPending ? 'Removing…' : 'Remove'}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
