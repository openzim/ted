import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import TalkGrid from './TalkGrid.vue'
import { makeRouter, makeTalk } from '@/testing/fixtures'
import type { TalkPreview } from '@/types/zim'

async function mountGrid(
  talks: TalkPreview[],
  props: { titleLanguage?: string | null; hasMore?: boolean; isLoading?: boolean } = {}
) {
  const router = makeRouter()
  router.push('/')
  await router.isReady()
  return mount(TalkGrid, {
    props: {
      talks,
      titleOf: (talk: TalkPreview) => `Shown ${talk.id}`,
      hasMore: false,
      isLoading: false,
      ...props
    },
    global: { plugins: [router] }
  })
}

describe('TalkGrid', () => {
  it('shows talks as a list, with the title it is told', async () => {
    const wrapper = await mountGrid([makeTalk('1'), makeTalk('2')])
    expect(wrapper.findAll('ul > li .talk-card')).toHaveLength(2)
    expect(wrapper.find('h2').text()).toBe('Shown 1')
    expect(wrapper.text()).not.toContain('Talk 1')
  })

  it('tells the language of titles, for the talks which have it', async () => {
    const talks = [makeTalk('1', { languages: ['en', 'fr'] }), makeTalk('2')]
    const wrapper = await mountGrid(talks, { titleLanguage: 'fr' })
    const titles = wrapper.findAll('h2')
    expect(titles[0].attributes('lang')).toBe('fr')
    // this talk is not available in French: its title is its own
    expect(titles[1].attributes('lang')).toBeUndefined()
  })

  it('asks for more when the reader says so, while there is more', async () => {
    const wrapper = await mountGrid([makeTalk('1')], { hasMore: true })
    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('more')).toHaveLength(1)
  })

  it('offers nothing more when everything is shown', async () => {
    const wrapper = await mountGrid([makeTalk('1')], { hasMore: false })
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('shows that more talks are coming', async () => {
    const wrapper = await mountGrid([makeTalk('1')], { hasMore: true, isLoading: true })
    expect(wrapper.find('button').classes()).toContain('v-btn--loading')
  })
})
