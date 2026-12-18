import { formatDate } from './format';

test('formats an ISO date with a zone as a readable date', () => {
  // Noon UTC is the 15th in every zone from UTC-11 to UTC+11.
  const text = formatDate('2026-03-15T12:00:00Z');
  expect(text).toMatch(/15/);
  expect(text).toMatch(/2026/);
  expect(text).not.toMatch(/T12/);
});

test('formats a missing date as nothing', () => {
  expect(formatDate(null)).toBe('');
});
