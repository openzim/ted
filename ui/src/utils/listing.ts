import type { TalkPreview } from '@/types/zim'

export const SORTS = ['newest', 'oldest', 'popular', 'title'] as const
export type Sort = (typeof SORTS)[number]
export const DEFAULT_SORT: Sort = 'newest'

/** Ranges of duration, in minutes, the upper bound being excluded */
export const DURATIONS = {
  '0-6': [0, 6],
  '6-12': [6, 12],
  '12-18': [12, 18],
  '18+': [18, Infinity]
} as const
export type Duration = keyof typeof DURATIONS

export interface ListingCriteria {
  /** what the reader typed in the search field */
  query: string
  /** code of the language talks must be available in, empty for any */
  language: string
  /** slug of the topic talks must have, empty for any */
  topic: string
  duration: Duration | ''
  sort: Sort
}

export function isSort(value: unknown): value is Sort {
  return SORTS.includes(value as Sort)
}

export function isDuration(value: unknown): value is Duration {
  // not `in`: "toString" is in every object
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(DURATIONS, value)
}

/**
 * Text as compared by the search: case, accents and typographic variants do not
 * matter, so that "cafe" finds "Café" and "ｆｕｌｌ" finds "full".
 */
export function searchable(text: string): string {
  return (
    text
      // compatibility forms (ligatures, full width letters) are taken apart too
      .normalize('NFKD')
      // combining marks: accents of Latin letters, and marks of other scripts
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
  )
}

// What the search compares for each talk is kept: folding 7000 titles on every
// letter typed is what a slow phone notices
const searchedTexts = new WeakMap<TalkPreview, { title: string; text: string }>()

function searchedText(talk: TalkPreview, title: string): string {
  const known = searchedTexts.get(talk)
  if (known && known.title === title) return known.text
  // the original title is searched too: readers may know a talk by it
  const text = searchable(`${title} ${talk.title} ${talk.speaker}`)
  searchedTexts.set(talk, { title, text })
  return text
}

/**
 * Talks matching what the reader asked for, in the order asked for.
 *
 * `talks` is expected most recently published first, as in talks.json.
 * `titleOf` gives the title shown for a talk, which depends on the language;
 * `titleLanguage` is that language when there is one, for titles to be sorted
 * by its rules.
 */
export function listTalks(
  talks: readonly TalkPreview[],
  criteria: ListingCriteria,
  titleOf: (talk: TalkPreview) => string,
  titleLanguage?: string | null
): TalkPreview[] {
  const words = searchable(criteria.query).split(/\s+/).filter(Boolean)
  const range = criteria.duration ? DURATIONS[criteria.duration] : null

  const matching = talks.filter((talk) => {
    if (criteria.language && !talk.languages.includes(criteria.language)) return false
    if (criteria.topic && !talk.topics.includes(criteria.topic)) return false
    if (range) {
      const minutes = talk.duration / 60
      if (minutes < range[0] || minutes >= range[1]) return false
    }
    if (words.length) {
      const text = searchedText(talk, titleOf(talk))
      if (!words.every((word) => text.includes(word))) return false
    }
    return true
  })

  switch (criteria.sort) {
    case 'oldest':
      // talks without a date are last whichever way dates are sorted
      return [
        ...matching.filter((talk) => talk.publishedAt).reverse(),
        ...matching.filter((talk) => !talk.publishedAt)
      ]
    case 'popular':
      return matching.sort((a, b) => (b.views ?? -1) - (a.views ?? -1))
    case 'title': {
      // one collator and one title per talk: comparing strings with their own
      // localeCompare takes seconds for thousands of talks
      const collator = makeCollator(titleLanguage)
      const titles = new Map(matching.map((talk) => [talk, titleOf(talk)]))
      return matching.sort((a, b) => collator.compare(titles.get(a)!, titles.get(b)!))
    }
    default:
      return matching
  }
}

/** Compares texts the way a language does, the way the browser does if it does not know it */
export function makeCollator(language?: string | null): Intl.Collator {
  try {
    return new Intl.Collator(language || undefined, { sensitivity: 'base' })
  } catch {
    return new Intl.Collator(undefined, { sensitivity: 'base' })
  }
}
