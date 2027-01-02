import { screen } from '@testing-library/react';
import { renderWithProviders } from '../../test/render';
import { theme } from '../../theme';
import { SourceLine } from './SourceLine';

test('shows the source line in the muted text color', () => {
  renderWithProviders(
    <SourceLine doc={{ feed_id: 1, feed_title: 'Murat', feed_status: 'active', published_at: null }} />,
  );

  expect(screen.getByText('Murat')).toHaveStyle({ color: theme.palette.text.secondary });
});
