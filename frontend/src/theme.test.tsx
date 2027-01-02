import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import ToggleButton from '@mui/material/ToggleButton';
import { getContrastRatio } from '@mui/material/styles';
import { screen } from '@testing-library/react';
import { renderWithProviders } from './test/render';
import { theme } from './theme';

const { background, grey, info, primary, secondary, text, warning } = theme.palette;

// WCAG AA: 4.5:1 for text, 3:1 for graphics.
test.each([
  ['text on background', text.primary, background.default, 4.5],
  ['text on surface', text.primary, background.paper, 4.5],
  ['text in a code block', text.primary, grey[200], 4.5],
  ['muted text on background', text.secondary, background.default, 4.5],
  ['muted text on surface', text.secondary, background.paper, 4.5],
  ['muted text in a code block', text.secondary, grey[200], 4.5],
  ['links on background', primary.main, background.default, 4.5],
  ['links on surface', primary.main, background.paper, 4.5],
  ['links in a code block', primary.main, grey[200], 4.5],
  ['label on a primary button or the top bar', primary.contrastText, primary.main, 4.5],
  ['text on a filled warning', warning.contrastText, warning.main, 4.5],
  ['text on a filled info message', info.contrastText, info.main, 4.5],
  ['followed feeds on the graph', primary.main, background.paper, 3],
  ['suggested feeds on the graph', secondary.main, background.paper, 3],
])('%s is readable', (_, foreground, behind, minimum) => {
  expect(getContrastRatio(foreground, behind)).toBeGreaterThanOrEqual(minimum);
});

test('the second line of a selected row turns full strength while it has keyboard focus', () => {
  renderWithProviders(
    <ListItemButton selected className="Mui-focusVisible">
      <ListItemText primary="Murat" secondary="3 saved" />
    </ListItemButton>,
  );

  expect(screen.getByText('3 saved')).toHaveStyle({ color: text.primary });
});

test('a toggle button label uses the muted text color', () => {
  renderWithProviders(<ToggleButton value="save">Save</ToggleButton>);

  expect(screen.getByRole('button', { name: 'Save' })).toHaveStyle({ color: text.secondary });
});
