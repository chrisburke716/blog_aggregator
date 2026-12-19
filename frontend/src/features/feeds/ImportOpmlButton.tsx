import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogContentText from '@mui/material/DialogContentText';
import DialogTitle from '@mui/material/DialogTitle';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemText from '@mui/material/ListItemText';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useState, type FormEvent } from 'react';
import type { Schemas } from '../../api/client';
import { useImportOpml } from '../../api/feeds';

/** "Import OPML" button: uploads another reader's subscription export and shows what happened per feed. */
export function ImportOpmlButton() {
  const [dialogOpen, setDialogOpen] = useState(false);
  // Lifted out of the dialog content so the results survive while the dialog fades out.
  const importOpml = useImportOpml();

  function open() {
    importOpml.reset();
    setDialogOpen(true);
  }

  function close() {
    if (!importOpml.isPending) setDialogOpen(false);
  }

  return (
    <>
      <Button variant="outlined" fullWidth sx={{ mb: 1 }} onClick={open}>
        Import OPML
      </Button>
      <Dialog open={dialogOpen} onClose={close} fullWidth maxWidth="sm">
        <DialogTitle>Import OPML</DialogTitle>
        {importOpml.data ? (
          <ImportResults rows={importOpml.data} onClose={close} />
        ) : (
          <ImportForm
            pending={importOpml.isPending}
            error={importOpml.error}
            onCancel={close}
            onSubmit={(text) => importOpml.mutate(text)}
          />
        )}
      </Dialog>
    </>
  );
}

type FormProps = {
  pending: boolean;
  error: Error | null;
  onCancel: () => void;
  onSubmit: (text: string) => void;
};

function ImportForm({ pending, error, onCancel, onSubmit }: FormProps) {
  const [file, setFile] = useState<File | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (file) onSubmit(await file.text());
  }

  return (
    <form onSubmit={handleSubmit}>
      <DialogContent sx={{ pt: 0 }}>
        <DialogContentText sx={{ mb: 2 }}>
          {pending
            ? 'Importing… Each feed is fetched in turn, so this can take a few minutes for many feeds.'
            : 'Choose a subscription export (.opml) from another feed reader.'}
        </DialogContentText>
        <TextField
          fullWidth
          type="file"
          label="OPML file"
          disabled={pending}
          onChange={(e) => setFile((e.target as HTMLInputElement).files?.[0] ?? null)}
          slotProps={{ inputLabel: { shrink: true }, htmlInput: { accept: '.opml,.xml' } }}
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
        <Button type="submit" variant="contained" disabled={!file || pending}>
          {pending ? 'Importing…' : 'Import'}
        </Button>
      </DialogActions>
    </form>
  );
}

function ImportResults({ rows, onClose }: { rows: Schemas['ImportResult'][]; onClose: () => void }) {
  const count = (status: Schemas['ImportStatus']) => rows.filter((r) => r.status === status).length;
  const added = count('added');
  const already = count('already_following');
  const failedRows = rows.filter((r) => r.status === 'failed');
  const summary =
    added === 0 && failedRows.length === 0
      ? `Nothing new: ${already} already following`
      : [
          [added, 'added'],
          [already, 'already following'],
          [failedRows.length, 'failed'],
        ]
          .filter(([n]) => n)
          .map(([n, label]) => `${n} ${label}`)
          .join(', ');

  return (
    <>
      <DialogContent sx={{ pt: 0 }}>
        <Typography>{summary}</Typography>
        {failedRows.length > 0 && (
          <List dense>
            {failedRows.map((r) => (
              <ListItem key={r.url} disableGutters>
                <ListItemText
                  primary={r.url}
                  secondary={r.error}
                  slotProps={{ primary: { sx: { wordBreak: 'break-all' } } }}
                />
              </ListItem>
            ))}
          </List>
        )}
      </DialogContent>
      <DialogActions>
        <Button variant="contained" onClick={onClose}>
          Close
        </Button>
      </DialogActions>
    </>
  );
}
