import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { usePreferences } from './usePreferences'
import { makeStore } from '@/testing/fixtures'
import type { Settings } from '@/stores/main'

function preferences(settings: Partial<Settings>, ...browserLanguages: string[]) {
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(
    browserLanguages.length ? browserLanguages : ['en-US', 'en']
  )
  const { pinia } = makeStore({ settings })
  let result!: ReturnType<typeof usePreferences>
  const wrapper = mount(
    defineComponent({
      setup() {
        result = usePreferences()
        return () => h('div')
      }
    }),
    { global: { plugins: [pinia] } }
  )
  return { result, wrapper }
}

describe('usePreferences', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    window.localStorage.clear()
  })

  // the ZIM of fixtures has talks in English and French

  it('lists talks in the language of the reader by default, when the ZIM has it', () => {
    // the interface itself may not exist in that language
    expect(preferences({ talkLanguage: 'auto' }, 'fr-CA', 'en').result.talkLanguage.value).toBe(
      'fr'
    )
    expect(preferences({ talkLanguage: 'auto' }, 'de', 'fr').result.talkLanguage.value).toBe('fr')
    expect(preferences({ talkLanguage: 'auto' }, 'de').result.talkLanguage.value).toBeNull()
  })

  it('goes first by the language the reader chose for the interface', () => {
    window.localStorage.setItem('ted2zim-ui-locale', 'fr')
    expect(preferences({ talkLanguage: 'auto' }, 'en').result.talkLanguage.value).toBe('fr')
  })

  it('lists talks in the language the reader chose, or in all of them', () => {
    expect(preferences({ talkLanguage: 'fr' }).result.talkLanguage.value).toBe('fr')
    expect(preferences({ talkLanguage: 'all' }).result.talkLanguage.value).toBeNull()
  })

  it('falls back on the default for a language the ZIM does not have', () => {
    // chosen in another ZIM: preferences are shared
    expect(preferences({ talkLanguage: 'ja' }).result.talkLanguage.value).toBe('en')
  })

  it('shows subtitles to who does not read the language spoken', () => {
    const { subtitleFor } = preferences({ subtitles: 'auto' }).result
    expect(subtitleFor('en', ['en', 'fr'], 'fr')).toBe('fr')
    expect(subtitleFor('en', ['en', 'fr'], 'en')).toBeNull()
    // no subtitles in the language read
    expect(subtitleFor('en', ['en'], 'fr')).toBeNull()
  })

  it('goes by the language of the reader when talks are read in any language', () => {
    const french = preferences({ subtitles: 'auto', talkLanguage: 'all' }, 'fr')
    expect(french.result.subtitleFor('en', ['en', 'fr'], null)).toBe('fr')
    expect(french.result.subtitleFor('fr', ['en', 'fr'], null)).toBeNull()
  })

  it('shows the subtitles the reader asked for, when the talk has them', () => {
    const { subtitleFor } = preferences({ subtitles: 'fr' }).result
    expect(subtitleFor('en', ['en', 'fr'], 'en')).toBe('fr')
    // even for a talk in French: the reader asked
    expect(subtitleFor('fr', ['en', 'fr'], 'fr')).toBe('fr')
    expect(subtitleFor('en', ['en', 'de'], 'en')).toBeNull()
  })

  it('shows no subtitles when the reader wants none', () => {
    const { subtitleFor } = preferences({ subtitles: 'off' }).result
    expect(subtitleFor('en', ['en', 'fr'], 'fr')).toBeNull()
  })
})
