import { beforeEach, describe, expect, it, vi } from 'vitest'
import axios from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { useMainStore } from './main'
import { makeTalk } from '@/testing/fixtures'

describe('main store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.restoreAllMocks()
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  it('fetches talks once', async () => {
    const get = vi.spyOn(axios, 'get').mockResolvedValue({ data: { talks: [makeTalk('1')] } })
    const store = useMainStore()
    await store.fetchTalks()
    await store.fetchTalks()
    expect(get).toHaveBeenCalledTimes(1)
    expect(get).toHaveBeenCalledWith('./talks.json')
    expect(store.talksBySlug.get('talk_1')?.id).toBe('1')
  })

  it('titles a talk in a language when it has another title there', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({
      data: { language: 'fr', titles: { '1': 'Un exposé' } }
    })
    const store = useMainStore()
    const translated = makeTalk('1')
    const untranslated = makeTalk('2')
    // nothing is known before titles are fetched
    expect(store.titleOf(translated, 'fr')).toBe('Talk 1')
    await store.fetchTitles('fr')
    expect(store.titleOf(translated, 'fr')).toBe('Un exposé')
    // a talk which is not listed keeps its default title
    expect(store.titleOf(untranslated, 'fr')).toBe('Talk 2')
    expect(store.titleOf(translated, null)).toBe('Talk 1')
    expect(store.titleOf(translated, 'de')).toBe('Talk 1')
  })

  it('asks for the titles of a language once, however many ask at the same time', async () => {
    const get = vi.spyOn(axios, 'get').mockResolvedValue({
      data: { language: 'fr', titles: { '1': 'Un exposé' } }
    })
    const store = useMainStore()
    const [first, second] = await Promise.all([store.fetchTitles('fr'), store.fetchTitles('fr')])
    await store.fetchTitles('fr')
    expect(get).toHaveBeenCalledTimes(1)
    expect(get).toHaveBeenCalledWith('./titles/fr.json')
    expect(first).toBe(second)
  })

  it('does without titles which cannot be fetched, and does not insist', async () => {
    const get = vi.spyOn(axios, 'get').mockRejectedValue(new Error('404'))
    const store = useMainStore()
    expect(await store.fetchTitles('xx')).toEqual({})
    expect(store.titleOf(makeTalk('1'), 'xx')).toBe('Talk 1')
    await store.fetchTitles('xx')
    expect(get).toHaveBeenCalledTimes(1)
  })
})
