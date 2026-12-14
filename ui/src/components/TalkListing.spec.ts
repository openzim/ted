import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TalkListing from './TalkListing.vue'
import { makeRouter, makeStore, makeTalk, serveZim } from '@/testing/fixtures'
import type { Settings } from '@/stores/main'
import type { TalkPreview } from '@/types/zim'

type Zim = ReturnType<typeof serveZim>

/** Talks numbered from the most recent (0) to the oldest */
function makeTalks(count: number, overrides: (index: number) => Partial<TalkPreview> = () => ({})) {
  return Array.from({ length: count }, (_, index) =>
    makeTalk(String(index), {
      title: `Talk ${index}`,
      publishedAt: `20${String(99 - index).padStart(2, '0')}-01-01`,
      views: index,
      ...overrides(index)
    })
  )
}

async function mountListing(
  zim: Zim,
  options: { address?: string; topic?: string; settings?: Partial<Settings> } = {}
) {
  const { pinia, store } = makeStore({
    config: zim.config,
    topics: zim.topics,
    settings: options.settings
  })
  const router = makeRouter()
  router.push(options.address ?? '/')
  await router.isReady()
  const wrapper = mount(TalkListing, {
    props: options.topic ? { topic: options.topic } : {},
    global: { plugins: [pinia, router] }
  })
  await flushPromises()
  return { wrapper, router, store }
}

type Wrapper = Awaited<ReturnType<typeof mountListing>>['wrapper']

function titles(wrapper: Wrapper): string[] {
  return wrapper.findAll('.talk-card__title').map((title) => title.text())
}

function count(wrapper: Wrapper): string {
  return wrapper.find('.talk-listing__count').text()
}

async function showMore(wrapper: Wrapper) {
  await wrapper.find('.talk-grid__more button').trigger('click')
  await flushPromises()
}

