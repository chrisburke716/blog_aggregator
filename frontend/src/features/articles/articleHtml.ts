import katex from 'katex';

const isBlank = (node: Node) => node.nodeType === Node.TEXT_NODE && !node.textContent?.trim();
const isBreak = (node: Node | null) => node?.nodeName === 'BR';

// Feeds send relative links as written on their site; rendered here they would resolve against the app.
// `#` links stay relative: they are in-page footnotes, and ArticleContent keeps them in the tab by that prefix.
// Empty values stay empty: resolved, they would point at the article itself.
export function resolveUrls(root: ParentNode, baseUrl: string): void {
  for (const attr of ['href', 'src']) {
    for (const node of root.querySelectorAll(`[${attr}]`)) {
      const value = node.getAttribute(attr) ?? '';
      const url = !value.trim() || value.startsWith('#') ? null : URL.parse(value, baseUrl);
      if (url) node.setAttribute(attr, url.href);
    }
  }
}

// Blogger pads posts with `<p><br></p>` spacers and runs of `<br>`, which leave large gaps.
export function tidySpacing(root: ParentNode): void {
  for (const block of root.querySelectorAll('p, div')) {
    const nodes = [...block.childNodes];
    // A block with an id is a link target (footnote), even when it is empty or only a <br>.
    if (block.id) continue;
    if (nodes.some(isBreak) && nodes.every((node) => isBreak(node) || isBlank(node))) block.remove();
  }
  for (const br of root.querySelectorAll('br')) {
    if (!br.parentNode || isBreak(previousNonBlank(br))) continue;
    const run: Node[] = [];
    for (let node: Node | null = br; node && (isBreak(node) || isBlank(node)); node = node.nextSibling) {
      run.push(node);
    }
    const breaks = run.filter(isBreak);
    if (breaks.length < 3) continue;
    for (const node of run) {
      if (isBlank(node) || breaks.indexOf(node) >= 2) node.parentNode?.removeChild(node);
    }
  }
}

function previousNonBlank(node: Node): Node | null {
  let prev = node.previousSibling;
  while (prev && isBlank(prev)) prev = prev.previousSibling;
  return prev;
}

// Inline `$...$` only when the closing `$` isn't followed by a digit (pandoc's rule): keeps "$5 and $10" as money.
// Not pandoc's no-space rule too: lilian writes `$ f(x) \approx x $`.
const MATH = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$([^$]+?)\$(?!\d)/g;
// Two words in a row with no TeX command is prose between two `$` amounts, not math.
// shortcut: "pay $5 per $n$" still renders "5 per " as math; add a rule if real posts hit it.
const PROSE = /[a-z]{2,}\s+[a-z]{2,}/i;
const NO_MATH = new Set(['PRE', 'CODE', 'SCRIPT', 'STYLE', 'TEXTAREA']);

// Runs after DOMPurify: KaTeX escapes its input, and trust: false (the default) keeps \href and friends inert.
export function renderMath(root: Node): void {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const texts: Text[] = [];
  while (walker.nextNode()) {
    const text = walker.currentNode as Text;
    if (!insideCode(text, root)) texts.push(text);
  }
  for (const text of texts) {
    const source = text.data;
    const parts: (string | Node)[] = [];
    let last = 0;
    const pattern = new RegExp(MATH);
    for (let match = pattern.exec(source); match; match = pattern.exec(source)) {
      const [whole, display, bracket, paren, inline] = match;
      const tex = display ?? bracket ?? paren ?? inline ?? ''; // one group always matches
      const prose = inline !== undefined && !tex.includes('\\') && PROSE.test(tex);
      const html = prose ? null : toKatex(tex, display !== undefined || bracket !== undefined);
      if (html === null) {
        pattern.lastIndex = match.index + 1; // the closing `$` may open the real formula
        continue;
      }
      const template = document.createElement('template');
      template.innerHTML = html;
      parts.push(source.slice(last, match.index), template.content);
      last = match.index + whole.length;
    }
    if (last > 0) text.replaceWith(...parts, source.slice(last));
  }
}

function insideCode(node: Node, root: Node): boolean {
  for (let el = node.parentNode; el && el !== root; el = el.parentNode) {
    if (NO_MATH.has(el.nodeName)) return true;
  }
  return false;
}

// strict: false: posts type primes as `’`, which KaTeX renders fine but warns about.
// Any error leaves the text as written: one bad formula must not blank the article.
function toKatex(tex: string, displayMode: boolean): string | null {
  try {
    return katex.renderToString(tex, { displayMode, throwOnError: true, strict: false });
  } catch {
    return null;
  }
}
