import { createTheme } from '@mui/material/styles';

export const theme = createTheme({
  palette: {
    mode: 'light',
    contrastThreshold: 4.5, // WCAG AA for text; MUI's default of 3 allows white labels on colors too light for them
    primary: { main: '#2d208d' },
    secondary: { main: '#0aa883' },
    background: { default: '#f7f7f8', paper: '#ffffff' },
    text: { primary: '#1b2430', secondary: '#566273' },
    action: { active: '#566273' }, // muted text; MUI's 54% black is below 4.5:1 on a hovered toggle button
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    h1: { fontFamily: 'Georgia, "Times New Roman", serif', fontSize: '2rem', fontWeight: 600 },
    h2: { fontFamily: 'Georgia, "Times New Roman", serif', fontSize: '1.5rem', fontWeight: 600 },
  },
  shape: { borderRadius: 8 },
  components: {
    MuiAppBar: {
      defaultProps: { elevation: 0, color: 'primary' },
      // MUI Link defaults to the primary color, which would vanish on the primary-colored bar.
      styleOverrides: {
        root: {
          '& .MuiLink-root': { color: 'inherit' },
          '& .MuiLink-root[aria-current="page"]': { fontWeight: 700 },
        },
      },
    },
    MuiListItemButton: {
      styleOverrides: {
        root: {
          // Selected plus keyboard focus is MUI's darkest row tint: muted text falls below 4.5:1 on it.
          '&.Mui-selected.Mui-focusVisible .MuiListItemText-secondary': { color: 'inherit' },
        },
      },
    },
    MuiButton: { defaultProps: { disableElevation: true } },
  },
});
