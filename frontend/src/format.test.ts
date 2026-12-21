import { formatDate, formatScore } from './format';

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

test('formats a score with two decimals', () => {
  expect([0, 0.855, 1].map(formatScore)).toEqual(['0.00', '0.86', '1.00']);
});
