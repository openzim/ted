import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import HomeView from './HomeView.vue'
import { makeConfig, makeRouter, makeStore, makeTalk, serveZim } from '@/testing/fixtures'
import type { Settings } from '@/stores/main'
import type { Config, TopicInfo } from '@/types/zim'

function makeTopics(count: number): TopicInfo[] {
  return Array.from({ length: count }, (_, index) => ({
    slug: `topic-${index}`,
    name: `topic ${index}`,
    talksCount: count - index
  }))
}

async function mountHome(config: Config, topics: TopicInfo[], settings: Partial<Settings> = {}) {
  const zim = serveZim([
    makeTalk('1', { topics: ['topic-2'], languages: ['en', 'fr'] }),
    makeTalk('2', { topics: ['topic-1', 'topic-2'], languages: ['en', 'fr'] })
  ])
  const { pinia } = makeStore({
    config: { ...zim.config, ...config, languages: zim.config.languages, talksCount: 2 },
    topics,
    settings
  })
  const router = makeRouter()
  router.push('/')
  await router.isReady()
  const wrapper = mount(HomeView, { global: { plugins: [pinia, router] } })
  await flushPromises()
  return wrapper
}

describe('HomeView', () => {
  it('presents the ZIM and lists its talks', async () => {
    const wrapper = await mountHome(makeConfig(), makeTopics(3))
    expect(wrapper.find('h1').text()).toBe('TED tests')
    expect(wrapper.find('.page__lead').text()).toBe('Talks for tests')
    expect(wrapper.findAll('.talk-card')).toHaveLength(2)
  })

  it('presents the playlist when the ZIM is one', async () => {
    const config = makeConfig({
      mode: 'playlist',
      playlist: { id: '171', title: 'The most popular', description: 'Popular talks' }
    })
    const wrapper = await mountHome(config, makeTopics(3))
    expect(wrapper.find('h1').text()).toBe('The most popular')
    expect(wrapper.find('.page__lead').text()).toBe('Popular talks')
  })

  it('offers the topics most used in the language of the reader', async () => {
    const wrapper = await mountHome(makeConfig(), makeTopics(20), { talkLanguage: 'fr' })
    const pills = wrapper.findAll('.topic-pill').map((pill) => pill.text())
    expect(pills).toEqual(['Topic 2', 'Topic 1'])
    expect(wrapper.find('.home__all-topics').attributes('href')).toBe('/topics')
  })

  it('offers the most used topics, and a way to all of them', async () => {
    const wrapper = await mountHome(makeConfig(), makeTopics(20))
    const pills = wrapper.findAll('.topic-pill')
    expect(pills).toHaveLength(14)
    expect(pills[0].text()).toBe('Topic 0')
    expect(wrapper.find('.home__all-topics').attributes('href')).toBe('/topics')
  })

  it('does not point to all topics when they are all there', async () => {
    const wrapper = await mountHome(makeConfig(), makeTopics(5))
    expect(wrapper.findAll('.topic-pill')).toHaveLength(5)
    expect(wrapper.find('.home__all-topics').exists()).toBe(false)
  })

  it('offers no topic when there is a single one', async () => {
    const wrapper = await mountHome(makeConfig(), makeTopics(1))
    expect(wrapper.find('.home__topics').exists()).toBe(false)
  })
})
