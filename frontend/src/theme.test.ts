import { getContrastRatio } from '@mui/material/styles';
import { theme } from './theme';

const { background, primary, secondary, text } = theme.palette;

// WCAG AA: 4.5:1 for text, 3:1 for graphics.
test.each([
  ['text on background', text.primary, background.default, 4.5],
  ['text on surface', text.primary, background.paper, 4.5],
  ['muted text on background', text.secondary, background.default, 4.5],
  ['muted text on surface', text.secondary, background.paper, 4.5],
  ['links on background', primary.main, background.default, 4.5],
  ['links on surface', primary.main, background.paper, 4.5],
  ['label on a primary button or the top bar', primary.contrastText, primary.main, 4.5],
  ['followed feeds on the graph', primary.main, background.paper, 3],
  ['suggested feeds on the graph', secondary.main, background.paper, 3],
])('%s is readable', (_, foreground, behind, minimum) => {
  expect(getContrastRatio(foreground, behind)).toBeGreaterThanOrEqual(minimum);
});
