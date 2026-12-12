import { describe, expect, it } from 'vitest'
import { findLocale, i18n, isRtl, localeName, matchLocale, pluralForm, withVuetify } from './i18n'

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
  /** The form used for each count, by the name its category has in the message */
  function forms(locale: string, counts: number[], names: string[]): string[] {
    return counts.map((count) => names[pluralForm(locale, count, names.length)])
  }

  it('picks between the two forms of English', () => {
    expect(forms('en', [0, 1, 2, 100], ['one', 'other'])).toEqual([
      'other',
      'one',
      'other',
      'other'
    ])
  })

  it('counts zero as one in French', () => {
    expect(forms('fr', [0, 1, 2], ['one', 'other'])).toEqual(['one', 'one', 'other'])
  })

  it('picks among the forms of Russian', () => {
    expect(forms('ru', [1, 2, 5, 11, 21, 22, 25, 100], ['one', 'few', 'many', 'other'])).toEqual([
      'one',
      'few',
      'many',
      'many',
      'one',
      'few',
      'many',
      'many'
    ])
  })

  it('picks among the forms of Arabic, which has one for zero', () => {
    expect(
      forms('ar', [0, 1, 2, 5, 11, 100], ['zero', 'one', 'two', 'few', 'many', 'other'])
    ).toEqual(['zero', 'one', 'two', 'few', 'many', 'other'])
  })

  it('picks among the forms of Latvian, where "zero" is not only zero', () => {
    expect(forms('lv', [0, 1, 2, 10, 21, 30], ['zero', 'one', 'other'])).toEqual([
      'zero',
      'one',
      'other',
      'zero',
      'one',
      'zero'
    ])
  })

  it('has a single form in Japanese, which shows every count', () => {
    expect(forms('ja', [1, 2, 100], ['other'])).toEqual(['other', 'other', 'other'])
  })

  it('agrees with the browser for every count, in languages of all kinds', () => {
    for (const locale of [
      'en',
      'fr',
      'ru',
      'pl',
      'ar',
      'he',
      'cs',
      'lt',
      'lv',
      'ro',
      'ga',
      'cy',
      'ja'
    ]) {
      const rules = new Intl.PluralRules(locale)
      const names = ['zero', 'one', 'two', 'few', 'many', 'other'].filter((name) =>
        rules.resolvedOptions().pluralCategories.includes(name as Intl.LDMLPluralRule)
      )
      for (let count = 0; count <= 1000; count++) {
        expect(names[pluralForm(locale, count, names.length)], `${count} in ${locale}`).toBe(
          rules.select(count)
        )
      }
    }
  })

  it('takes two forms as singular and plural when the language has other forms', () => {
    // what translators write when they follow English
    expect(forms('ru', [1, 2, 5, 21], ['singular', 'plural'])).toEqual([
      'singular',
      'plural',
      'plural',
      'singular'
    ])
    // nothing is one in Japanese: the form with the count
    expect(forms('ja', [1, 2], ['singular', 'plural'])).toEqual(['plural', 'plural'])
  })

  it('makes do with a translation which has not the forms of its language', () => {
    // one form is used for every count
    expect(forms('ru', [1, 3, 5], ['only'])).toEqual(['only', 'only', 'only'])
    // a form too many, as when the translator knows a category the browser does not
    expect(forms('en', [1, 2], ['one', 'many', 'other'])).toEqual(['one', 'other'])
    // forms lacking: the last one stands for the rest
    expect(forms('ar', [1, 2, 5, 100], ['zero', 'one', 'other'])).toEqual([
      'one',
      'other',
      'other',
      'other'
    ])
  })

  it('counts as English does in a language the browser does not know', () => {
    for (const locale of ['not a locale', 'roa-tara', 'map-bms']) {
      expect(forms(locale, [0, 1, 2], ['one', 'other'])).toEqual(['other', 'one', 'other'])
    }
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

describe("messages of Vuetify's own components", () => {
  it('are those of our files in English, next to all those Vuetify has', () => {
    expect(i18n.global.t('$vuetify.noDataText')).toBe('Nothing matches')
    expect(i18n.global.t('$vuetify.input.clear', ['Search'])).toBe('Clear Search')
    // not one of ours
    expect(i18n.global.t('$vuetify.badge')).toBe('Badge')
  })

  it('come with a translation, and fall back on English where it has none', () => {
    i18n.global.setLocaleMessage(
      'fr',
      withVuetify({ components: { noData: 'Rien ne correspond' } } as never)
    )
    i18n.global.locale.value = 'fr'
    try {
      expect(i18n.global.t('$vuetify.noDataText')).toBe('Rien ne correspond')
      expect(i18n.global.t('$vuetify.input.clear', ['Recherche'])).toBe('Clear Recherche')
    } finally {
      i18n.global.locale.value = 'en'
    }
  })
})
