import Chip from '@mui/material/Chip';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { Schemas } from '../../api/client';
import type { DocumentAction } from '../../api/documents';
import { NavLink } from '../../components/NavLink';
import { formatDate, formatScore } from '../../format';
import { type ArticleButton, ArticleActions } from './ArticleActions';

// `loading`: the next page is on its way and these items are the previous page's.
type Props = {
  items: Schemas['DocumentListItem'][];
  loading?: boolean;
  actions?: readonly ArticleButton[];
  actionsDisabled?: boolean;
  onAction: (doc: Schemas['DocumentListItem'], action: DocumentAction) => void;
};

export function ArticleList({ items, loading = false, actions, actionsDisabled = false, onAction }: Props) {
  return (
    <List
      disablePadding
      aria-label="Articles"
      aria-busy={loading}
      sx={{ opacity: loading ? 0.5 : 1, transition: 'opacity 0.2s' }}
    >
      {items.map((doc) => (
        <ListItem key={doc.id} divider disableGutters sx={{ py: 2 }}>
          <Stack spacing={1}>
            <Typography variant="h6" component="h2">
              <NavLink
                to="/articles/$documentId"
                params={{ documentId: String(doc.id) }}
                underline="hover"
                color="text.primary"
              >
                {doc.title ?? 'Untitled'}
              </NavLink>
            </Typography>
            <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', columnGap: 1, rowGap: 0.5 }}>
              <Typography variant="body2" color="text.secondary">
                {[doc.feed_title, formatDate(doc.published_at)].filter(Boolean).join(' · ')}
              </Typography>
              {doc.top_topic && (
                <Chip
                  size="small"
                  variant="outlined"
                  label={`${doc.top_topic.name} ${formatScore(doc.top_topic.score)}`}
                  title="Top topic and its relevance score"
                />
              )}
            </Stack>
            {doc.excerpt && <Typography variant="body2">{doc.excerpt}</Typography>}
            <ArticleActions
              doc={doc}
              actions={actions}
              disabled={actionsDisabled}
              onAction={(action) => onAction(doc, action)}
            />
          </Stack>
        </ListItem>
      ))}
    </List>
  );
}
