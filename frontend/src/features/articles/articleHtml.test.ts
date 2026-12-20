import { tidySpacing } from './articleHtml';

const tidy = (html: string) => {
  const template = document.createElement('template');
  template.innerHTML = html;
  tidySpacing(template.content);
  return template.innerHTML;
};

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

  test('keeps single and double breaks', () => {
    expect(tidy('a<br>b<br><br>c')).toBe('a<br>b<br><br>c');
  });
});
