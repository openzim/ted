import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SpeakerView from './SpeakerView.vue'
import { makeRouter, makeStore, makeTalk, serveZim } from '@/testing/fixtures'

const jane = {
  slug: 'jane_doe',
  name: 'Jane Doe',
  description: 'Scientist',
  bio: 'Jane Doe studies things.',
  photoPath: 'speakers/jane_doe.webp'
}

async function mountView(slug: string, nbTalks = 3) {
  const talks = Array.from({ length: nbTalks + 2 }, (_, index) =>
    makeTalk(String(index), { title: `Talk ${index}` })
  )
  const zim = serveZim(talks, {
    config: { title: 'TED tests' },
    // all talks but the two most recent
    speakers: [{ ...jane, talks: talks.slice(2).map((talk) => talk.id) }]
  })
  const { pinia } = makeStore({ config: zim.config, topics: zim.topics })
  const router = makeRouter()
  router.push(`/speakers/${slug}`)
  await router.isReady()
  const wrapper = mount(SpeakerView, { props: { slug }, global: { plugins: [pinia, router] } })
  await flushPromises()
  return { wrapper, zim }
}

describe('SpeakerView', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(console, 'error').mockImplementation(() => {})
    window.history.replaceState(null, '')
  })

  it('presents the speaker', async () => {
    const { wrapper } = await mountView('jane_doe')
    expect(wrapper.find('h1').text()).toBe('Jane Doe')
    expect(wrapper.text()).toContain('Scientist')
    expect(wrapper.text()).toContain('Jane Doe studies things.')
    expect(wrapper.find('.speaker__photo').attributes('src')).toBe('./speakers/jane_doe.webp')
    expect(document.title).toBe('Jane Doe · TED tests')
  })

  it('lists their talks, and only these, from their own list', async () => {
    const { wrapper, zim } = await mountView('jane_doe')
    const titles = wrapper.findAll('.talk-card__title').map((title) => title.text())
    expect(titles).toEqual(['Talk 2', 'Talk 3', 'Talk 4'])
    expect(wrapper.find('.talk-listing__count').text()).toBe('3 talks')
    expect(zim.fetched('lists/')).toEqual(['lists/speakers/jane_doe/0'])
  })

  it('lists their talks whatever the language the reader lists talks in', async () => {
    // the reader came for this speaker: an empty page would say they have no talk
    const talks = [makeTalk('0', { title: 'Only in English' })]
    const zim = serveZim(talks, { speakers: [{ ...jane, talks: ['0'] }] })
    const { pinia } = makeStore({
      config: zim.config,
      topics: zim.topics,
      settings: { talkLanguage: 'fr' }
    })
    const router = makeRouter()
    router.push('/speakers/jane_doe')
    await router.isReady()
    const wrapper = mount(SpeakerView, {
      props: { slug: 'jane_doe' },
      global: { plugins: [pinia, router] }
    })
    await flushPromises()
    expect(wrapper.findAll('.talk-card__title').map((title) => title.text())).toEqual([
      'Only in English'
    ])
    expect(wrapper.find('.talk-listing__count').text()).toBe('1 talk')
    // nothing is left out for its language: nothing to say about it
    expect(wrapper.find('.talk-listing__language').exists()).toBe(false)
  })

  it('leaves search and sort out for a few talks, and offers them for many', async () => {
    const few = await mountView('jane_doe', 3)
    expect(few.wrapper.find('input[type="search"]').exists()).toBe(false)
    const many = await mountView('jane_doe', 12)
    expect(many.wrapper.find('input[type="search"]').exists()).toBe(true)
  })

  it('leads back to all talks', async () => {
    const { wrapper } = await mountView('jane_doe')
    expect(wrapper.find('a.page__back').attributes('href')).toBe('/')
  })

  it('says so when the speaker is not in the ZIM', async () => {
    const { wrapper, zim } = await mountView('nobody')
    expect(wrapper.find('h1').text()).toBe('This speaker could not be found')
    expect(zim.fetched('lists/')).toEqual([])
  })

  it('shows the speaker asked for last', async () => {
    const { wrapper } = await mountView('nobody')
    await wrapper.setProps({ slug: 'jane_doe' })
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Jane Doe')
    expect(wrapper.findAll('.talk-card')).toHaveLength(3)
  })
})
