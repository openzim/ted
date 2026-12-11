import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TalkListing from './TalkListing.vue'
import { makeRouter, makeStore, makeTalk } from '@/testing/fixtures'

const talks = [
  makeTalk('3', { title: 'Zebras', publishedAt: '2022-01-01', views: 10, duration: 300 }),
  makeTalk('2', {
    title: 'Schools of the future',
    speaker: 'Amélie Dupont',
    publishedAt: '2021-01-01',
    views: 500,
    languages: ['en', 'fr'],
    topics: ['education'],
    duration: 900
  }),
  makeTalk('1', { title: 'Apples', publishedAt: '2020-01-01', topics: ['education'] })
]

async function mountListing(address = '/', props: { topic?: string } = {}) {
  const { pinia, store } = makeStore({ talks, titles: { fr: { '2': 'Écoles du futur' } } })
  const router = makeRouter()
  router.push(address)
  await router.isReady()
  const wrapper = mount(TalkListing, { props, global: { plugins: [pinia, router] } })
  await flushPromises()
  return { wrapper, router, store }
}

function titles(wrapper: Awaited<ReturnType<typeof mountListing>>['wrapper']): string[] {
  return wrapper.findAll('.talk-card__title').map((title) => title.text())
}

describe('TalkListing', () => {
  beforeEach(() => {
    vi.useRealTimers()
  })

  it('lists all talks, most recent first, and counts them', async () => {
    const { wrapper } = await mountListing()
    expect(titles(wrapper)).toEqual(['Zebras', 'Schools of the future', 'Apples'])
    expect(wrapper.find('.talk-listing__count').text()).toBe('3 talks')
  })

  it('follows what the address asks for', async () => {
    const { wrapper } = await mountListing('/?q=dupont')
    expect(titles(wrapper)).toEqual(['Schools of the future'])
    expect(wrapper.find('.talk-listing__count').text()).toBe('1 talk')
    expect(wrapper.find<HTMLInputElement>('input[type="search"]').element.value).toBe('dupont')
  })

  it('sorts as the address asks for', async () => {
    const { wrapper } = await mountListing('/?sort=title')
    expect(titles(wrapper)).toEqual(['Apples', 'Schools of the future', 'Zebras'])
  })

  it('filters on duration', async () => {
    const { wrapper } = await mountListing('/?duration=0-6')
    expect(titles(wrapper)).toEqual(['Zebras'])
  })

  it('shows talks of a language with their title in that language', async () => {
    const { wrapper } = await mountListing('/?lang=fr')
    expect(titles(wrapper)).toEqual(['Écoles du futur'])
  })

  it('ignores values of the address it does not know', async () => {
    const { wrapper } = await mountListing('/?lang=xx&sort=random&duration=forever')
    // all talks, in the default order
    expect(titles(wrapper)).toEqual(['Zebras', 'Schools of the future', 'Apples'])
  })

  it('offers languages under their own name, none being chosen at first', async () => {
    const { wrapper, router } = await mountListing()
    const language = wrapper.findComponent({ name: 'VAutocomplete' })
    // no item stands for "all languages": the field is empty, hence easy to type in
    expect(language.props('modelValue')).toBeNull()
    expect(language.props('placeholder')).toBe('All languages')
    const items = language.props('items') as { value: string; title: string }[]
    expect(items.map((item) => item.value)).toEqual(['en', 'fr'])
    expect(items[1].title).toContain('Français')
    expect(items[1].title).toContain('(1)')

    language.vm.$emit('update:modelValue', 'fr')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ lang: 'fr' })
    // cleared: all languages again
    language.vm.$emit('update:modelValue', null)
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
  })

  it('writes large numbers of talks the way of the language', async () => {
    const many = Array.from({ length: 1234 }, (_, index) => makeTalk(String(index)))
    const { pinia } = makeStore({ talks: many })
    const router = makeRouter()
    router.push('/')
    await router.isReady()
    const wrapper = mount(TalkListing, { global: { plugins: [pinia, router] } })
    expect(wrapper.find('.talk-listing__count').text()).toBe('1,234 talks')
  })

  it('is restricted to a topic when given one', async () => {
    const { wrapper } = await mountListing('/', { topic: 'education' })
    expect(titles(wrapper)).toEqual(['Schools of the future', 'Apples'])
  })

  it('says so when nothing matches, and offers to start again', async () => {
    const { wrapper, router } = await mountListing('/?q=nothing+like+this&sort=title')
    expect(wrapper.findAll('.talk-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('No talk matches your search.')
    await wrapper.find('.talk-listing__empty button').trigger('click')
    await flushPromises()
    // filters are gone, the order is kept
    expect(router.currentRoute.value.query).toEqual({ sort: 'title' })
    expect(titles(wrapper)).toHaveLength(3)
  })

  it('writes what the reader searches in the address, once typing pauses', async () => {
    vi.useFakeTimers()
    const { wrapper, router } = await mountListing()
    const input = wrapper.find('input[type="search"]')
    await input.setValue('zeb')
    expect(router.currentRoute.value.query).toEqual({})
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ q: 'zeb' })
    expect(titles(wrapper)).toEqual(['Zebras'])
  })

  it('waits for talks', async () => {
    const { pinia } = makeStore({ talks: null })
    const router = makeRouter()
    router.push('/')
    await router.isReady()
    const wrapper = mount(TalkListing, { global: { plugins: [pinia, router] } })
    expect(wrapper.attributes('aria-busy')).toBe('true')
    expect(wrapper.find('.talk-listing__count').exists()).toBe(false)
  })
})
