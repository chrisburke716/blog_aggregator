import AppBar from '@mui/material/AppBar';
import Box from '@mui/material/Box';
import Container from '@mui/material/Container';
import Stack from '@mui/material/Stack';
import Toolbar from '@mui/material/Toolbar';
import Typography from '@mui/material/Typography';
import { createRootRoute, Outlet } from '@tanstack/react-router';
import { NavLink } from '../components/NavLink';

export const rootRoute = createRootRoute({ component: RootLayout, notFoundComponent: NotFoundPage });

function RootLayout() {
  return (
    <>
      <AppBar position="static">
        <Toolbar component="nav" aria-label="Main" sx={{ gap: 3 }}>
          <Typography variant="h6" component="span">
            Blog Aggregator
          </Typography>
          <NavLink to="/" activeOptions={{ exact: true, includeSearch: false }}>
            Suggestions
          </NavLink>
          <NavLink to="/feeds" activeOptions={{ includeSearch: false }}>
            Feeds
          </NavLink>
          <NavLink to="/library" activeOptions={{ includeSearch: false }}>
            Library
          </NavLink>
          <NavLink to="/graph">Graph</NavLink>
        </Toolbar>
      </AppBar>
      {/* No Container here: list pages are wider than reading pages, so each layout picks its own width. */}
      <Box component="main" sx={{ py: 4 }}>
        <Outlet />
      </Box>
    </>
  );
}

function NotFoundPage() {
  return (
    <Container maxWidth="md">
      <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
        <Typography variant="h1">Page not found</Typography>
        <NavLink to="/">Back to suggestions</NavLink>
      </Stack>
    </Container>
  );
}
