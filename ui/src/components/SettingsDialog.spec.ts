import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const i18nMock = vi.hoisted(() => ({ availableLocales: ['en'], setLocale: vi.fn() }))

vi.mock('@/plugins/i18n', async (original) => ({
  ...(await original<typeof import('@/plugins/i18n')>()),
  get availableLocales() {
    return i18nMock.availableLocales
  },
  setLocale: i18nMock.setLocale
}))

import SettingsDialog from './SettingsDialog.vue'
import { makeStore } from '@/testing/fixtures'

function mountDialog() {
  const { pinia, store } = makeStore({ settings: { talkLanguage: 'auto', subtitles: 'auto' } })
  store.isSettingsOpen = true
  const wrapper = mount(SettingsDialog, { global: { plugins: [pinia] }, attachTo: document.body })
  return { wrapper, store }
}

type Item = { value: string; title: string }

describe('SettingsDialog', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  afterEach(() => {
    document.body.innerHTML = ''
    i18nMock.availableLocales = ['en']
    i18nMock.setLocale.mockClear()
  })

  it('is only there when asked for, and can be closed', async () => {
    const { wrapper, store } = mountDialog()
    await flushPromises()
    expect(document.body.textContent).toContain('Settings')
    const close = document.querySelector<HTMLElement>('button[aria-label="Close"]')
    close?.click()
    await flushPromises()
    expect(store.isSettingsOpen).toBe(false)
    wrapper.unmount()
  })

  it('offers the languages of talks under their own name, with their number of talks', async () => {
    const { wrapper } = mountDialog()
    await flushPromises()
    const field = wrapper.findAllComponents({ name: 'VAutocomplete' })[0]
    const items = field.props('items') as Item[]
    expect(items.map((item) => item.value)).toEqual(['auto', 'all', 'en', 'fr'])
    expect(items[0].title).toBe('My language, when talks exist in it')
    expect(items[3].title).toContain('Français')
    expect(items[3].title).toContain('(1)')
    expect(field.props('modelValue')).toBe('auto')
  })

  it('remembers the language of talks the reader chooses', async () => {
    const { wrapper, store } = mountDialog()
    await flushPromises()
    const field = wrapper.findAllComponents({ name: 'VAutocomplete' })[0]
    field.vm.$emit('update:modelValue', 'fr')
    expect(store.settings.talkLanguage).toBe('fr')
    expect(JSON.parse(window.localStorage.getItem('ted2zim-ui-settings') ?? '{}')).toEqual({
      talkLanguage: 'fr',
      subtitles: 'auto'
    })
    // an emptied field is not a choice
    field.vm.$emit('update:modelValue', null)
    expect(store.settings.talkLanguage).toBe('fr')
  })

  it('offers subtitles: automatic, off, or a language', async () => {
    const { wrapper, store } = mountDialog()
    await flushPromises()
    const field = wrapper.findAllComponents({ name: 'VAutocomplete' })[1]
    const items = field.props('items') as Item[]
    expect(items.map((item) => item.value)).toEqual(['auto', 'off', 'en', 'fr'])
    // no count here: it would be the number of talks, not of subtitles
    expect(items[3].title).not.toContain('(')
    field.vm.$emit('update:modelValue', 'off')
    expect(store.settings.subtitles).toBe('off')
  })

  it('does not offer the language of the interface while there is a single one', async () => {
    const { wrapper } = mountDialog()
    await flushPromises()
    expect(wrapper.findComponent({ name: 'VSelect' }).exists()).toBe(false)
  })

  it('offers the languages of the interface under their own name, and remembers the choice', async () => {
    i18nMock.availableLocales = ['en', 'fr', 'de']
    const { wrapper } = mountDialog()
    await flushPromises()
    const field = wrapper.findComponent({ name: 'VSelect' })
    const items = field.props('items') as Item[]
    expect(items.map((item) => item.title)).toEqual(['Deutsch', 'English', 'Français'])
    field.vm.$emit('update:modelValue', 'fr')
    expect(i18nMock.setLocale).toHaveBeenCalledWith('fr', { persist: true })
  })
})
