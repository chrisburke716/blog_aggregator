/* eslint-disable react/no-danger -- the one place article HTML is rendered, after DOMPurify */
import Box from '@mui/material/Box';
import DOMPurify from 'dompurify';
import 'katex/dist/katex.min.css';
import { renderMath, resolveUrls, tidySpacing } from './articleHtml';

// DOMPurify strips `target`, so links get it back here, along with `rel` (overwriting the feed's) and lazy images.
DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  // In-page links (footnotes) stay in the tab.
  if (node.tagName === 'A' && !node.getAttribute('href')?.startsWith('#')) {
    node.setAttribute('target', '_blank');
    node.setAttribute('rel', 'noopener noreferrer');
  }
  if (node.tagName === 'IMG') node.setAttribute('loading', 'lazy');
});

type Props = { html: string; url: string };

function render(html: string, url: string): string {
  // An inert template: nothing in it loads or runs while it is tidied.
  const template = document.createElement('template');
  template.innerHTML = DOMPurify.sanitize(html);
  resolveUrls(template.content, url);
  tidySpacing(template.content);
  renderMath(template.content);
  return template.innerHTML;
}

export function ArticleContent({ html, url }: Props) {
  return (
    <Box
      sx={{
        typography: 'body1',
        lineHeight: 1.7,
        overflowWrap: 'anywhere',
        '& h1, & h2, & h3, & h4': { typography: 'h6', mt: 4, mb: 1 },
        '& h2': { typography: 'h5' },
        '& img, & video, & iframe': { maxWidth: '100%', height: 'auto' },
        '& pre': { overflowX: 'auto', p: 2, bgcolor: 'grey.100', borderRadius: 1, overflowWrap: 'normal' },
        '& code': { fontFamily: 'monospace', fontSize: '0.9em' },
        '& blockquote': { borderLeft: 4, borderColor: 'divider', m: 0, pl: 2, color: 'text.secondary' },
        '& table': { borderCollapse: 'collapse', display: 'block', overflowX: 'auto' },
        '& th, & td': { border: 1, borderColor: 'divider', px: 1, py: 0.5 },
        '& a': { color: 'primary.main' },
        '& .katex-display': { overflowX: 'auto', overflowY: 'hidden' },
      }}
    >
      {/* A plain div: react/no-danger only checks DOM elements, so this keeps the lint guard meaningful. */}
      <div dangerouslySetInnerHTML={{ __html: render(html, url) }} />
    </Box>
  );
}
