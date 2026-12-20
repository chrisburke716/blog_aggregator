import katex from 'katex';

const isBlank = (node: Node) => node.nodeType === Node.TEXT_NODE && !node.textContent?.trim();
const isBreak = (node: Node | null) => node?.nodeName === 'BR';

// Blogger pads posts with `<p><br></p>` spacers and runs of `<br>`, which leave large gaps.
export function tidySpacing(root: ParentNode): void {
  for (const block of root.querySelectorAll('p, div')) {
    if ([...block.childNodes].every((node) => isBreak(node) || isBlank(node))) block.remove();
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
const MATH = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$([^$]+?)\$(?!\d)/g;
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
    for (const match of source.matchAll(MATH)) {
      const [whole, display, bracket, paren, inline] = match;
      const tex = display ?? bracket ?? paren ?? inline ?? ''; // one group always matches
      const html = toKatex(tex, display !== undefined || bracket !== undefined);
      if (html === null) continue;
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
function toKatex(tex: string, displayMode: boolean): string | null {
  try {
    return katex.renderToString(tex, { displayMode, throwOnError: true, strict: false });
  } catch (error) {
    if (error instanceof katex.ParseError) return null;
    throw error;
  }
}
