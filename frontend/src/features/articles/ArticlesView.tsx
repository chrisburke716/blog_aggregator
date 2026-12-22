import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Pagination from '@mui/material/Pagination';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { Navigate } from '@tanstack/react-router';
import { useState } from 'react';
import type { Schemas } from '../../api/client';
import {
  type DocumentAction,
  type DocumentListParams,
  reverseAction,
  type UndoableAction,
  useDocumentAction,
  useDocuments,
} from '../../api/documents';
import { type ActionNotice, ActionSnackbar } from './ActionSnackbar';
import type { ArticleButton } from './ArticleActions';
import { ArticleList } from './ArticleList';

const PAGE_SIZE = 25;

type Props = {
  filters: Omit<DocumentListParams, 'limit' | 'offset'>;
  page: number;
  onPageChange: (page: number) => void;
  emptyText: string;
  actions?: readonly ArticleButton[];
  /** The list's filters drop a row once it's acted on, so offer Undo. Elsewhere the row's buttons undo it. */
  undoable?: boolean;
};

const actionText: Record<UndoableAction, (title: string) => string> = {
  save: (t) => `Saved “${t}”`,
  dismiss: (t) => `Dismissed “${t}”`,
  done: (t) => `Marked “${t}” done`,
  unsave: (t) => `Removed “${t}” from the queue`,
  undone: (t) => `Marked “${t}” not done`,
};

export function ArticlesView({ undoable = false, ...listProps }: Props) {
  const act = useDocumentAction();
  // Separate from `open`: the Alert keeps its text while the Snackbar fades out.
  const [notice, setNotice] = useState<ActionNotice | null>(null);
  const [open, setOpen] = useState(false);

  function show(n: Omit<ActionNotice, 'id'>) {
    setNotice({ ...n, id: Date.now() });
    setOpen(true);
  }

  // `undo` marks the reverse move, which must not offer its own Undo.
  function handleAction(doc: Schemas['DocumentListItem'], action: DocumentAction, undo = false) {
    act.mutate(
      { id: doc.id, action },
      {
        onSuccess: () => {
          if (undoable && !undo && action in actionText) {
            const undoableAction = action as UndoableAction;
            let undone = false;
            show({
              severity: 'success',
              text: actionText[undoableAction](doc.title ?? 'Untitled'),
              onUndo: () => {
                // A double click lands before the re-render that disables the button.
                if (undone) return;
                undone = true;
                setOpen(false);
                handleAction(doc, reverseAction[undoableAction], true);
              },
            });
          }
        },
        onError: (e) => show({ severity: 'error', text: e.message }),
      },
    );
  }

  // The Snackbar sits outside ListBody's early returns, so Undo survives the list going empty.
  return (
    <>
      {/* One action at a time: a second `mutate` on the same mutation drops the first call's onSuccess/onError. */}
      <ListBody {...listProps} actionsDisabled={act.isPending} onAction={handleAction} />
      <ActionSnackbar
        notice={notice}
        open={open}
        undoDisabled={act.isPending}
        onClose={() => setOpen(false)}
      />
    </>
  );
}

type ListBodyProps = Omit<Props, 'undoable'> & {
  actionsDisabled: boolean;
  onAction: (doc: Schemas['DocumentListItem'], action: DocumentAction) => void;
};

function ListBody({
  filters,
  page,
  onPageChange,
  emptyText,
  actions,
  actionsDisabled,
  onAction,
}: ListBodyProps) {
  const { data, error, isPending, isFetching, isPlaceholderData, refetch } = useDocuments({
    ...filters,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });

  // Also covers Retry before the first success: a query that never had data goes back to `pending` on refetch.
  if (isPending)
    return (
      <Stack spacing={2} role="status" aria-label="Loading articles">
        {[1, 2, 3, 4, 5].map((n) => (
          <Skeleton key={n} variant="rounded" height={72} />
        ))}
      </Stack>
    );
  if (error)
    return (
      <Alert
        severity="error"
        action={
          // Reached when a refetch fails after an earlier success: the query keeps its data and stays in `error`.
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load articles ({error.message})
      </Alert>
    );
  if (data.total === 0) return <Typography color="text.secondary">{emptyText}</Typography>;
  const pageCount = Math.ceil(data.total / PAGE_SIZE);
  // Past the end (an old link, or the last row of the last page was just triaged away): show the new last page.
  if (data.items.length === 0)
    return (
      <Navigate
        to="."
        search={(prev) => ({ ...prev, page: pageCount > 1 ? pageCount : undefined })}
        replace
      />
    );

  return (
    <Stack spacing={2}>
      <ArticleList
        items={data.items}
        loading={isPlaceholderData}
        actions={actions}
        actionsDisabled={actionsDisabled || isPlaceholderData}
        onAction={onAction}
      />
      {pageCount > 1 && (
        <Pagination
          count={pageCount}
          page={page}
          onChange={(_, p) => onPageChange(p)}
          sx={{ alignSelf: 'center' }}
        />
      )}
    </Stack>
  );
}
