import { describe, expect, it } from 'vitest'
import {
  byPopularity,
  isDuration,
  isFiltering,
  isSort,
  makeCollator,
  makeMatcher,
  searchable,
  type ListingCriteria
} from './listing'
import { makeTalk } from '@/testing/fixtures'
import type { TalkPreview } from '@/types/zim'

const ANY: ListingCriteria = { query: '', language: '', duration: '' }

const byOwnTitle = (item: TalkPreview) => item.title

function matching(
  talks: TalkPreview[],
  criteria: Partial<ListingCriteria>,
  titleOf = byOwnTitle
): string[] {
  return talks.filter(makeMatcher({ ...ANY, ...criteria }, titleOf)).map((item) => item.id)
}

describe('searchable', () => {
  it('ignores case and accents', () => {
    expect(searchable('Café Noël')).toBe('cafe noel')
  })

  it('takes typographic variants apart', () => {
    expect(searchable('ｆｕｌｌ ﬁne')).toBe('full fine')
  })

  it('leaves other scripts readable', () => {
    for (const text of ['مرحبا', 'שלום', 'नमस्ते', '안녕하세요', 'こんにちは', '你好']) {
      // what is typed finds what is written the same way
      expect(searchable(text)).toBe(searchable(text.normalize('NFC')))
      expect(searchable(text).length).toBeGreaterThan(0)
    }
    // Korean syllables are taken apart on both sides alike
    expect(searchable('안녕하세요').includes(searchable('안녕'))).toBe(true)
  })
})

describe('isSort and isDuration', () => {
  it('only accept known values', () => {
    expect(isSort('popular')).toBe(true)
    // sorting by title needed all talks at once: it is gone
    expect(isSort('title')).toBe(false)
    expect(isSort(undefined)).toBe(false)
    expect(isDuration('18+')).toBe(true)
    expect(isDuration('toString')).toBe(false)
    expect(isDuration(['0-6'])).toBe(false)
  })
})

describe('isFiltering', () => {
  it('tells whether talks have to be looked at one by one', () => {
    expect(isFiltering(ANY)).toBe(false)
    expect(isFiltering({ ...ANY, query: '  ' })).toBe(false)
    expect(isFiltering({ ...ANY, query: 'a' })).toBe(true)
    expect(isFiltering({ ...ANY, language: 'fr' })).toBe(true)
    expect(isFiltering({ ...ANY, duration: '0-6' })).toBe(true)
  })
})

describe('makeMatcher', () => {
  const talks = [
    makeTalk('3', { title: 'Zebras', duration: 300 }),
    makeTalk('2', {
      title: 'Écoles du futur',
      speaker: 'Amélie Dupont',
      languages: ['fr', 'en'],
      duration: 900
    }),
    makeTalk('1', { title: 'apples', duration: 1500 }),
    makeTalk('0', { title: 'Mangoes', duration: 360 })
  ]

  it('matches everything when nothing is asked', () => {
    expect(matching(talks, {})).toEqual(['3', '2', '1', '0'])
  })

  it('filters on language', () => {
    expect(matching(talks, { language: 'fr' })).toEqual(['2'])
    expect(matching(talks, { language: 'de' })).toEqual([])
  })

  it.each([
    ['0-6', ['3']],
    ['6-12', ['0']],
    ['12-18', ['2']],
    ['18+', ['1']]
  ] as const)('filters on duration %s', (duration, expected) => {
    expect(matching(talks, { duration })).toEqual(expected)
  })

  it('searches titles and speakers, whatever the case and accents', () => {
    expect(matching(talks, { query: 'ecoles' })).toEqual(['2'])
    expect(matching(talks, { query: 'AMELIE' })).toEqual(['2'])
    expect(matching(talks, { query: '  ' })).toHaveLength(4)
  })

  it('wants every word, in any order', () => {
    expect(matching(talks, { query: 'dupont futur' })).toEqual(['2'])
    expect(matching(talks, { query: 'dupont zebras' })).toEqual([])
  })

  it('searches the shown title and the original one', () => {
    const translated = (item: TalkPreview) => (item.id === '3' ? 'Zèbres' : item.title)
    expect(matching(talks, { query: 'zebres' }, translated)).toEqual(['3'])
    expect(matching(talks, { query: 'zebras' }, translated)).toEqual(['3'])
  })

  it('combines criteria', () => {
    expect(matching(talks, { query: 'jane', language: 'en', duration: '18+' })).toEqual(['1'])
  })
})

describe('byPopularity', () => {
  it('puts most viewed talks first, unknown last, without touching the list', () => {
    const talks = [
      makeTalk('a', { views: 10 }),
      makeTalk('b', { views: null }),
      makeTalk('c', { views: 500 })
    ]
    expect(byPopularity(talks).map((item) => item.id)).toEqual(['c', 'a', 'b'])
    expect(talks.map((item) => item.id)).toEqual(['a', 'b', 'c'])
  })
})

describe('makeCollator', () => {
  it('compares as a language does', () => {
    // in Swedish, Ä comes after Z; in German, with A
    expect(['Zebra', 'Ärlig', 'Apa'].sort(makeCollator('sv').compare)).toEqual([
      'Apa',
      'Zebra',
      'Ärlig'
    ])
    expect(['Zebra', 'Ärlig', 'Apa'].sort(makeCollator('de').compare)).toEqual([
      'Apa',
      'Ärlig',
      'Zebra'
    ])
  })

  it('makes do with a language the browser does not know', () => {
    expect(makeCollator('not a locale').compare('a', 'b')).toBeLessThan(0)
  })
})
