/**
 * Name of a topic as shown to readers.
 *
 * TED writes most topics in lower case ("climate change") and a few with their
 * own capitals ("AI", "TED-Ed"): only the first letter is touched.
 */
export function topicLabel(name: string): string {
  const trimmed = name.trim()
  return trimmed.charAt(0).toUpperCase() + trimmed.slice(1)
}
