import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import List from '@mui/material/List';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import ListSubheader from '@mui/material/ListSubheader';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createLink } from '@tanstack/react-router';
import { useId, useState } from 'react';
import { useCandidateFeeds } from '../../api/feeds';
import { feedName } from '../../format';

const NavItem = createLink(ListItemButton);
const SHOWN = 10;

/** Feeds I don't follow that my feeds link to, most saved first. */
export function SuggestedFeeds() {
  const headingId = useId();
  return (
    <Box component="section" aria-labelledby={headingId} sx={{ mt: 2 }}>
      <ListSubheader component="h2" id={headingId} disableSticky>
        Suggested feeds
      </ListSubheader>
      <CandidateLinks />
    </Box>
  );
}

function CandidateLinks() {
  const { data, error, isPending, isFetching, refetch } = useCandidateFeeds();
  const [showAll, setShowAll] = useState(false);

  if (isPending)
    return (
      <Stack spacing={1} role="status" aria-label="Loading suggested feeds" sx={{ px: 2 }}>
        {[1, 2, 3].map((n) => (
          <Skeleton key={n} variant="text" />
        ))}
      </Stack>
    );
  if (error)
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load suggested feeds ({error.message})
      </Alert>
    );
  if (data.length === 0)
    return (
      <Typography variant="body2" color="text.secondary" sx={{ px: 2 }}>
        No suggested feeds yet. They come from links in the articles you read.
      </Typography>
    );

  return (
    <>
      <List component="div" disablePadding>
        {(showAll ? data : data.slice(0, SHOWN)).map((feed) => (
          <NavItem
            key={feed.id}
            to="/feeds/$feedId"
            params={{ feedId: String(feed.id) }}
            activeOptions={{ exact: true, includeSearch: false }}
            activeProps={{ selected: true }}
          >
            <ListItemText
              primary={feedName(feed)}
              secondary={`${feed.saved} saved · cited by ${feed.cited_by}`}
              slotProps={{ primary: { noWrap: true } }}
            />
          </NavItem>
        ))}
      </List>
      {data.length > SHOWN && (
        <Button size="small" onClick={() => setShowAll(!showAll)} sx={{ ml: 1 }}>
          {showAll ? 'Show fewer' : `Show all (${data.length})`}
        </Button>
      )}
    </>
  );
}
