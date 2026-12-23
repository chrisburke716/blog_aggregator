/** Holds a mocked response open until `release()`, so a test can assert a loading state without racing it. */
export function hold() {
  let release!: () => void;
  const wait = new Promise<void>((resolve) => (release = resolve));
  return { wait, release };
}
