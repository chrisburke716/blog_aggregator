import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Snackbar from '@mui/material/Snackbar';

export type ActionNotice = { text: string; severity: 'success' | 'error'; onUndo?: () => void };

type Props = { notice: ActionNotice | null; open: boolean; onClose: () => void };

export function ActionSnackbar({ notice, open, onClose }: Props) {
  return (
    <Snackbar open={open} autoHideDuration={6000} onClose={onClose}>
      {/* Snackbar needs a child element even while closed, so keep the Alert mounted. */}
      <Alert
        severity={notice?.severity ?? 'success'}
        variant="filled"
        onClose={onClose}
        action={
          notice?.onUndo && (
            <Button color="inherit" size="small" onClick={notice.onUndo}>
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
