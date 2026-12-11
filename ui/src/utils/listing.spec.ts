import { describe, expect, it } from 'vitest'
import {
  DEFAULT_SORT,
  isDuration,
  isSort,
  listTalks,
  searchable,
  type ListingCriteria
} from './listing'
import type { TalkPreview } from '@/types/zim'

function talk(id: string, overrides: Partial<TalkPreview> = {}): TalkPreview {
  return {
    id,
    slug: `talk_${id}`,
    title: `Talk ${id}`,
    speaker: 'Jane Doe',
    duration: 600,
    publishedAt: '2020-01-01',
    views: 0,
    audioLanguage: 'en',
    languages: ['en'],
    topics: [],
    ...overrides
  }
}

const ANY: ListingCriteria = {
  query: '',
  language: '',
  topic: '',
  duration: '',
  sort: DEFAULT_SORT
}

function ids(talks: TalkPreview[]): string[] {
  return talks.map((item) => item.id)
}

const byOwnTitle = (item: TalkPreview) => item.title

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
    expect(isSort('random')).toBe(false)
    expect(isSort(undefined)).toBe(false)
    expect(isDuration('18+')).toBe(true)
    expect(isDuration('toString')).toBe(false)
    expect(isDuration(['0-6'])).toBe(false)
  })
})

describe('listTalks', () => {
  // most recently published first, as in talks.json
  const talks = [
    talk('3', { publishedAt: '2022-01-01', views: 10, title: 'Zebras', duration: 300 }),
    talk('2', {
      publishedAt: '2021-01-01',
      views: 500,
      title: 'Écoles du futur',
      speaker: 'Amélie Dupont',
      languages: ['fr', 'en'],
      topics: ['education'],
      duration: 900
    }),
    talk('1', {
      publishedAt: '2020-01-01',
      views: null,
      title: 'apples',
      topics: ['education', 'food'],
      duration: 1500
    }),
    talk('0', { publishedAt: '', views: 50, title: 'Mangoes', duration: 360 })
  ]

  it('keeps the given order by default', () => {
    expect(ids(listTalks(talks, ANY, byOwnTitle))).toEqual(['3', '2', '1', '0'])
  })

  it('does not change the list it is given', () => {
    listTalks(talks, { ...ANY, sort: 'title' }, byOwnTitle)
    expect(ids(talks)).toEqual(['3', '2', '1', '0'])
  })

  it('sorts oldest first, undated talks last', () => {
    expect(ids(listTalks(talks, { ...ANY, sort: 'oldest' }, byOwnTitle))).toEqual([
      '1',
      '2',
      '3',
      '0'
    ])
  })

  it('sorts by views, unknown last', () => {
    expect(ids(listTalks(talks, { ...ANY, sort: 'popular' }, byOwnTitle))).toEqual([
      '2',
      '0',
      '3',
      '1'
    ])
  })

  it('sorts by shown title, whatever the case and accents', () => {
    expect(ids(listTalks(talks, { ...ANY, sort: 'title' }, byOwnTitle))).toEqual([
      '1',
      '2',
      '0',
      '3'
    ])
    const reversed = (item: TalkPreview) => String(9 - Number(item.id))
    expect(ids(listTalks(talks, { ...ANY, sort: 'title' }, reversed))).toEqual(['3', '2', '1', '0'])
  })

  it('sorts titles by the rules of their language', () => {
    const swedish = [
      talk('1', { title: 'Zebra' }),
      talk('2', { title: 'Ärlig' }),
      talk('3', { title: 'Apa' })
    ]
    // in Swedish, Ä comes after Z; in German, with A
    expect(ids(listTalks(swedish, { ...ANY, sort: 'title' }, byOwnTitle, 'sv'))).toEqual([
      '3',
      '1',
      '2'
    ])
    expect(ids(listTalks(swedish, { ...ANY, sort: 'title' }, byOwnTitle, 'de'))).toEqual([
      '3',
      '2',
      '1'
    ])
    // a language the browser does not know is no reason to fail
    expect(listTalks(swedish, { ...ANY, sort: 'title' }, byOwnTitle, 'not a locale')).toHaveLength(
      3
    )
  })

  it('searches the title shown now, not the one shown before', () => {
    const one = [talk('1', { title: 'Original' })]
    expect(listTalks(one, { ...ANY, query: 'premier' }, () => 'Premier')).toHaveLength(1)
    // titles of another language came meanwhile
    expect(listTalks(one, { ...ANY, query: 'premier' }, () => 'Erste')).toHaveLength(0)
    expect(listTalks(one, { ...ANY, query: 'erste' }, () => 'Erste')).toHaveLength(1)
  })

  it('filters on language', () => {
    expect(ids(listTalks(talks, { ...ANY, language: 'fr' }, byOwnTitle))).toEqual(['2'])
    expect(listTalks(talks, { ...ANY, language: 'de' }, byOwnTitle)).toEqual([])
  })

  it('filters on topic', () => {
    expect(ids(listTalks(talks, { ...ANY, topic: 'education' }, byOwnTitle))).toEqual(['2', '1'])
  })

  it.each([
    ['0-6', ['3']],
    ['6-12', ['0']],
    ['12-18', ['2']],
    ['18+', ['1']]
  ] as const)('filters on duration %s', (duration, expected) => {
    expect(ids(listTalks(talks, { ...ANY, duration }, byOwnTitle))).toEqual(expected)
  })

  it('searches titles and speakers, whatever the case and accents', () => {
    expect(ids(listTalks(talks, { ...ANY, query: 'ecoles' }, byOwnTitle))).toEqual(['2'])
    expect(ids(listTalks(talks, { ...ANY, query: 'AMELIE' }, byOwnTitle))).toEqual(['2'])
    expect(ids(listTalks(talks, { ...ANY, query: '  ' }, byOwnTitle))).toHaveLength(4)
  })

  it('wants every word, in any order', () => {
    expect(ids(listTalks(talks, { ...ANY, query: 'dupont futur' }, byOwnTitle))).toEqual(['2'])
    expect(listTalks(talks, { ...ANY, query: 'dupont zebras' }, byOwnTitle)).toEqual([])
  })

  it('searches the shown title and the original one', () => {
    const translated = (item: TalkPreview) => (item.id === '3' ? 'Zèbres' : item.title)
    expect(ids(listTalks(talks, { ...ANY, query: 'zebres' }, translated))).toEqual(['3'])
    expect(ids(listTalks(talks, { ...ANY, query: 'zebras' }, translated))).toEqual(['3'])
  })

  it('combines criteria', () => {
    const criteria: ListingCriteria = {
      query: 'jane',
      language: 'en',
      topic: 'education',
      duration: '18+',
      sort: 'popular'
    }
    expect(ids(listTalks(talks, criteria, byOwnTitle))).toEqual(['1'])
  })
})
