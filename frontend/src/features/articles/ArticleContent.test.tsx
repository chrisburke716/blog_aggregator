import { render, screen } from '@testing-library/react';
import { ArticleContent } from './ArticleContent';

const HTML =
  '<p>Claim<sup><a href="#fn:1" id="fnref:1">1</a></sup></p>' +
  '<ol><li id="fn:1">Source <a href="#fnref:1">back</a></li></ol>';

// Guards DOMPurify's defaults: SANITIZE_NAMED_PROPS would prefix ids without rewriting the `#` links.
test('footnote targets keep their ids and footnote links stay in the tab', () => {
  const { container } = render(<ArticleContent html={HTML} url="https://x.example.com/post" />);
  expect(container.querySelector('[id="fn:1"]')).toHaveTextContent('Source');
  expect(container.querySelector('[id="fnref:1"]')).not.toBeNull();
  const marker = screen.getByRole('link', { name: '1' });
  expect(marker).toHaveAttribute('href', '#fn:1');
  expect(marker).not.toHaveAttribute('target');
});
