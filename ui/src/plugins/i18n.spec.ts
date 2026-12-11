import { describe, expect, it } from 'vitest'
import { isRtl, matchLocale } from './i18n'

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
