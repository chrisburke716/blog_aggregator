import Typography from '@mui/material/Typography';
import { Fragment } from 'react';
import type { Schemas } from '../../api/client';
import { NavLink } from '../../components/NavLink';

/** "Linked from <title>, <title>", newest first. Renders nothing when no article links here. */
export function LinkedFrom({ docs }: { docs: Schemas['DocumentSummary'][] }) {
  if (docs.length === 0) return null;
  return (
    <Typography variant="body2" color="text.secondary">
      Linked from{' '}
      {docs.map((doc, i) => (
        <Fragment key={doc.id}>
          {i > 0 && ', '}
          <NavLink to="/articles/$documentId" params={{ documentId: String(doc.id) }} underline="always">
            {doc.title ?? 'Untitled'}
          </NavLink>
        </Fragment>
      ))}
    </Typography>
  );
}
