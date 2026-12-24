import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import List from '@mui/material/List';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createLink } from '@tanstack/react-router';
import type { ListSort } from '../../api/documents';
import { useFeeds } from '../../api/feeds';
import { feedName } from '../../format';
import { AddFeedButton } from './AddFeedButton';
import { ImportOpmlButton } from './ImportOpmlButton';
import { SuggestedFeeds } from './SuggestedFeeds';

// The List components are divs, not ul: the items are links, and a ul may only hold li.
const NavItem = createLink(ListItemButton);
// Exact, and ignoring ?page=, so only the page you're on is marked current.
const activeOptions = { exact: true, includeSearch: false };

// Top is a reading mode, so it follows you across feeds; the page number doesn't.
const keepSort = (prev: { sort?: ListSort }) => ({ sort: prev.sort });

export function FeedSidebar() {
  return (
    <Box component="nav" aria-label="Feeds" sx={{ width: 240, flexShrink: 0 }}>
      <AddFeedButton />
      <ImportOpmlButton />
      <List component="div" disablePadding>
        <NavItem to="/feeds" search={keepSort} activeOptions={activeOptions} activeProps={{ selected: true }}>
          <ListItemText primary="All feeds" />
        </NavItem>
      </List>
      <FeedLinks />
      <SuggestedFeeds />
    </Box>
  );
}

function FeedLinks() {
  const { data, error, isPending, isFetching, refetch } = useFeeds();

  if (isPending)
    return (
      <Stack spacing={1} role="status" aria-label="Loading feeds" sx={{ px: 2, pt: 1 }}>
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
        Couldn&apos;t load feeds ({error.message})
      </Alert>
    );
  if (data.length === 0)
    return (
      <Typography color="text.secondary" sx={{ px: 2, pt: 1 }}>
        No feeds yet. Add one to start reading.
      </Typography>
    );

  return (
    <List component="div" disablePadding>
      {data.map((feed) => (
        <NavItem
          key={feed.id}
          to="/feeds/$feedId"
          params={{ feedId: String(feed.id) }}
          search={keepSort}
          activeOptions={activeOptions}
          activeProps={{ selected: true }}
        >
          <ListItemText
            primary={feedName(feed)}
            secondary={feed.status === 'paused' ? 'paused' : undefined}
            slotProps={{ primary: { noWrap: true } }}
          />
        </NavItem>
      ))}
    </List>
  );
}
