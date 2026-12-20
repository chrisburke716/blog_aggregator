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
    for (const node of run)
      if (isBlank(node) || breaks.indexOf(node) >= 2) node.parentNode?.removeChild(node);
  }
}

function previousNonBlank(node: Node): Node | null {
  let prev = node.previousSibling;
  while (prev && isBlank(prev)) prev = prev.previousSibling;
  return prev;
}
