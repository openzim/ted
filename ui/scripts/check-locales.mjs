// Checks the translation files of the interface (../locales/*.json):
// - en.json (the reference) and qqq.json (its documentation) have the same messages
// - other languages only translate messages which exist, with the same
//   placeholders, in a syntax the interface can read (a stray @, { or | breaks
//   a message), and with a number of forms which makes sense for a message
//   with a count: one, two (singular and plural), or one per plural category
//   of the language
// - every message of en.json is used by the interface
// Exits with 1, after listing what is wrong.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { baseCompile } from '@intlify/message-compiler'

const root = fileURLToPath(new URL('..', import.meta.url))
const localesDir = join(root, '..', 'locales')
const problems = []

function flatten(messages, prefix = '') {
  const flat = {}
  for (const [key, value] of Object.entries(messages)) {
    if (key === '@metadata') continue
    const path = prefix ? `${prefix}.${key}` : key
    if (value !== null && typeof value === 'object') Object.assign(flat, flatten(value, path))
    else flat[path] = value
  }
  return flat
}

function load(name) {
  try {
    return flatten(JSON.parse(readFileSync(join(localesDir, name), 'utf-8')))
  } catch (error) {
    problems.push(`${name}: cannot be read as JSON (${error.message})`)
    return {}
  }
}

const placeholders = (message) => new Set(String(message).match(/\{[^}]+\}/g) ?? [])
const nbForms = (message) => String(message).split('|').length

/** What makes a message unreadable by the interface, null when it is fine */
function syntaxError(message) {
  const errors = []
  try {
    baseCompile(message, { onError: (error) => errors.push(error.message) })
  } catch (error) {
    errors.push(error.message)
  }
  return errors[0] ?? null
}

const CATEGORIES = ['zero', 'one', 'two', 'few', 'many', 'other']
/** Number of plural categories of a language, those of English when it is not known */
function nbCategories(code) {
  let locale = 'en'
  try {
    if (Intl.PluralRules.supportedLocalesOf(code).length) locale = code
  } catch {
    // not a language code Intl knows of
  }
  const known = new Intl.PluralRules(locale).resolvedOptions().pluralCategories
  return CATEGORIES.filter((category) => known.includes(category)).length
}

const en = load('en.json')
const qqq = load('qqq.json')

for (const key of Object.keys(en)) {
  if (!(key in qqq)) problems.push(`qqq.json: "${key}" is not documented`)
  if (typeof en[key] !== 'string' || !en[key].trim()) {
    problems.push(`en.json: "${key}" is empty`)
    continue
  }
  const error = syntaxError(en[key])
  if (error) problems.push(`en.json: "${key}" cannot be read (${error})`)
  // English has two forms: one, other
  if (nbForms(en[key]) > 2) problems.push(`en.json: "${key}" has more than two forms`)
}
for (const [key, text] of Object.entries(qqq)) {
  if (typeof text !== 'string' || !text.trim()) problems.push(`qqq.json: "${key}" is empty`)
}
for (const key of Object.keys(qqq)) {
  if (!(key in en)) problems.push(`qqq.json: "${key}" documents a message which does not exist`)
}

for (const file of readdirSync(localesDir).sort()) {
  if (!file.endsWith('.json') || file === 'en.json' || file === 'qqq.json') continue
  const code = file.slice(0, -'.json'.length)
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(code)) {
    problems.push(`${file}: not named after a language code, in lower case with hyphens`)
  }
  const messages = load(file)
  for (const [key, message] of Object.entries(messages)) {
    if (!(key in en)) {
      problems.push(`${file}: "${key}" translates a message which does not exist`)
      continue
    }
    if (typeof message !== 'string' || !message.trim()) {
      problems.push(`${file}: "${key}" is empty, or not a text`)
      continue
    }
    const error = syntaxError(message)
    if (error) {
      problems.push(`${file}: "${key}" cannot be read (${error})`)
      continue
    }
    const expected = placeholders(en[key])
    const used = placeholders(message)
    for (const placeholder of used) {
      if (!expected.has(placeholder)) {
        problems.push(`${file}: "${key}" uses ${placeholder}, which the message does not have`)
      }
    }
    for (const placeholder of expected) {
      if (!used.has(placeholder)) problems.push(`${file}: "${key}" lacks ${placeholder}`)
    }
    const forms = nbForms(message)
    if (nbForms(en[key]) === 1) {
      if (forms > 1) problems.push(`${file}: "${key}" has a "|", which separates plural forms`)
    } else if (![1, 2, nbCategories(code)].includes(forms)) {
      problems.push(
        `${file}: "${key}" has ${forms} forms: one, two or ${nbCategories(code)} are expected`
      )
    }
  }
}

// messages are used as t('a.b'), or built as t(`a.b.${x}`): look for the key, or
// for the longest prefix of it which ends with a dot
function sources(dir) {
  let text = ''
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) text += sources(path)
    else if (/\.(vue|ts)$/.test(entry.name) && !/\.spec\.ts$/.test(entry.name)) {
      text += readFileSync(path, 'utf-8')
    }
  }
  return text
}
const code = sources(join(root, 'src'))
for (const key of Object.keys(en)) {
  const parent = key.slice(0, key.lastIndexOf('.') + 1)
  // messages of Vuetify's own components, used by Vuetify
  if (key.startsWith('components.')) continue
  const used =
    code.includes(`'${key}'`) || (parent && (code.includes(`\`${parent}\${`) || false))
  if (!used) problems.push(`en.json: "${key}" is not used by the interface`)
}

if (problems.length) {
  console.error(problems.join('\n'))
  console.error(`\n${problems.length} problem(s) in translation files`)
  process.exit(1)
}
console.log(`Translation files are consistent (${Object.keys(en).length} messages)`)
