import { createI18n } from 'vue-i18n'
import { en as vuetifyEn } from 'vuetify/locale'
import en from '../../../locales/en.json'

// One chunk per language, fetched only when that language is used
type Messages = typeof en
// English also carries the messages of Vuetify's own components
type Schema = Messages & { $vuetify?: typeof vuetifyEn }

const localeFiles = import.meta.glob<{ default: Messages }>([
  '../../../locales/*.json',
  '!../../../locales/en.json',
  '!../../../locales/qqq.json'
])

const FALLBACK_LOCALE = 'en'
const STORAGE_KEY = 'ted2zim-ui-locale'

// Languages written right-to-left among those the UI may be translated into, as
// translatewiki codes: a script subtag decides when there is one ("ku-arab" is
// right-to-left, "ks-deva" is not)
const RTL_SCRIPTS = new Set(['arab', 'hebr', 'nkoo', 'syrc', 'thaa'])
const LTR_SCRIPTS = new Set(['cyrl', 'deva', 'latn'])
const RTL_LANGUAGES = new Set([
  'ar',
  'arc',
  'azb',
  'ckb',
  'dv',
  'fa',
  'he',
  'ks',
  'mzn',
  'nqo',
  'pnb',
  'ps',
  'sd',
  'skr',
  'ug',
  'ur',
  'yi'
])

function codeOf(path: string): string {
  return path.replace(/^.*\/([^/]+)\.json$/, '$1')
}

/** Codes of the languages the interface is translated into */
export const availableLocales: string[] = [
  FALLBACK_LOCALE,
  ...Object.keys(localeFiles).map(codeOf)
].sort()

export function isRtl(locale: string): boolean {
  const [language, ...subtags] = locale.toLowerCase().split('-')
  if (subtags.some((subtag) => RTL_SCRIPTS.has(subtag))) return true
  if (subtags.some((subtag) => LTR_SCRIPTS.has(subtag))) return false
  return RTL_LANGUAGES.has(language)
}

// Variants of Chinese are named by script here (translatewiki), by region there (TED)
const VARIANTS: Record<string, string[]> = {
  'zh-hans': ['zh-cn', 'zh-sg'],
  'zh-hant': ['zh-tw', 'zh-hk', 'zh-mo'],
  'zh-cn': ['zh-hans'],
  'zh-sg': ['zh-hans'],
  'zh-tw': ['zh-hant'],
  'zh-hk': ['zh-hant', 'zh-tw'],
  'zh-mo': ['zh-hant', 'zh-tw']
}

/**
 * Best of the available languages for a list of wanted languages, most wanted
 * first, null when none fits.
 *
 * A regional variant falls back on its base language ("fr-CA" is served "fr"),
 * and a base language is served by its first regional variant when it is not
 * available itself ("pt" is served "pt-br").
 */
export function findLocale(wanted: readonly string[], available: readonly string[]): string | null {
  const byLowerCode = new Map(available.map((code) => [code.toLowerCase(), code]))
  for (const candidate of wanted) {
    const code = candidate.toLowerCase()
    const exact = byLowerCode.get(code)
    if (exact) return exact
    // the same variant named another way, by its script or by its region
    for (const variant of VARIANTS[code] ?? []) {
      const match = byLowerCode.get(variant)
      if (match) return match
    }
    const base = code.split('-')[0]
    const baseMatch = byLowerCode.get(base)
    if (baseMatch) return baseMatch
    const variant = available.find((item) => item.toLowerCase().startsWith(`${base}-`))
    if (variant) return variant
  }
  return null
}

/** Best interface language for a list of wanted languages, English if none fits */
export function matchLocale(wanted: readonly string[], available: readonly string[]): string {
  return findLocale(wanted, available) ?? FALLBACK_LOCALE
}

/** Plural categories, in the order messages give their forms */
const PLURAL_CATEGORIES = ['zero', 'one', 'two', 'few', 'many', 'other'] as const

