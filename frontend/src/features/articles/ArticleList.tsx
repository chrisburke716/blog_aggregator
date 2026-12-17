import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { Schemas } from '../../api/client';
import { NavLink } from '../../components/NavLink';
import { formatDate } from '../../format';

type Props = { items: Schemas['DocumentSummary'][] };

export function ArticleList({ items }: Props) {
  return (
    <List disablePadding>
      {items.map((doc) => (
        <ListItem key={doc.id} divider disableGutters sx={{ py: 2 }}>
          <Stack spacing={0.5}>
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
            <Typography variant="body2" color="text.secondary">
              {[doc.feed_title, formatDate(doc.published_at)].filter(Boolean).join(' · ')}
            </Typography>
            {doc.excerpt && <Typography variant="body2">{doc.excerpt}</Typography>}
          </Stack>
        </ListItem>
      ))}
    </List>
  );
}
