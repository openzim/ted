import { test as base, expect, type Page } from '@playwright/test'

/**
 * A talk of the reference selection which is not expected to ever go away, with
 * subtitles in about thirty languages (see scraper/tests-integration).
 */
export const STABLE_TALK = {
  slug: 'kwame_anthony_appiah_is_religion_good_or_bad_this_is_a_trick_question',
  title: 'Is religion good or bad? (This is a trick question)',
  speaker: 'Kwame Anthony Appiah',
  /** seconds, give or take */
  duration: 867
}

/** What a page did wrong while a test was looking elsewhere */
export interface Misbehaviour {
  /** errors logged or thrown by the page */
  errors: string[]
  /** requests which failed, or were answered with an error */
  failures: string[]
  /** requests sent out of the ZIM: there is no network where ZIMs are read */
  outside: string[]
}

export const test = base.extend<{ misbehaviour: Misbehaviour }>({
  // auto: every test fails if its page misbehaves, without having to ask
  misbehaviour: [
    async ({ page, baseURL }, use) => {
      const misbehaviour: Misbehaviour = { errors: [], failures: [], outside: [] }
      page.on('console', (message) => {
        if (message.type() === 'error') misbehaviour.errors.push(message.text())
      })
      page.on('pageerror', (error) => misbehaviour.errors.push(String(error)))
      page.on('request', (request) => {
        const url = request.url()
        if (
          !url.startsWith(baseURL ?? '') &&
          !url.startsWith('data:') &&
          !url.startsWith('blob:')
        ) {
          misbehaviour.outside.push(url)
        }
      })
      page.on('requestfailed', (request) => {
        // a browser gives up on the rest of a video when the reader seeks or leaves
        const aborted = request.failure()?.errorText === 'net::ERR_ABORTED'
        if (!aborted) misbehaviour.failures.push(`${request.failure()?.errorText} ${request.url()}`)
      })
      page.on('response', (response) => {
        if (response.status() >= 400) {
          misbehaviour.failures.push(`${response.status()} ${response.url()}`)
        }
      })
      await use(misbehaviour)
      expect(misbehaviour, 'the page misbehaved').toEqual({ errors: [], failures: [], outside: [] })
    },
    { auto: true }
  ]
})

export { expect }

/** Opens a page of the interface, given its route (e.g. "/topics") */
export async function open(page: Page, route = '/') {
  await page.goto(`index.html#${route}`)
}

/** What the ZIM says of a talk in its lists, as far as tests go */
export interface ListedTalk {
  slug: string
  title: string
  speaker: string
  duration: number
  publishedAt: string
  views: number | null
  languages: string[]
  topics: string[]
}

/** The talks of the ZIM under test, most recent first, read from its own files */
export async function listedTalks(page: Page): Promise<ListedTalk[]> {
  return page.evaluate(async () => {
    const read = async (path: string) => (await fetch(path)).json()
    const { talksCount, pageSize } = await read('./config.json')
    const talks = []
    for (let index = 0; index * pageSize < talksCount; index++) {
      talks.push(...(await read(`./lists/all/newest/${index}.json`)).talks)
    }
    return talks
  })
}

/**
 * The talks listed to who has not chosen a language: those available in the
 * language of the browser, which is English in these tests
 */
export async function talksInEnglish(page: Page): Promise<ListedTalk[]> {
  return (await listedTalks(page)).filter((talk) => talk.languages.includes('en'))
}

export async function cardTitles(page: Page): Promise<string[]> {
  return page.locator('.talk-card__title').allTextContents()
}

/** Opens the settings, and gives the field of a setting by its name */
export async function openSettings(page: Page) {
  await page.getByRole('button', { name: 'Settings' }).click()
  await expect(page.getByRole('dialog', { name: 'Settings' })).toBeVisible()
}

export async function closeSettings(page: Page) {
  await page.getByRole('button', { name: 'Close' }).click()
  await expect(page.getByRole('dialog')).toBeHidden()
}

/** Chooses an entry of a list of the settings, typing its first letters to find it */
export async function chooseSetting(page: Page, setting: string, typed: string, entry: string) {
  const field = page.getByRole('combobox', { name: setting })
  await field.click()
  await field.pressSequentially(typed)
  await page.getByRole('option', { name: entry }).click()
}
