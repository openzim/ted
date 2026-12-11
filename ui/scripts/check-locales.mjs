// Checks the translation files of the interface (../locales/*.json):
// - en.json (the reference) and qqq.json (its documentation) have the same messages
// - other languages only translate messages which exist, with the same
//   placeholders, and with at least the forms of a message which has several
// - every message of en.json is used by the interface
// Exits with 1, after listing what is wrong.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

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

const en = load('en.json')
const qqq = load('qqq.json')

for (const key of Object.keys(en)) {
  if (!(key in qqq)) problems.push(`qqq.json: "${key}" is not documented`)
  if (typeof en[key] !== 'string' || !en[key].trim()) problems.push(`en.json: "${key}" is empty`)
}
for (const key of Object.keys(qqq)) {
  if (!(key in en)) problems.push(`qqq.json: "${key}" documents a message which does not exist`)
}

for (const file of readdirSync(localesDir).sort()) {
  if (!file.endsWith('.json') || file === 'en.json' || file === 'qqq.json') continue
  const messages = load(file)
  for (const [key, message] of Object.entries(messages)) {
    if (!(key in en)) {
      problems.push(`${file}: "${key}" translates a message which does not exist`)
      continue
    }
    if (typeof message !== 'string') {
      problems.push(`${file}: "${key}" is not a text`)
      continue
    }
    const expected = placeholders(en[key])
    for (const placeholder of placeholders(message)) {
      if (!expected.has(placeholder)) {
        problems.push(`${file}: "${key}" uses ${placeholder}, which the message does not have`)
      }
    }
    // a message with a form for "none" keeps one, whatever the language
    if (nbForms(en[key]) > 2 && nbForms(message) < 2) {
      problems.push(`${file}: "${key}" needs several forms, separated by "|"`)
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
