import { createI18n } from 'vue-i18n'
import { en as vuetifyEn } from 'vuetify/locale'
import en from '../../../locales/en.json'

// One chunk per language, fetched only when that language is used
type Messages = typeof en
// English also carries the messages of Vuetify's own components
type Schema = Messages & { $vuetify?: Partial<typeof vuetifyEn> }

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

/** Rules of a language, those of English for a language the browser does not know */
function pluralRules(locale: string): Intl.PluralRules {
  try {
    // an unknown language does not throw: it silently gets the rules of the
    // language of the browser
    if (Intl.PluralRules.supportedLocalesOf(locale).length) return new Intl.PluralRules(locale)
  } catch {
    // not even a language code
  }
  return new Intl.PluralRules(FALLBACK_LOCALE)
}

/** Plural categories of a language, in the order messages give their forms */
export function pluralCategories(locale: string): string[] {
  const known = pluralRules(locale).resolvedOptions().pluralCategories as readonly string[]
  return PLURAL_CATEGORIES.filter((category) => known.includes(category))
}

/**
 * Which form of a message to use for a count, in a language.
 *
 * Messages with a count have one form per plural category of the language,
 * separated by pipes, in the order zero, one, two, few, many, other: two in
 * English (one | other), four in Russian, six in Arabic, one in Japanese.
 * Having nothing to count is another message, never a form of these.
 */
export function pluralForm(locale: string, count: number, nbForms: number): number {
  if (nbForms <= 1) return 0
  const categories = pluralCategories(locale)
  const category = pluralRules(locale).select(count)
  const index = Math.max(0, categories.indexOf(category))
  if (nbForms === categories.length) return index
  // The forms are not those of the language. Two forms are a singular and a
  // plural, as translators often write following English: the singular is for
  // what the language counts as one
  if (nbForms === 2) return category === 'one' ? 0 : 1
  // Otherwise the last form is the general one, and what comes before is used
  // as far as it goes: a browser which knows fewer categories than the
  // translator (French only got "many" lately), or a translation lacking forms
  return category === 'other' ? nbForms - 1 : Math.min(index, nbForms - 1)
}

// Codes of translatewiki which browsers name wrongly, or not at all
const NAMED_AS: Record<string, string> = { 'sr-ec': 'sr-Cyrl', 'sr-el': 'sr-Latn' }

/** Name of a language in that language, its code if the browser does not know */
export function localeName(locale: string): string {
  try {
    const code = NAMED_AS[locale.toLowerCase()] ?? locale
    const name = new Intl.DisplayNames([code], { type: 'language' }).of(code)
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

/**
 * Messages with those of Vuetify's own components under $vuetify, where it
 * looks for them. The few which this interface shows are translated with ours
 * ("components" in locale files); the rest stays as Vuetify has it in English.
 */
export function withVuetify(messages: Partial<Messages>): Schema {
  const ours: Partial<Messages['components']> = messages.components ?? {}
  const own: Record<string, unknown> = messages === en ? { ...vuetifyEn } : {}
  if (ours.noData) own.noDataText = ours.noData
  if (ours.close) own.close = ours.close
  if (ours.open) own.open = ours.open
  if (ours.loading) own.loading = ours.loading
  if (ours.clear) own.input = { ...(messages === en ? vuetifyEn.input : {}), clear: ours.clear }
  return { ...messages, $vuetify: own } as Schema
}

/**
 * Languages the reader reads, most wanted first: the interface language they
 * chose if they did, then those of their browser. The interface exists in
 * fewer languages than talks do, so its language alone would not tell.
 */
export function readerLanguages(): string[] {
  const stored = storedLocale()
  const browserLanguages = navigator.languages?.length ? navigator.languages : [navigator.language]
  return [...(stored ? [stored] : []), ...browserLanguages.filter(Boolean)]
}

export const i18n = createI18n<[Schema], string, false>({
  legacy: false,
  locale: FALLBACK_LOCALE,
  fallbackLocale: FALLBACK_LOCALE,
  // Vuetify looks for the messages of its own components under $vuetify
  messages: { en: withVuetify(en) },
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
  let hasFailed = false
  let target = availableLocales.includes(locale) ? locale : FALLBACK_LOCALE
  if (target !== FALLBACK_LOCALE && !i18n.global.availableLocales.includes(target)) {
    const path = Object.keys(localeFiles).find((item) => codeOf(item) === target)
    try {
      if (!path) throw new Error('no such locale file')
      const messages = await localeFiles[path]()
      i18n.global.setLocaleMessage(target, withVuetify(messages.default))
    } catch (error) {
      // an interface in English beats no interface at all
      console.error(`Failed to load locale ${target}, falling back on English:`, error)
      target = FALLBACK_LOCALE
      hasFailed = true
    }
  }
  i18n.global.locale.value = target
  applyToDocument(target)
  // a language which could not be loaded this time is not a choice of English
  if (persist && !hasFailed) {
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
