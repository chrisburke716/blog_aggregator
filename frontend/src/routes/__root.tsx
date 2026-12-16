import AppBar from '@mui/material/AppBar';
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
          <NavLink to="/">Home</NavLink>
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="md" sx={{ py: 4 }}>
        <Outlet />
      </Container>
    </>
  );
}

function NotFoundPage() {
  return (
    <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
      <Typography variant="h1">Page not found</Typography>
      <NavLink to="/">Back to articles</NavLink>
    </Stack>
  );
}
