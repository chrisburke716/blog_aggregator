import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Snackbar from '@mui/material/Snackbar';

export type ActionNotice = { id: number; text: string; severity: 'success' | 'error'; onUndo?: () => void };

type Props = { notice: ActionNotice | null; open: boolean; undoDisabled: boolean; onClose: () => void };

export function ActionSnackbar({ notice, open, undoDisabled, onClose }: Props) {
  return (
    // The key restarts the hide timer for each new notice: MUI only restarts it when `open` changes.
    // Undo gets longer, so keyboard users can reach it. A click elsewhere doesn't close it.
    <Snackbar
      key={notice?.id}
      open={open}
      autoHideDuration={notice?.onUndo ? 10000 : 6000}
      onClose={(_, reason) => {
        if (reason !== 'clickaway') onClose();
      }}
    >
      {/* Snackbar needs a child element even while closed, so keep the Alert mounted. */}
      <Alert
        severity={notice?.severity ?? 'success'}
        variant="filled"
        onClose={onClose}
        action={
          notice?.onUndo && (
            <Button color="inherit" size="small" disabled={undoDisabled} onClick={notice.onUndo}>
              Undo
            </Button>
          )
        }
      >
        {notice?.text}
      </Alert>
    </Snackbar>
  );
}
