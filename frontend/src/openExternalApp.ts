/** Hands a link such as obsidian:// to its app. Not target="_blank", which leaves an empty tab behind. */
export function openExternalApp(url: string) {
  window.location.assign(url);
}
