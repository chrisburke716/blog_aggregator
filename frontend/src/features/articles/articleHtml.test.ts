import { renderMath, resolveUrls, tidySpacing } from './articleHtml';

const parse = (html: string, transform: (root: DocumentFragment) => void) => {
  const template = document.createElement('template');
  template.innerHTML = html;
  transform(template.content);
  return template;
};

const tidy = (html: string) => parse(html, tidySpacing).innerHTML;
const math = (html: string) => parse(html, renderMath).content;
// KaTeX's MathML carries the TeX source in an annotation; display math is <math display="block">.
const formulas = (root: DocumentFragment) =>
  [...root.querySelectorAll('math')].map((node) => ({
    tex: node.querySelector('annotation')?.textContent,
    display: node.getAttribute('display') === 'block',
  }));

describe('tidySpacing', () => {
  test.each(['<p><br></p>', '<div><br></div>', '<p>&nbsp;<br></p>', '<p> <br> <br> </p>'])(
    'removes the empty spacer paragraph %s',
    (spacer) => {
      expect(tidy(`<p>a</p>${spacer}<h2>b</h2>`)).toBe('<p>a</p><h2>b</h2>');
    },
  );

  test('keeps a paragraph with text and a trailing break', () => {
    expect(tidy('<p>text<br></p>')).toBe('<p>text<br></p>');
  });

  test('keeps a paragraph holding only an image', () => {
    expect(tidy('<p><img src="a.png" alt="a"><br></p>')).toBe('<p><img src="a.png" alt="a"><br></p>');
  });

  test('cuts a run of three or more breaks to two', () => {
    expect(tidy('a<br><br><br>b')).toBe('a<br><br>b');
    expect(tidy('<p>a<br> <br>\n<br><br>b</p>')).toBe('<p>a<br><br>b</p>');
  });

  test('keeps empty blocks that hold no break, such as footnote anchors', () => {
    expect(tidy('<p id="ref1"></p><div></div>')).toBe('<p id="ref1"></p><div></div>');
  });

  test('keeps a spacer that carries an id: it is a link target', () => {
    expect(tidy('<p id="fn1"><br></p>')).toBe('<p id="fn1"><br></p>');
  });

  test('keeps single and double breaks', () => {
    expect(tidy('a<br>b<br><br>c')).toBe('a<br>b<br><br>c');
  });
});

describe('renderMath', () => {
  test.each([
    ['$x^2$', false],
    ['\\(x^2\\)', false],
    ['$$x^2$$', true],
    ['\\[x^2\\]', true],
  ])('renders %s as math', (source, display) => {
    const root = math(`<p>so ${source} holds</p>`);
    expect(formulas(root)).toEqual([{ tex: 'x^2', display }]);
    expect(root.textContent).toMatch(/^so .* holds$/);
  });

  test('renders several formulas in one paragraph', () => {
    expect(formulas(math('<p>$a$ and $b$</p>')).map((f) => f.tex)).toEqual(['a', 'b']);
  });

  test.each([
    'took an hour and $9.60 to build, and GEPA cost $12.16. ok',
    'price range $750k - $1M for an investor',
    'raised $200M at a $3.1B valuation',
    'a lone $5 here',
    'got a $40,000 bonus for implementing it, and $',
    'set $PATH or $HOME first',
  ])('leaves money as text: %s', (text) => {
    const root = math(`<p>${text}</p>`);
    expect(formulas(root)).toEqual([]);
    expect(root.textContent).toBe(text);
  });

  test.each(['<code>$x$</code>', '<pre>echo $x$</pre>', '<pre><code>$x$</code></pre>'])(
    'leaves %s inside code as text',
    (html) => {
      expect(formulas(math(html))).toEqual([]);
    },
  );

  test('renders math that follows a money amount in the same paragraph', () => {
    const root = math('<p>it costs $5 per month, so $x$ grows</p>');
    expect(formulas(root).map((f) => f.tex)).toEqual(['x']);
    expect(root.textContent).toMatch(/^it costs \$5 per month, so .* grows$/);
  });

  test('renders words inside a TeX command', () => {
    expect(formulas(math('<p>$\\text{for all items} x$</p>'))).toHaveLength(1);
  });

  test('leaves invalid TeX as the original text', () => {
    const root = math('<p>bad $\\frac{$ here</p>');
    expect(formulas(root)).toEqual([]);
    expect(root.textContent).toBe('bad $\\frac{$ here');
  });

  test('renders a curly apostrophe used as a prime without a console warning', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    expect(formulas(math('<p>$W’_t$</p>'))).toEqual([{ tex: 'W’_t', display: false }]);
    expect(warn).not.toHaveBeenCalled();
    warn.mockRestore();
  });

  test('renders no link from \\href', () => {
    expect(math('<p>$\\href{javascript:alert(1)}{x}$</p>').querySelector('a')).toBeNull();
  });

  test('leaves math split across tags alone', () => {
    const root = math('<p>$a<b>b</b>$</p>');
    expect(formulas(root)).toEqual([]);
    expect(root.textContent).toBe('$ab$');
  });
});

describe('resolveUrls', () => {
  const base = 'https://site.example/blog/posts/this-post/';
  const resolve = (html: string) => parse(html, (root) => resolveUrls(root, base)).innerHTML;

  test.each([
    [
      'root-relative link',
      '<a href="/2026/12/13/post/">x</a>',
      '<a href="https://site.example/2026/12/13/post/">x</a>',
    ],
    [
      'path-relative link',
      '<a href="../../other/">x</a>',
      '<a href="https://site.example/blog/other/">x</a>',
    ],
    [
      'relative image',
      '<img src="images/a.png">',
      '<img src="https://site.example/blog/posts/this-post/images/a.png">',
    ],
    ['protocol-relative image', '<img src="//cdn.example/a.png">', '<img src="https://cdn.example/a.png">'],
    [
      'video source',
      '<video><source src="clip.mp4"></video>',
      '<video><source src="https://site.example/blog/posts/this-post/clip.mp4"></video>',
    ],
  ])('resolves a %s against the article URL', (_, html, expected) => {
    expect(resolve(html)).toBe(expected);
  });

  test.each([
    '<a href="#fn1">1</a>',
    '<a href="https://other.example/a">x</a>',
    '<a href="mailto:me@example.com">x</a>',
    '<a href="">x</a>',
    '<img src="">',
    '<a href="http://[bad">x</a>',
  ])('leaves %s unchanged', (html) => {
    expect(resolve(html)).toBe(html);
  });
});
