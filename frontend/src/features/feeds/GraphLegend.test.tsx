import { screen } from '@testing-library/react';
import { renderWithProviders } from '../../test/render';
import { theme } from '../../theme';
import { GraphLegend } from './GraphLegend';

test('sits on the surface color, like the graph its dots stand for', () => {
  renderWithProviders(<GraphLegend followedColor="#111111" candidateColor="#222222" lineColor="#333333" />);

  expect(screen.getByRole('group', { name: 'Legend' })).toHaveStyle({
    backgroundColor: theme.palette.background.paper,
  });
});
