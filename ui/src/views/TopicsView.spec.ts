import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TopicsView from './TopicsView.vue'
import TopicView from './TopicView.vue'
import { makeRouter, makeStore, makeTalk, serveZim } from '@/testing/fixtures'
import type { Settings } from '@/stores/main'

const topics = [
  { slug: 'science', name: 'science', talksCount: 9 },
  { slug: 'ai', name: 'AI', talksCount: 4 },
  { slug: 'global+issues', name: 'global issues', talksCount: 2 },
  { slug: 'education', name: 'éducation', talksCount: 1 }
]

async function mountView(
  component: typeof TopicsView | typeof TopicView,
  props = {},
  settings: Partial<Settings> = {}
) {
  const zim = serveZim([
    makeTalk('1', { topics: ['global+issues'], languages: ['en', 'fr'] }),
    makeTalk('2', { topics: ['ai'] })
  ])
  const { pinia, store } = makeStore({ config: zim.config, topics, settings })
  const router = makeRouter()
  router.push('/')
  await router.isReady()
  const wrapper = mount(component, { props, global: { plugins: [pinia, router] } })
  await flushPromises()
  mounted = { store, zim }
  return wrapper
}

let mounted: { store: ReturnType<typeof makeStore>['store']; zim: ReturnType<typeof serveZim> }

describe('TopicsView', () => {
  it('lists all topics by name, with their number of talks', async () => {
    const wrapper = await mountView(TopicsView)
    const pills = wrapper.findAll('.topic-pill').map((pill) => pill.text().replace(/\s+/g, ' '))
    expect(pills).toEqual(['AI 4', 'Éducation 1', 'Global issues 2', 'Science 9'])
    expect(wrapper.text()).toContain('4 topics')
  })

  it('lists the topics having talks in the language of the reader', async () => {
    const wrapper = await mountView(TopicsView, {}, { talkLanguage: 'fr' })
    const pills = wrapper.findAll('.topic-pill').map((pill) => pill.text().replace(/\s+/g, ' '))
    // with the number of talks in that language
    expect(pills).toEqual(['Global issues 1'])
    expect(wrapper.text()).toContain('1 topic')
    // the reader is told about the others, and can change language
    const others = wrapper.find('.topics__others')
    expect(others.text()).toContain('3 more topics have talks in other languages only.')
    await others.find('button').trigger('click')
    expect(mounted.store.isSettingsOpen).toBe(true)
  })

  it('tells when what the reader types is a topic of other languages', async () => {
    const wrapper = await mountView(TopicsView, {}, { talkLanguage: 'fr' })
    await wrapper.find('input[type="search"]').setValue('AI')
    expect(wrapper.findAll('.topic-pill')).toHaveLength(0)
    expect(wrapper.find('.topics__others').text()).toContain(
      '1 more topic has talks in other languages only.'
    )
    expect(wrapper.text()).not.toContain('No topic matches your search.')
  })

  it('follows a change of language of the reader', async () => {
    const wrapper = await mountView(TopicsView, {}, { talkLanguage: 'fr' })
    mounted.store.saveSettings({ talkLanguage: 'all' })
    await flushPromises()
    expect(wrapper.findAll('.topic-pill')).toHaveLength(4)
    expect(wrapper.find('.topics__others').exists()).toBe(false)
  })

  it('lists all topics when what they hold in a language cannot be told', async () => {
    const zim = serveZim([makeTalk('1', { topics: ['ai'], languages: ['en', 'fr'] })])
    zim.failing.add('./topics/fr.json')
    const { pinia } = makeStore({ config: zim.config, topics, settings: { talkLanguage: 'fr' } })
    const router = makeRouter()
    router.push('/')
    await router.isReady()
    const wrapper = mount(TopicsView, { global: { plugins: [pinia, router] } })
    await flushPromises()
    expect(wrapper.findAll('.topic-pill')).toHaveLength(4)
  })

  it('leads back to all talks', async () => {
    const wrapper = await mountView(TopicsView)
    const back = wrapper.find('a.page__back')
    expect(back.text()).toBe('All talks')
    expect(back.attributes('href')).toBe('/')
  })

  it('links to the page of each topic, whatever its slug holds', async () => {
    const wrapper = await mountView(TopicsView)
    const links = wrapper.findAll('.topic-pill').map((pill) => pill.attributes('href'))
    expect(links).toContain('/topics/science')
    // the plus sign of a slug is kept as it is, and is not taken for a space
    expect(links).toContain('/topics/global+issues')
  })

  it('narrows down to what the reader types, whatever the case and accents', async () => {
    const wrapper = await mountView(TopicsView)
    await wrapper.find('input[type="search"]').setValue('EDUC')
    expect(wrapper.findAll('.topic-pill')).toHaveLength(1)
    await wrapper.find('input[type="search"]').setValue('nothing')
    expect(wrapper.findAll('.topic-pill')).toHaveLength(0)
    expect(wrapper.text()).toContain('No topic matches your search.')
  })
})

describe('TopicView', () => {
  it('lists the talks of the topic under its name', async () => {
    const wrapper = await mountView(TopicView, { slug: 'global+issues' })
    expect(wrapper.find('h1').text()).toBe('Global issues')
    expect(wrapper.findAll('.talk-card')).toHaveLength(1)
    expect(wrapper.find('.page__back').attributes('href')).toBe('/topics')
  })

  it('says so when the topic is not in the ZIM', async () => {
    const wrapper = await mountView(TopicView, { slug: 'unknown' })
    expect(wrapper.text()).toContain('This topic could not be found')
    expect(wrapper.findAll('.talk-card')).toHaveLength(0)
  })
})
