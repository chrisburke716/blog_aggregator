import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import Snackbar from '@mui/material/Snackbar';
import TextField from '@mui/material/TextField';
import { useNavigate } from '@tanstack/react-router';
import { useState, type FormEvent } from 'react';
import type { Schemas } from '../../api/client';
import { useAddFeed } from '../../api/feeds';
import { feedName } from '../../format';

/** "Add feed" button with its dialog; on success it opens the feed's page and confirms in a snackbar. */
export function AddFeedButton() {
  const navigate = useNavigate();
  const [dialogOpen, setDialogOpen] = useState(false);
  // Lifted from the form: closing mid-request would unmount it and drop the success step.
  const addFeed = useAddFeed();
  // Separate from `noticeOpen`: the Alert keeps its text while the Snackbar fades out.
  const [notice, setNotice] = useState('');
  const [noticeOpen, setNoticeOpen] = useState(false);

  function close() {
    if (addFeed.isPending) return;
    addFeed.reset();
    setDialogOpen(false);
  }

  function handleAdded(feed: Schemas['FeedResponse'], created: boolean) {
    setDialogOpen(false);
    setNotice(`${created ? 'Following' : 'Already following'} ${feedName(feed)}`);
    setNoticeOpen(true);
    void navigate({ to: '/feeds/$feedId', params: { feedId: String(feed.id) } });
  }

  return (
    <>
      <Button variant="outlined" fullWidth sx={{ mb: 1 }} onClick={() => setDialogOpen(true)}>
        Add feed
      </Button>
      <Dialog open={dialogOpen} onClose={close} fullWidth maxWidth="sm">
        {/* Unmounted when closed, so reopening starts with an empty field. */}
        <AddFeedForm
          pending={addFeed.isPending}
          error={addFeed.error}
          onCancel={close}
          onSubmit={(url) =>
            addFeed.mutate(url, { onSuccess: ({ feed, created }) => handleAdded(feed, created) })
          }
        />
      </Dialog>
      <Snackbar open={noticeOpen} autoHideDuration={6000} onClose={() => setNoticeOpen(false)}>
        <Alert severity="success" onClose={() => setNoticeOpen(false)} variant="filled">
          {notice}
        </Alert>
      </Snackbar>
    </>
  );
}

type FormProps = {
  pending: boolean;
  error: Error | null;
  onCancel: () => void;
  onSubmit: (url: string) => void;
};

function AddFeedForm({ pending, error, onCancel, onSubmit }: FormProps) {
  const [url, setUrl] = useState('');

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    onSubmit(url.trim());
  }

  return (
    // noValidate: the browser would reject "example.com" with its own popup; the API's message says what to type.
    <form onSubmit={handleSubmit} noValidate>
      <DialogTitle>Add a feed</DialogTitle>
      <DialogContent>
        <TextField
          fullWidth
          margin="dense"
          type="url"
          label="Feed or homepage URL"
          placeholder="https://example.com"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
        />
        {error && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {error.message}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} disabled={pending}>
          Cancel
        </Button>
        <Button type="submit" variant="contained" disabled={!url.trim() || pending}>
          {pending ? 'Adding…' : 'Add'}
        </Button>
      </DialogActions>
    </form>
  );
}
