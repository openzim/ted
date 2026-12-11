import { describe, expect, it } from 'vitest'
import { findLocale, isRtl, localeName, matchLocale, pluralForm } from './i18n'

describe('matchLocale', () => {
  const available = ['en', 'fr', 'hi', 'pt-br', 'zh-hans']

  it('picks an exact match', () => {
    expect(matchLocale(['fr'], available)).toBe('fr')
  })

  it('ignores case', () => {
    expect(matchLocale(['PT-BR'], available)).toBe('pt-br')
  })

  it('falls back on the base language of a regional variant', () => {
    expect(matchLocale(['fr-CA'], available)).toBe('fr')
  })

  it('serves a base language with one of its variants', () => {
    expect(matchLocale(['pt'], available)).toBe('pt-br')
  })

  it('honours the order of preference', () => {
    expect(matchLocale(['de', 'hi', 'fr'], available)).toBe('hi')
  })

  it('falls back on English when nothing matches', () => {
    expect(matchLocale(['de', 'ja'], available)).toBe('en')
    expect(matchLocale([], available)).toBe('en')
  })
})

describe('findLocale', () => {
  it('gives nothing rather than English when nothing matches', () => {
    expect(findLocale(['de'], ['en', 'fr'])).toBeNull()
    expect(findLocale(['fr-CA'], ['en', 'fr'])).toBe('fr')
  })

  it('knows the variants of Chinese by script and by region', () => {
    const ted = ['en', 'zh-cn', 'zh-tw']
    expect(findLocale(['zh-hant'], ted)).toBe('zh-tw')
    expect(findLocale(['zh-hans'], ted)).toBe('zh-cn')
    expect(findLocale(['zh-HK'], ted)).toBe('zh-tw')
    expect(findLocale(['zh-TW'], ['en', 'zh-hans', 'zh-hant'])).toBe('zh-hant')
    // no better match than any Chinese
    expect(findLocale(['zh'], ted)).toBe('zh-cn')
  })
})

describe('pluralForm', () => {
  // none | one | several
  it('picks among the three forms of English', () => {
    expect([0, 1, 2, 5, 100].map((count) => pluralForm('en', count, 3))).toEqual([0, 1, 2, 2, 2])
  })

  it('counts zero as one in French, when there is no form for none', () => {
    expect([0, 1, 2].map((count) => pluralForm('fr', count, 2))).toEqual([0, 0, 1])
    expect([0, 1, 2].map((count) => pluralForm('en', count, 2))).toEqual([1, 0, 1])
  })

  // none | one | few | many | other
  it('picks among the forms of Russian', () => {
    expect([0, 1, 3, 5, 21, 22, 25].map((count) => pluralForm('ru', count, 5))).toEqual([
      0, 1, 2, 3, 1, 2, 3
    ])
  })

  // none | one | two | few | many | other
  it('picks among the forms of Arabic', () => {
    expect([0, 1, 2, 5, 11, 100].map((count) => pluralForm('ar', count, 6))).toEqual([
      0, 1, 2, 3, 4, 5
    ])
  })

  it('has a single form in Japanese', () => {
    expect([1, 2, 100].map((count) => pluralForm('ja', count, 2))).toEqual([0, 0, 0])
  })

  it('makes do with a translation which lacks forms', () => {
    // translated with the three forms of English: the last one stands for the rest
    expect([1, 3, 5].map((count) => pluralForm('ru', count, 3))).toEqual([1, 2, 2])
  })

  it('counts as English does in a language the browser does not know', () => {
    expect(pluralForm('not a locale', 1, 3)).toBe(1)
    expect(pluralForm('not a locale', 2, 3)).toBe(2)
  })
})

describe('localeName', () => {
  it('names a language in that language', () => {
    expect(localeName('fr')).toBe('Français')
    expect(localeName('de')).toBe('Deutsch')
    expect(localeName('pt-br')).toMatch(/^Português/)
  })

  it('gives the code back when the browser cannot tell', () => {
    expect(localeName('not a locale')).toBe('not a locale')
  })
})

describe('isRtl', () => {
  it('detects right-to-left languages, including regional variants', () => {
    expect(isRtl('ar')).toBe(true)
    expect(isRtl('fa-IR')).toBe(true)
    expect(isRtl('en')).toBe(false)
  })

  it('lets a script subtag decide', () => {
    expect(isRtl('ku-arab')).toBe(true)
    expect(isRtl('ks-deva')).toBe(false)
    expect(isRtl('ku-latn')).toBe(false)
  })
})
