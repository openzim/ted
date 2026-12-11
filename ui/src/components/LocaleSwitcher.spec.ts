import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const i18nMock = vi.hoisted(() => ({
  availableLocales: ['en', 'fr', 'de'],
  setLocale: vi.fn()
}))

vi.mock('@/plugins/i18n', async (original) => ({
  ...(await original<typeof import('@/plugins/i18n')>()),
  get availableLocales() {
    return i18nMock.availableLocales
  },
  setLocale: i18nMock.setLocale
}))

import LocaleSwitcher from './LocaleSwitcher.vue'

function mountSwitcher() {
  return mount(LocaleSwitcher, { attachTo: document.body })
}

describe('LocaleSwitcher', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    i18nMock.availableLocales = ['en', 'fr', 'de']
    i18nMock.setLocale.mockClear()
  })

  it('offers the languages of the interface under their own name', async () => {
    const wrapper = mountSwitcher()
    const button = wrapper.find('button')
    expect(button.attributes('aria-label')).toBe('Language of the interface')
    await button.trigger('click')
    await flushPromises()
    const items = Array.from(document.querySelectorAll('.v-list-item'))
    expect(items.map((item) => item.textContent?.trim())).toEqual([
      'Deutsch',
      'English',
      'Français'
    ])
    expect(items.map((item) => item.getAttribute('lang'))).toEqual(['de', 'en', 'fr'])
  })

  it('changes the language, and remembers the choice', async () => {
    const wrapper = mountSwitcher()
    await wrapper.find('button').trigger('click')
    await flushPromises()
    const french = Array.from(document.querySelectorAll<HTMLElement>('.v-list-item')).find((item) =>
      item.textContent?.includes('Français')
    )
    french?.click()
    expect(i18nMock.setLocale).toHaveBeenCalledWith('fr', { persist: true })
  })

  it('is not there while the interface exists in a single language', () => {
    i18nMock.availableLocales = ['en']
    const wrapper = mountSwitcher()
    expect(wrapper.find('button').exists()).toBe(false)
  })
})
