import { beforeEach, describe, expect, it, vi } from 'vitest'
import axios from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { useMainStore } from './main'
import { makeTalk, serveZim } from '@/testing/fixtures'

function makeTalks(count: number) {
  return Array.from({ length: count }, (_, index) => makeTalk(String(index)))
}

describe('main store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.restoreAllMocks()
    window.localStorage.clear()
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  it('fetches a page of a list once, however many ask for it', async () => {
    const zim = serveZim(makeTalks(5), { pageSize: 2 })
    const store = useMainStore()
    store.config = zim.config
    const [first, second] = await Promise.all([
      store.fetchListPage('lists/all/newest', 1),
      store.fetchListPage('lists/all/newest', 1)
    ])
    await store.fetchListPage('lists/all/newest', 1)
    expect(first.map((talk) => talk.id)).toEqual(['2', '3'])
    expect(second).toBe(first)
    expect(zim.fetched('lists/')).toEqual(['lists/all/newest/1'])
  })

  it('tries again a page which failed', async () => {
    const zim = serveZim(makeTalks(3))
    const store = useMainStore()
    zim.failing.add('./lists/all/newest/0.json')
    await expect(store.fetchListPage('lists/all/newest', 0)).rejects.toThrow('404')
    zim.failing.clear()
    expect(await store.fetchListPage('lists/all/newest', 0)).toHaveLength(3)
  })

  it('knows the number of pages of a list', () => {
    const store = useMainStore()
    store.config = serveZim([], { pageSize: 100 }).config
    expect(store.nbPages(0)).toBe(1)
    expect(store.nbPages(100)).toBe(1)
    expect(store.nbPages(101)).toBe(2)
  })

  it('titles talks in a language, page by page', async () => {
    const talks = makeTalks(5)
    talks.forEach((talk) => (talk.languages = ['en', 'fr']))
    const zim = serveZim(talks, {
      pageSize: 2,
      titles: { fr: { '0': 'Zéro', '3': 'Trois' } }
    })
    const store = useMainStore()
    store.config = zim.config
    // nothing is known before titles are fetched
    expect(store.titleOf(talks[3], 'fr')).toBe('Talk 3')

    // only the pages of the talks asked for are fetched: talk 3 is on page 1
    await store.fetchTitles('fr', [talks[3]])
    expect(zim.fetched('titles/')).toEqual(['titles/fr/1'])
    expect(store.titleOf(talks[3], 'fr')).toBe('Trois')
    // a talk which is not listed keeps its default title
    expect(store.titleOf(talks[2], 'fr')).toBe('Talk 2')
    // its page was not fetched: its title is not known yet
    expect(store.titleOf(talks[0], 'fr')).toBe('Talk 0')
    expect(store.titleOf(talks[3], null)).toBe('Talk 3')

    await store.fetchTitles('fr', talks)
    expect(zim.fetched('titles/').sort()).toEqual(['titles/fr/0', 'titles/fr/1', 'titles/fr/2'])
    expect(store.titleOf(talks[0], 'fr')).toBe('Zéro')
  })

  it('asks for a page of titles once, however many ask at the same time', async () => {
    const talks = makeTalks(2)
    talks.forEach((talk) => (talk.languages = ['fr']))
    const zim = serveZim(talks)
    const store = useMainStore()
    store.config = zim.config
    await Promise.all([store.fetchTitles('fr', talks), store.fetchTitles('fr', talks)])
    await store.fetchTitles('fr', talks)
    expect(zim.fetched('titles/')).toEqual(['titles/fr/0'])
  })

  it('does without titles which cannot be fetched, and asks again next time', async () => {
    const talks = makeTalks(1)
    talks[0].languages = ['en', 'fr']
    const zim = serveZim(talks, { titles: { fr: { '0': 'Zéro' } } })
    const store = useMainStore()
    store.config = zim.config
    zim.failing.add('./titles/fr/0.json')
    await store.fetchTitles('fr', talks)
    expect(store.titleOf(talks[0], 'fr')).toBe('Talk 0')
    // the failure is not taken for a page without titles
    zim.failing.clear()
    await store.fetchTitles('fr', talks)
    expect(store.titleOf(talks[0], 'fr')).toBe('Zéro')
    expect(zim.fetched('titles/')).toEqual(['titles/fr/0', 'titles/fr/0'])
  })

  it('remembers the preferences of the reader', () => {
    const store = useMainStore()
    expect(store.settings).toEqual({ talkLanguage: 'auto', subtitles: 'auto' })
    store.saveSettings({ talkLanguage: 'fr' })
    expect(store.settings).toEqual({ talkLanguage: 'fr', subtitles: 'auto' })
    // another visit
    setActivePinia(createPinia())
    expect(useMainStore().settings).toEqual({ talkLanguage: 'fr', subtitles: 'auto' })
  })

  it('does not trust what it finds in the storage', () => {
    window.localStorage.setItem('ted2zim-ui-settings', '{"talkLanguage": 3, "subtitles": "off"}')
    expect(useMainStore().settings).toEqual({ talkLanguage: 'auto', subtitles: 'off' })
    window.localStorage.setItem('ted2zim-ui-settings', 'not JSON')
    setActivePinia(createPinia())
    expect(useMainStore().settings).toEqual({ talkLanguage: 'auto', subtitles: 'auto' })
  })

  it('works where nothing can be stored', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('denied')
    })
    const store = useMainStore()
    store.saveSettings({ subtitles: 'off' })
    expect(store.settings.subtitles).toBe('off')
    expect(axios.get).toBeDefined()
  })
})
