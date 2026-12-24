import Typography from '@mui/material/Typography';
import type { Schemas } from '../../api/client';
import { NavLink } from '../../components/NavLink';
import { formatDate } from '../../format';

type Props = {
  doc: Pick<Schemas['DocumentSummary'], 'feed_id' | 'feed_title' | 'feed_status' | 'published_at'>;
  author?: string | null;
  variant?: 'body1' | 'body2';
};

/** "<feed> · <author> · <date>"; a feed I don't follow reads "via <feed> · not followed", linked to its page. */
export function SourceLine({ doc, author, variant = 'body2' }: Props) {
  const rest = [author, formatDate(doc.published_at)].filter(Boolean);
  if (doc.feed_status === 'candidate' && doc.feed_id !== null)
    return (
      <Typography variant={variant} color="text.secondary">
        via{' '}
        <NavLink to="/feeds/$feedId" params={{ feedId: String(doc.feed_id) }} underline="always">
          {doc.feed_title ?? 'an untitled feed'}
        </NavLink>
        {` · ${['not followed', ...rest].join(' · ')}`}
      </Typography>
    );
  return (
    <Typography variant={variant} color="text.secondary">
      {[doc.feed_title, ...rest].filter(Boolean).join(' · ')}
    </Typography>
  );
}
