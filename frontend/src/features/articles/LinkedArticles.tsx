import Box from '@mui/material/Box';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useId } from 'react';
import type { Schemas } from '../../api/client';
import { NavLink } from '../../components/NavLink';
import { SourceLine } from './SourceLine';

/** The articles this one links to, in page order. Renders nothing when there are none. */
export function LinkedArticles({ links }: { links: Schemas['DocumentSummary'][] }) {
  const headingId = useId();
  if (links.length === 0) return null;
  return (
    <Box component="section" aria-labelledby={headingId}>
      <Typography variant="h5" component="h2" id={headingId}>
        Linked articles
      </Typography>
      <List disablePadding>
        {links.map((doc) => (
          <ListItem key={doc.id} divider disableGutters sx={{ py: 1.5 }}>
            <Stack spacing={0.5}>
              <NavLink
                to="/articles/$documentId"
                params={{ documentId: String(doc.id) }}
                underline="hover"
                color="text.primary"
              >
                {doc.title ?? 'Untitled'}
              </NavLink>
              <SourceLine doc={doc} />
            </Stack>
          </ListItem>
        ))}
      </List>
    </Box>
  );
}
