import { createTheme } from '@mui/material/styles';

// Placeholder look: calm reading app. Serif headings, muted teal accent, soft paper background.
export const theme = createTheme({
  palette: {
    mode: 'light',
    primary: { main: '#1f6f6b' },
    secondary: { main: '#b5643c' },
    background: { default: '#f7f5f0', paper: '#ffffff' },
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    h1: { fontFamily: 'Georgia, "Times New Roman", serif', fontSize: '2rem', fontWeight: 600 },
    h2: { fontFamily: 'Georgia, "Times New Roman", serif', fontSize: '1.5rem', fontWeight: 600 },
  },
  shape: { borderRadius: 8 },
  components: {
    MuiAppBar: { defaultProps: { elevation: 0, color: 'primary' } },
    MuiButton: { defaultProps: { disableElevation: true } },
  },
});
