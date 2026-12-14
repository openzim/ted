import type { TalkPreview } from '@/types/zim'

export const SORTS = ['newest', 'oldest', 'popular'] as const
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
  duration: Duration | ''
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
      .replace(/[̀-ͯ]/g, '')
      .toLowerCase()
  )
}

/** Whether criteria ask for anything which has to be looked at talk by talk */
export function isFiltering(criteria: ListingCriteria): boolean {
  return !!(criteria.query.trim() || criteria.language || criteria.duration)
}

/**
 * A test telling whether a talk matches what the reader asked for.
 *
 * `titleOf` gives the title shown for a talk, which depends on the language.
 */
export function makeMatcher(
  criteria: ListingCriteria,
  titleOf: (talk: TalkPreview) => string
): (talk: TalkPreview) => boolean {
  const words = searchable(criteria.query).split(/\s+/).filter(Boolean)
  const range = criteria.duration ? DURATIONS[criteria.duration] : null
  return (talk) => {
    if (criteria.language && !talk.languages.includes(criteria.language)) return false
    if (range) {
      const minutes = talk.duration / 60
      if (minutes < range[0] || minutes >= range[1]) return false
    }
    if (words.length) {
      // the original title is searched too: readers may know a talk by it
      const text = searchable(`${titleOf(talk)} ${talk.title} ${talk.speaker}`)
      if (!words.every((word) => text.includes(word))) return false
    }
    return true
  }
}

/** Most viewed talks first, those whose views are unknown last */
export function byPopularity(talks: readonly TalkPreview[]): TalkPreview[] {
  return [...talks].sort((a, b) => (b.views ?? -1) - (a.views ?? -1))
}

/** Compares texts the way a language does, the way the browser does if it does not know it */
export function makeCollator(language?: string | null): Intl.Collator {
  try {
    return new Intl.Collator(language || undefined, { sensitivity: 'base' })
  } catch {
    return new Intl.Collator(undefined, { sensitivity: 'base' })
  }
}
