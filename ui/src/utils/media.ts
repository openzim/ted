/** Whether the browser plays this kind of media by itself, e.g. "video/webm" */
export function canPlayNatively(type: string): boolean {
  if (!type) return false
  return document.createElement('video').canPlayType(type) !== ''
}
