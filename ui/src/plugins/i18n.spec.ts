import { describe, expect, it } from 'vitest'
import { findLocale, isRtl, matchLocale } from './i18n'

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
