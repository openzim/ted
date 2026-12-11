import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TalkGrid from './TalkGrid.vue'
import { makeRouter, makeTalk } from '@/testing/fixtures'
import type { TalkPreview } from '@/types/zim'

function makeTalks(count: number, prefix = ''): TalkPreview[] {
  return Array.from({ length: count }, (_, index) => makeTalk(`${prefix}${index}`))
}

async function mountGrid(talks: TalkPreview[], titleLanguage: string | null = null) {
  const router = makeRouter()
  router.push('/')
  await router.isReady()
  return mount(TalkGrid, {
    props: { talks, titleOf: (talk: TalkPreview) => `Shown ${talk.id}`, titleLanguage },
    global: { plugins: [router] }
  })
}

async function showMore(wrapper: Awaited<ReturnType<typeof mountGrid>>) {
  await wrapper.find('button').trigger('click')
  await flushPromises()
}

describe('TalkGrid', () => {
  beforeEach(() => {
    // each test is a fresh visit
    window.history.replaceState(null, '')
  })

  it('shows talks as a list, with the title it is told', async () => {
    const wrapper = await mountGrid(makeTalks(2))
    expect(wrapper.findAll('ul > li .talk-card')).toHaveLength(2)
    expect(wrapper.find('h2').text()).toBe('Shown 0')
    expect(wrapper.text()).not.toContain('Talk 0')
  })

  it('tells the language of titles, for the talks which have it', async () => {
    const talks = [makeTalk('1', { languages: ['en', 'fr'] }), makeTalk('2')]
    const wrapper = await mountGrid(talks, 'fr')
    const titles = wrapper.findAll('h2')
    expect(titles[0].attributes('lang')).toBe('fr')
    // this talk is not available in French: its title is its own
    expect(titles[1].attributes('lang')).toBeUndefined()
  })

  it('shows a first batch of a long list, and more on demand', async () => {
    const wrapper = await mountGrid(makeTalks(60))
    expect(wrapper.findAll('.talk-card')).toHaveLength(24)
    await showMore(wrapper)
    expect(wrapper.findAll('.talk-card')).toHaveLength(48)
    await showMore(wrapper)
    expect(wrapper.findAll('.talk-card')).toHaveLength(60)
    // nothing more to show
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('offers nothing more when everything is shown', async () => {
    const wrapper = await mountGrid(makeTalks(24))
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('starts again from the beginning of another list', async () => {
    const wrapper = await mountGrid(makeTalks(60))
    await showMore(wrapper)
    await wrapper.setProps({ talks: makeTalks(60, 'other') })
    expect(wrapper.findAll('.talk-card')).toHaveLength(24)
  })

  it('is as long as it was when the reader comes back to it', async () => {
    const first = await mountGrid(makeTalks(60))
    await showMore(first)
    first.unmount()
    // the entry of the history is the one of the list: back, or a reload
    expect(window.history.state.shownTalks).toBe(48)
    const again = await mountGrid(makeTalks(60))
    expect(again.findAll('.talk-card')).toHaveLength(48)
  })

  it('starts from the top on any other visit', async () => {
    const first = await mountGrid(makeTalks(60))
    await showMore(first)
    first.unmount()
    // a link to the list makes a new entry in the history
    window.history.pushState(null, '')
    const fresh = await mountGrid(makeTalks(60))
    expect(fresh.findAll('.talk-card')).toHaveLength(24)
  })

  it('keeps what else the entry of the history holds', async () => {
    window.history.replaceState({ scroll: { top: 120 } }, '')
    const wrapper = await mountGrid(makeTalks(60))
    await showMore(wrapper)
    expect(window.history.state).toEqual({ scroll: { top: 120 }, shownTalks: 48 })
  })

  it('does not trust what it finds in the history', async () => {
    window.history.replaceState({ shownTalks: 'many' }, '')
    const wrapper = await mountGrid(makeTalks(60))
    expect(wrapper.findAll('.talk-card')).toHaveLength(24)
  })
})
