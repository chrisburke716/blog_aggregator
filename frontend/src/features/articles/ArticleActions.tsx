import Stack from '@mui/material/Stack';
import ToggleButton from '@mui/material/ToggleButton';
import type { Schemas } from '../../api/client';
import type { DocumentAction } from '../../api/documents';

export type ArticleButton = 'save' | 'dismiss' | 'done';

type Props = {
  doc: Pick<Schemas['DocumentListItem'], 'title' | 'triage' | 'done_at'>;
  actions?: readonly ArticleButton[];
  disabled?: boolean;
  onAction: (action: DocumentAction) => void;
};

/** Toggle buttons for an article's state: pressed means saved / dismissed / done, and clicking reverses it. */
export function ArticleActions({
  doc,
  actions = ['save', 'dismiss', 'done'],
  disabled = false,
  onAction,
}: Props) {
  const saved = doc.triage === 'saved';
  const dismissed = doc.triage === 'dismissed';
  const done = doc.done_at !== null;
  return (
    <Stack direction="row" spacing={1} role="group" aria-label={`Actions for ${doc.title ?? 'Untitled'}`}>
      {/* The API has no dismissed → saved move: undismiss first. */}
      {actions.includes('save') && (
        <ToggleButton
          value="save"
          size="small"
          selected={saved}
          disabled={disabled || dismissed}
          title={dismissed ? 'Undismiss first' : undefined}
          onChange={() => onAction(saved ? 'unsave' : 'save')}
        >
          Save
        </ToggleButton>
      )}
      {actions.includes('dismiss') && (
        <ToggleButton
          value="dismiss"
          size="small"
          selected={dismissed}
          disabled={disabled}
          onChange={() => onAction(dismissed ? 'undismiss' : 'dismiss')}
        >
          Dismiss
        </ToggleButton>
      )}
      {actions.includes('done') && (
        <ToggleButton
          value="done"
          size="small"
          selected={done}
          disabled={disabled}
          onChange={() => onAction(done ? 'undone' : 'done')}
        >
          Done
        </ToggleButton>
      )}
    </Stack>
  );
}
