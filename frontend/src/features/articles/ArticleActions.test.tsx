import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Schemas } from '../../api/client';
import { renderWithProviders } from '../../test/render';
import { ArticleActions } from './ArticleActions';

type Doc = Pick<Schemas['DocumentListItem'], 'id' | 'title' | 'triage' | 'done_at'>;
const doc = (d: Partial<Doc>): Doc => ({ id: 1, title: 'A post', triage: 'new', done_at: null, ...d });

function setup(d: Partial<Doc>, showDismiss = true) {
  const onAction = vi.fn();
  renderWithProviders(<ArticleActions doc={doc(d)} showDismiss={showDismiss} onAction={onAction} />);
  return onAction;
}

test('the actions are grouped and named for their article', () => {
  setup({});
  expect(screen.getByRole('group', { name: 'Actions for A post' })).toBeInTheDocument();
});

test('a new article offers save, dismiss and done', async () => {
  const onAction = setup({});
  for (const name of ['Save', 'Dismiss', 'Done']) {
    expect(screen.getByRole('button', { name })).toHaveAttribute('aria-pressed', 'false');
    await userEvent.click(screen.getByRole('button', { name }));
  }
  expect(onAction.mock.calls).toEqual([['save'], ['dismiss'], ['done']]);
});

test('a saved, done article shows both pressed, and clicking undoes them', async () => {
  const onAction = setup({ triage: 'saved', done_at: '2026-12-22T10:00:00Z' });
  expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('button', { name: 'Done' })).toHaveAttribute('aria-pressed', 'true');
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
  await userEvent.click(screen.getByRole('button', { name: 'Done' }));
  expect(onAction.mock.calls).toEqual([['unsave'], ['undone']]);
});

test('a dismissed article can be undismissed but not saved', async () => {
  const onAction = setup({ triage: 'dismissed' });
  expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('title', 'Undismiss first');
  expect(screen.getByRole('button', { name: 'Dismiss' })).toHaveAttribute('aria-pressed', 'true');
  await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
  expect(onAction.mock.calls).toEqual([['undismiss']]);
});

test('without dismiss, only save and done show', () => {
  setup({}, false);
  expect(screen.queryByRole('button', { name: 'Dismiss' })).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument();
});
