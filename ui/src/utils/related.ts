import type { TalkPreview } from '@/types/zim'

/**
 * Talks to suggest after a talk, best first.
 *
 * TED's own picks come first, when they are in the ZIM. The list is then
 * completed with the talks which share the most topics with the talk, those
 * sharing its rarest topics first: two talks about "origami" have more in
 * common than two talks about "technology".
 *
 * talks: all talks of the ZIM
 * related: slugs TED relates to the talk, limited to those in the ZIM
 */
export function suggestTalks(
  talk: { slug: string; topics: readonly string[] },
  related: readonly string[],
  talks: readonly TalkPreview[],
  count: number
): TalkPreview[] {
  const bySlug = new Map(talks.map((item) => [item.slug, item]))
  const suggestions: TalkPreview[] = []
  const taken = new Set([talk.slug])

  for (const slug of related) {
    const item = bySlug.get(slug)
    if (item && !taken.has(slug)) {
      suggestions.push(item)
      taken.add(slug)
    }
  }
  if (suggestions.length >= count || !talk.topics.length) return suggestions.slice(0, count)

  // a topic weighs the less the more talks have it
  const wanted = new Set(talk.topics)
  const frequency = new Map<string, number>()
  for (const item of talks) {
    for (const topic of item.topics) {
      if (wanted.has(topic)) frequency.set(topic, (frequency.get(topic) ?? 0) + 1)
    }
  }
  const scored: { item: TalkPreview; score: number; index: number }[] = []
  talks.forEach((item, index) => {
    if (taken.has(item.slug)) return
    let score = 0
    for (const topic of item.topics) {
      const shared = frequency.get(topic)
      if (shared) score += 1 / shared
    }
    if (score > 0) scored.push({ item, score, index })
  })
  // on equal terms, the order of the ZIM: most recent first
  scored.sort((a, b) => b.score - a.score || a.index - b.index)
  for (const { item } of scored) {
    if (suggestions.length >= count) break
    suggestions.push(item)
  }
  return suggestions
}
