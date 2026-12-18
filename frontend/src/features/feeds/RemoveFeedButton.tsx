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

  return (
    <>
      <Button color="error" onClick={() => setOpen(true)}>
        Remove feed
      </Button>
      <Dialog open={open} onClose={() => setOpen(false)}>
        {/* Unmounted when closed, so reopening clears an old error. */}
        <ConfirmRemove
          feed={feed}
          onCancel={() => setOpen(false)}
          onRemoved={() => void navigate({ to: '/' })}
        />
      </Dialog>
    </>
  );
}

type ConfirmProps = Props & { onCancel: () => void; onRemoved: () => void };

function ConfirmRemove({ feed, onCancel, onRemoved }: ConfirmProps) {
  const remove = useRemoveFeed();
  return (
    <>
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
        <Button onClick={onCancel}>Cancel</Button>
        <Button
          color="error"
          variant="contained"
          disabled={remove.isPending}
          onClick={() => remove.mutate(feed.id, { onSuccess: onRemoved })}
        >
          {remove.isPending ? 'Removing…' : 'Remove'}
        </Button>
      </DialogActions>
    </>
  );
}
