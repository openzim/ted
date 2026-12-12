import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import TalkCard from './TalkCard.vue'
import type { TalkPreview } from '@/types/zim'

const talk: TalkPreview = {
  id: '42',
  rank: 0,
  slug: 'jane_doe_a_talk',
  title: 'A talk',
  speaker: 'Jane Doe',
  duration: 243,
  publishedAt: '2020-05-04',
  views: 1234,
  audioLanguage: 'en',
  languages: ['en'],
  topics: ['science']
}

async function mountCard() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/talks/:slug', name: 'talk', component: { template: '<div />' } }
    ]
  })
  const wrapper = mount(TalkCard, { props: { talk }, global: { plugins: [router] } })
  await router.isReady()
  return wrapper
}

describe('TalkCard', () => {
  it('shows who talks about what, and for how long', async () => {
    const wrapper = await mountCard()
    expect(wrapper.text()).toContain('Jane Doe')
    expect(wrapper.text()).toContain('A talk')
    expect(wrapper.text()).toContain('4:03')
  })

  it('links to the talk', async () => {
    const wrapper = await mountCard()
    expect(wrapper.find('a').attributes('href')).toBe('/talks/jane_doe_a_talk')
  })

  it('shows the picture of the talk, and does without when it is missing', async () => {
    const wrapper = await mountCard()
    const image = wrapper.find('img')
    expect(image.attributes('src')).toBe('./videos/42/thumbnail.webp')
    await image.trigger('error')
    expect(wrapper.find('img').exists()).toBe(false)
    // the rest of the card is still there
    expect(wrapper.text()).toContain('4:03')
  })
})