describe('TalkListing', () => {
  beforeEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
    vi.spyOn(console, 'error').mockImplementation(() => {})
    // each test is a fresh visit
    window.history.replaceState(null, '')
  })

  it('shows a first batch of talks from the first page only', async () => {
    const zim = serveZim(makeTalks(300), { pageSize: 100 })
    const { wrapper } = await mountListing(zim)
    expect(titles(wrapper)).toHaveLength(24)
    expect(titles(wrapper)[0]).toBe('Talk 0')
    // the number of talks is known without reading them
    expect(count(wrapper)).toBe('300 talks')
    expect(zim.fetched('lists/')).toEqual(['lists/all/newest/0'])
    // talks are listed in all languages: no titles to fetch
    expect(zim.fetched('titles/')).toEqual([])
  })

  it('reads further pages as the reader goes on', async () => {
    const zim = serveZim(makeTalks(70), { pageSize: 30 })
    const { wrapper } = await mountListing(zim)
    expect(titles(wrapper)).toHaveLength(24)
    expect(zim.fetched('lists/')).toEqual(['lists/all/newest/0'])
    // the next batch needs the next page
    await showMore(wrapper)
    expect(titles(wrapper)).toHaveLength(48)
    expect(zim.fetched('lists/')).toEqual(['lists/all/newest/0', 'lists/all/newest/1'])
    await showMore(wrapper)
    expect(titles(wrapper)).toHaveLength(70)
    expect(titles(wrapper)[69]).toBe('Talk 69')
    // nothing more to show
    expect(wrapper.find('.talk-grid__more').exists()).toBe(false)
  })

  it('lists oldest talks first by reading the list from its end, undated talks last', async () => {
    const talks = makeTalks(7, (index) => (index >= 5 ? { publishedAt: '' } : {}))
    const zim = serveZim(talks, { pageSize: 3 })
    const { wrapper } = await mountListing(zim, { address: '/?sort=oldest' })
    expect(titles(wrapper)).toEqual([
      'Talk 4',
      'Talk 3',
      'Talk 2',
      'Talk 1',
      'Talk 0',
      'Talk 5',
      'Talk 6'
    ])
    expect(zim.fetched('lists/')[0]).toBe('lists/all/newest/2')
  })

  it('lists most viewed talks first from the list made for it', async () => {
    const zim = serveZim(makeTalks(50), { pageSize: 30 })
    const { wrapper } = await mountListing(zim, { address: '/?sort=popular' })
    expect(titles(wrapper).slice(0, 3)).toEqual(['Talk 49', 'Talk 48', 'Talk 47'])
    expect(zim.fetched('lists/')).toEqual(['lists/all/popular/0'])
  })

  it('searches by reading pages until it has enough, and no further', async () => {
    const talks = makeTalks(90, (index) => (index % 10 === 0 ? { speaker: 'Amélie Dupont' } : {}))
    const zim = serveZim(talks, { pageSize: 30 })
    const { wrapper } = await mountListing(zim, { address: '/?q=dupont' })
    // 9 talks match, less than a batch: every page was read to find them
    expect(titles(wrapper)).toEqual([0, 10, 20, 30, 40, 50, 60, 70, 80].map((n) => `Talk ${n}`))
    expect(zim.fetched('lists/')).toHaveLength(3)
    expect(count(wrapper)).toBe('9 talks')
    expect(wrapper.find<HTMLInputElement>('input[type="search"]').element.value).toBe('dupont')
  })

  it('does not tell how many talks match before having read them all', async () => {
    const zim = serveZim(makeTalks(90), { pageSize: 30 })
    const { wrapper } = await mountListing(zim, { address: '/?q=talk' })
    // a batch was found on the first page
    expect(titles(wrapper)).toHaveLength(24)
    expect(zim.fetched('lists/')).toEqual(['lists/all/newest/0'])
    expect(count(wrapper)).toBe('')
    await showMore(wrapper)
    expect(count(wrapper)).toBe('')
    // the last page is read: the number is known, though not all talks are shown
    await showMore(wrapper)
    expect(titles(wrapper)).toHaveLength(72)
    expect(count(wrapper)).toBe('90 talks')
  })

  it('filters on duration', async () => {
    const zim = serveZim(makeTalks(6, (index) => ({ duration: index === 4 ? 300 : 900 })))
    const { wrapper } = await mountListing(zim, { address: '/?duration=0-6' })
    expect(titles(wrapper)).toEqual(['Talk 4'])
    expect(count(wrapper)).toBe('1 talk')
  })

  it('ignores values of the address it does not know', async () => {
    const zim = serveZim(makeTalks(3))
    const { wrapper } = await mountListing(zim, { address: '/?sort=title&duration=forever' })
    expect(titles(wrapper)).toEqual(['Talk 0', 'Talk 1', 'Talk 2'])
  })

  it('lists the talks of the language of the reader, titled in it', async () => {
    const talks = makeTalks(4, (index) => (index % 2 ? { languages: ['en', 'fr'] } : {}))
    const zim = serveZim(talks, { titles: { fr: { '1': 'Exposé un' } } })
    const { wrapper } = await mountListing(zim, { settings: { talkLanguage: 'fr' } })
    // talk 3 is available in French under the same title
    expect(titles(wrapper)).toEqual(['Exposé un', 'Talk 3'])
    expect(wrapper.find('h2').attributes('lang')).toBe('fr')
    // languages know how many talks they have
    expect(count(wrapper)).toBe('2 talks')
    expect(zim.fetched('titles/')).toEqual(['titles/fr/0'])
    // the reader is told, and can change it
    const reminder = wrapper.find('.talk-listing__language')
    // and that there is more to see in other languages
    expect(reminder.text()).toBe('Talks available in Français · 2 more in other languages')
    await reminder.trigger('click')
    expect(wrapper.emitted('settings')).toHaveLength(1)
  })

  it('searches titles in the language of the reader', async () => {
    const talks = makeTalks(3, () => ({ languages: ['en', 'fr'] }))
    const zim = serveZim(talks, { titles: { fr: { '1': 'Écoles du futur' } } })
    const { wrapper } = await mountListing(zim, {
      address: '/?q=ecoles',
      settings: { talkLanguage: 'fr' }
    })
    expect(titles(wrapper)).toEqual(['Écoles du futur'])
  })

  it('follows a change of language of the reader', async () => {
    const talks = makeTalks(3, (index) => (index === 1 ? { languages: ['en', 'fr'] } : {}))
    const zim = serveZim(talks, { titles: { fr: { '1': 'Exposé un' } } })
    const { wrapper, store } = await mountListing(zim)
    expect(titles(wrapper)).toHaveLength(3)
    expect(wrapper.find('.talk-listing__language').exists()).toBe(false)
    store.saveSettings({ talkLanguage: 'fr' })
    await flushPromises()
    expect(titles(wrapper)).toEqual(['Exposé un'])
  })

  it('lists the talks of a topic from its own pages', async () => {
    const talks = makeTalks(80, (index) => ({ topics: index % 2 ? ['education'] : ['art'] }))
    const zim = serveZim(talks, { pageSize: 30 })
    const { wrapper } = await mountListing(zim, { topic: 'education' })
    expect(titles(wrapper).slice(0, 2)).toEqual(['Talk 1', 'Talk 3'])
    expect(count(wrapper)).toBe('40 talks')
    expect(zim.fetched('lists/')).toEqual(['lists/topics/education/0'])
  })

  it('knows the number of talks of a topic in the language of the reader', async () => {
    const talks = makeTalks(400, (index) => ({
      topics: index % 2 ? ['education'] : ['art'],
      languages: index % 4 ? ['en'] : ['en', 'fr']
    }))
    const zim = serveZim(talks, { pageSize: 30 })
    const english = await mountListing(zim, {
      topic: 'education',
      settings: { talkLanguage: 'en' }
    })
    expect(count(english.wrapper)).toBe('200 talks')
    // all talks are in English: nothing more to see in other languages
    expect(english.wrapper.find('.talk-listing__language').text()).toBe(
      'Talks available in English'
    )
    // topics know how many talks they have in each language
    const french = await mountListing(zim, { topic: 'art', settings: { talkLanguage: 'fr' } })
    expect(count(french.wrapper)).toBe('100 talks')
    expect(french.wrapper.find('.talk-listing__language').text()).toBe(
      'Talks available in Français · 100 more in other languages'
    )
  })

  it('counts the talks of a topic by reading it when topics cannot tell', async () => {
    const talks = makeTalks(4, (index) => ({
      topics: ['art'],
      languages: index ? ['en'] : ['en', 'fr']
    }))
    const zim = serveZim(talks)
    zim.failing.add('./topics/fr.json')
    const { wrapper } = await mountListing(zim, { topic: 'art', settings: { talkLanguage: 'fr' } })
    expect(titles(wrapper)).toEqual(['Talk 0'])
    expect(count(wrapper)).toBe('1 talk')
  })

  it('does not tell how many talks other languages have when talks are searched', async () => {
    const talks = makeTalks(4, (index) => (index % 2 ? { languages: ['en', 'fr'] } : {}))
    const zim = serveZim(talks)
    const { wrapper } = await mountListing(zim, {
      address: '/?q=talk',
      settings: { talkLanguage: 'fr' }
    })
    expect(wrapper.find('.talk-listing__language').text()).toBe('Talks available in Français')
  })

  it('tells when a topic only has talks in other languages', async () => {
    const talks = makeTalks(3, (index) =>
      index ? { topics: ['art'] } : { topics: ['science'], languages: ['en', 'fr'] }
    )
    const zim = serveZim(talks)
    const { wrapper } = await mountListing(zim, { topic: 'art', settings: { talkLanguage: 'fr' } })
    expect(count(wrapper)).toBe('No talk')
    const empty = wrapper.find('.talk-listing__empty')
    expect(empty.text()).toContain('No talk is available in Français here.')
    expect(empty.text()).toContain('2 talks are available in other languages.')
    // nothing to reset: what helps is another language
    expect(empty.text()).not.toContain('Show all talks')
    await empty.find('button').trigger('click')
    expect(wrapper.emitted('settings')).toHaveLength(1)
  })

  it('sorts a topic by views by reading all of it', async () => {
    const talks = makeTalks(80, (index) => ({ topics: index % 2 ? ['education'] : ['art'] }))
    const zim = serveZim(talks, { pageSize: 30 })
    const { wrapper } = await mountListing(zim, { topic: 'education', address: '/?sort=popular' })
    expect(titles(wrapper).slice(0, 3)).toEqual(['Talk 79', 'Talk 77', 'Talk 75'])
    expect(zim.fetched('lists/').sort()).toEqual([
      'lists/topics/education/0',
      'lists/topics/education/1'
    ])
  })

  it('says so when nothing matches, and offers to start again', async () => {
    const zim = serveZim(makeTalks(3))
    const { wrapper, router } = await mountListing(zim, { address: '/?q=nothing&sort=oldest' })
    expect(wrapper.findAll('.talk-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('No talk matches your search.')
    expect(count(wrapper)).toBe('No talk')
    await wrapper.find('.talk-listing__empty button').trigger('click')
    await flushPromises()
    // filters are gone, the order is kept
    expect(router.currentRoute.value.query).toEqual({ sort: 'oldest' })
    expect(titles(wrapper)).toHaveLength(3)
  })

  it('writes what the reader searches in the address, once typing pauses', async () => {
    vi.useFakeTimers()
    const zim = serveZim(makeTalks(3, (index) => (index === 2 ? { title: 'Zebras' } : {})))
    const { wrapper, router } = await mountListing(zim)
    await wrapper.find('input[type="search"]').setValue('zeb')
    expect(router.currentRoute.value.query).toEqual({})
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ q: 'zeb' })
    expect(titles(wrapper)).toEqual(['Zebras'])
  })

  it('forgets a search the reader moved on from, whatever comes back late', async () => {
    const zim = serveZim(
      makeTalks(40, (index) => (index === 39 ? { title: 'Zebras' } : {})),
      {
        pageSize: 10
      }
    )
    const { wrapper, router } = await mountListing(zim, { address: '/?q=zebras' })
    router.replace({ query: { q: 'talk 1' } })
    await flushPromises()
    expect(titles(wrapper)[0]).toBe('Talk 1')
    expect(titles(wrapper)).not.toContain('Zebras')
  })

  it('is as long as it was when the reader comes back to it', async () => {
    const zim = serveZim(makeTalks(100), { pageSize: 30 })
    const first = await mountListing(zim)
    await showMore(first.wrapper)
    expect(window.history.state.shownTalks).toBe(48)
    first.wrapper.unmount()
    // the entry of the history is the one of the list: back, or a reload
    const again = await mountListing(zim)
    expect(titles(again.wrapper)).toHaveLength(48)
    again.wrapper.unmount()
    // a link to the list makes a new entry in the history: from the top
    window.history.pushState(null, '')
    const fresh = await mountListing(zim)
    expect(titles(fresh.wrapper)).toHaveLength(24)
  })

  it('says so when talks cannot be fetched, and tries again when asked', async () => {
    const zim = serveZim(makeTalks(3))
    zim.failing.add('./lists/all/newest/0.json')
    const { wrapper } = await mountListing(zim)
    expect(wrapper.text()).toContain('This content could not be loaded.')
    expect(wrapper.findAll('.talk-card')).toHaveLength(0)
    zim.failing.clear()
    await wrapper.find('.talk-listing__failure button').trigger('click')
    await flushPromises()
    expect(titles(wrapper)).toHaveLength(3)
    expect(wrapper.find('.talk-listing__failure').exists()).toBe(false)
  })

  it('waits for topics before listing those of one', async () => {
    const zim = serveZim(makeTalks(3, () => ({ topics: ['art'] })))
    const { pinia, store } = makeStore({ config: zim.config, topics: null })
    const router = makeRouter()
    router.push('/')
    await router.isReady()
    const wrapper = mount(TalkListing, {
      props: { topic: 'art' },
      global: { plugins: [pinia, router] }
    })
    await flushPromises()
    expect(zim.fetched('lists/')).toEqual([])
    store.topics = zim.topics
    await flushPromises()
    expect(wrapper.findAll('.talk-card')).toHaveLength(3)
  })
})