/**
 * Which form of a message to use for a count, in a language.
 *
 * Messages with a count are written `none | one | several` in English: a form
 * for zero first, then one form per plural category of the language, in the
 * order one, two, few, many, other. A language with more categories than
 * English simply has more forms (Russian: none | one | few | many | other).
 * A message written with two forms only has no form for zero.
 */
export function pluralForm(locale: string, count: number, nbForms: number): number {
  const withZero = nbForms > 2
  if (withZero && count === 0) return 0
  let rules: Intl.PluralRules
  try {
    rules = new Intl.PluralRules(locale)
  } catch {
    rules = new Intl.PluralRules(FALLBACK_LOCALE)
  }
  const known = rules.resolvedOptions().pluralCategories as readonly string[]
  // "zero" has its form already, when there is one
  const categories = PLURAL_CATEGORIES.filter(
    (category) => known.includes(category) && !(withZero && category === 'zero')
  )
  const index = Math.max(0, categories.indexOf(rules.select(count) as (typeof categories)[number]))
  // a translation which lacks forms uses its last one
  return Math.min(index + (withZero ? 1 : 0), nbForms - 1)
}

/** Name of a language in that language, its code if the browser does not know */
export function localeName(locale: string): string {
  try {
    const name = new Intl.DisplayNames([locale], { type: 'language' }).of(locale)
    if (name && name !== locale) return name.charAt(0).toUpperCase() + name.slice(1)
  } catch {
    // an unknown code, or a browser without Intl.DisplayNames
  }
  return locale
}

function storedLocale(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY)
  } catch {
    // storage is unavailable in some readers
    return null
  }
}

/**
 * Interface language: the reader's explicit choice, otherwise the one forced when
 * the ZIM was built if any, otherwise the browser's languages
 */
export function preferredLocale(forced: string | null = null): string {
  const stored = storedLocale()
  if (stored && availableLocales.includes(stored)) return stored
  if (forced) return matchLocale([forced], availableLocales)
  const browserLanguages = navigator.languages?.length ? navigator.languages : [navigator.language]
  return matchLocale(browserLanguages.filter(Boolean), availableLocales)
}

export const i18n = createI18n<[Schema], string, false>({
  legacy: false,
  locale: FALLBACK_LOCALE,
  fallbackLocale: FALLBACK_LOCALE,
  // Vuetify looks for the messages of its own components under $vuetify
  messages: { en: { ...en, $vuetify: vuetifyEn } },
  pluralRules: Object.fromEntries(
    availableLocales.map((code) => [
      code,
      (count: number, nbForms: number) => pluralForm(code, count, nbForms)
    ])
  )
})

function applyToDocument(locale: string) {
  document.documentElement.setAttribute('lang', locale)
  document.documentElement.setAttribute('dir', isRtl(locale) ? 'rtl' : 'ltr')
}

/** Load the messages of a language if needed, then make it the active one */
export async function setLocale(locale: string, { persist = false } = {}): Promise<void> {
  let target = availableLocales.includes(locale) ? locale : FALLBACK_LOCALE
  if (target !== FALLBACK_LOCALE && !i18n.global.availableLocales.includes(target)) {
    const path = Object.keys(localeFiles).find((item) => codeOf(item) === target)
    try {
      if (!path) throw new Error('no such locale file')
      const messages = await localeFiles[path]()
      i18n.global.setLocaleMessage(target, messages.default)
    } catch (error) {
      // an interface in English beats no interface at all
      console.error(`Failed to load locale ${target}, falling back on English:`, error)
      target = FALLBACK_LOCALE
    }
  }
  i18n.global.locale.value = target
  applyToDocument(target)
  if (persist) {
    try {
      window.localStorage.setItem(STORAGE_KEY, target)
    } catch {
      // not being able to remember the choice is not worth failing for
    }
  }
}

export default async function loadI18n(forced: string | null = null) {
  await setLocale(preferredLocale(forced))
  return i18n
}
