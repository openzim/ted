import { expect, type Page } from '@playwright/test'
import { STABLE_TALK, test } from './fixtures'

/**
 * Plain pages: what readers have where the interface cannot run, and what
 * their search finds.
 */
const PLAIN_LIST = 'plain/all/0.html'
const PLAIN_TALK = `plain/talks/${STABLE_TALK.slug}.html`

async function speakerSlug(page: Page): Promise<string> {
  const href = await page.locator('.speaker a').first().getAttribute('href')
  return href?.match(/speakers\/(.+)\.html/)?.[1] ?? ''
}

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false })

  test('the ZIM opens on a plain list of all talks', async ({ page }) => {
    await page.goto('index.html')
    await expect(page).toHaveURL(new RegExp(`${PLAIN_LIST}$`))
    await expect(page.locator('.talks li').first()).toBeVisible()
    await page.locator(`a[href$="${STABLE_TALK.slug}.html"]`).click()
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.title)
    // nothing there leads to an interface which would not run
    await expect(page.locator('a.full')).toBeHidden()
  })

  test('a talk is played by the browser alone, and can be downloaded', async ({ page }) => {
    await page.goto(PLAIN_TALK)
    const video = page.locator('video')
    await expect(video).toHaveJSProperty('controls', true)
    expect(
      await video.evaluate((media: HTMLVideoElement) => media.textTracks.length)
    ).toBeGreaterThan(20)
    // played the way a reader does: by a click on the video
    await video.click()
    await expect
      .poll(() => video.evaluate((media: HTMLVideoElement) => media.currentTime), {
        timeout: 20_000
      })
      .toBeGreaterThan(1)
    await video.evaluate((media: HTMLVideoElement) => media.pause())

    const download = page.locator('a.download')
    await expect(download).toHaveAttribute('download', `${STABLE_TALK.slug}.webm`)
    const response = await page.request.head(
      new URL((await download.getAttribute('href')) ?? '', page.url()).href
    )
    expect(response.status()).toBe(200)
    expect(response.headers()['content-type']).toContain('video/webm')
  })

  test('the speaker of a talk has a plain page with their talks', async ({ page }) => {
    await page.goto(PLAIN_TALK)
    await page.locator('.speaker a').first().click()
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await expect(page.locator(`a[href$="${STABLE_TALK.slug}.html"]`)).toBeVisible()
  })
})

test.describe('where the interface runs', () => {
  test('what the search of readers finds leads to the talk in the interface', async ({ page }) => {
    // readers open what their search finds as a page: the plain page of the talk
    await page.goto(PLAIN_TALK)
    await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
    await expect(page).toHaveURL(new RegExp(`index\\.html#/talks/${STABLE_TALK.slug}$`))
    // the skin of the player is up: the controls of the browser are not shown under it
    await expect(page.locator('video')).toHaveJSProperty('controls', false)
  })

  test('what the search of readers finds for a speaker leads to their page', async ({
    page,
    browser,
    baseURL
  }) => {
    // their slug is read where no script forwards
    const context = await browser.newContext({ javaScriptEnabled: false, baseURL })
    const plain = await context.newPage()
    await plain.goto(PLAIN_TALK)
    const slug = await speakerSlug(plain)
    await context.close()
    expect(slug).not.toBe('')

    await page.goto(`plain/speakers/${slug}.html`)
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await expect(page).toHaveURL(new RegExp(`index\\.html#/speakers/${slug}$`))
  })

  test('plain pages leave no trace in history', async ({ page }) => {
    await page.goto('index.html#/topics')
    await expect(page.locator('h1')).toBeVisible()
    await page.goto(PLAIN_TALK)
    await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
    await page.goBack()
    await expect(page).toHaveURL(/index\.html#\/topics$/)
  })

  test('every page of the interface leads to its plain version, which stays', async ({ page }) => {
    // the way out of an interface which starts but misbehaves in a reader
    await page.goto(`index.html#/talks/${STABLE_TALK.slug}`)
    await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
    await page.locator('.app__footer a').click()
    await expect(page).toHaveURL(new RegExp(`${PLAIN_TALK}#plain$`))
    await expect(page.locator('video')).toHaveJSProperty('controls', true)
    await page.getByRole('link', { name: 'Full version' }).click()
    await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)

    await page.goto('index.html#/topics')
    await expect(page.locator('.app__footer a')).toHaveAttribute('href', `./${PLAIN_LIST}#plain`)
  })

  test('the interface does not show its way out when it starts', async ({ page }) => {
    await page.goto('index.html')
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page.locator('#fallback')).toHaveCount(0)
  })
})

test.describe('where the interface does not start', () => {
  test('readers are offered the plain page of what they asked for', async ({
    page,
    misbehaviour
  }) => {
    // scripts run, but the interface cannot be fetched
    await page.route(/assets\/index-.*\.js/, (route) => route.abort())
    await page.goto(`index.html#/talks/${STABLE_TALK.slug}`)
    const link = page.getByRole('link', { name: 'Use the plain version' })
    await expect(link).toBeVisible()
    await link.click()
    // the plain page stays, although scripts run
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.title)
    await expect(page).toHaveURL(new RegExp(`${PLAIN_TALK}#plain$`))
    await expect(page.locator('video')).toHaveJSProperty('controls', true)

    // and so do the pages it leads to, and what the search of the reader finds
    await page.locator('header a.home').click()
    await expect(page).toHaveURL(new RegExp(`${PLAIN_LIST}#plain$`))
    await expect(page.locator('.talks li').first()).toBeVisible()
    await page.goto(PLAIN_TALK)
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.title)
    await expect(page).toHaveURL(new RegExp(`${PLAIN_TALK}$`))

    // the way back to the interface is offered, for when it was only slow
    await page.unroute(/assets\/index-.*\.js/)
    await page.getByRole('link', { name: 'Full version' }).click()
    await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
    await page.goto(PLAIN_TALK)
    await expect(page).toHaveURL(new RegExp(`index\\.html#/talks/${STABLE_TALK.slug}$`))

    // what was provoked
    misbehaviour.failures.length = 0
    misbehaviour.errors.length = 0
  })

  test('readers always have a way to all talks', async ({ page, misbehaviour }) => {
    await page.route(/assets\/index-.*\.js/, (route) => route.abort())
    // what was asked for may not be in the ZIM
    await page.goto('index.html#/talks/not_a_talk')
    await expect(page.getByRole('link', { name: 'Use the plain version' })).toBeVisible()
    await page.getByRole('link', { name: 'All talks, plain version' }).click()
    await expect(page).toHaveURL(new RegExp(`${PLAIN_LIST}#plain$`))
    await expect(page.locator('.talks li').first()).toBeVisible()

    // nothing in particular was asked for: one link is enough
    await page.goto('index.html#/topics')
    await expect(page.getByRole('link', { name: 'Use the plain version' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'All talks, plain version' })).toBeHidden()
    misbehaviour.failures.length = 0
    misbehaviour.errors.length = 0
  })

  test('browsers taking the legacy build are not told that it fails', async ({
    page,
    misbehaviour
  }) => {
    // What a browser knowing modules but not recent JavaScript does: it fails
    // the test of modernity and chokes on the modern build, then loads the
    // legacy one. Both errors are expected, and the interface starts.
    await page.route(/index\.html$/, async (route) => {
      const response = await route.fetch()
      const html = (await response.text()).replace(
        'window.__vite_is_modern_browser=true',
        'throw Error("not a modern browser")'
      )
      expect(html).toContain('not a modern browser')
      await route.fulfill({ response, body: html })
    })
    await page.route(/assets\/index-(?!legacy).*\.js/, (route) =>
      route.fulfill({ contentType: 'text/javascript', body: 'this is (not JavaScript' })
    )
    await page.route(/assets\/index-legacy-.*\.js/, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2000))
      await route.continue()
    })
    await page.goto('index.html', { waitUntil: 'commit' })
    await page.waitForTimeout(1500)
    await expect(page.locator('#fallback')).toBeHidden()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page.locator('#fallback')).toHaveCount(0)
    expect(misbehaviour.errors.length).toBeGreaterThan(0)
    misbehaviour.errors.length = 0
  })

  test('readers are told when the content cannot be read', async ({ page, misbehaviour }) => {
    await page.route(/config\.json/, (route) => route.abort())
    await page.goto('index.html')
    await expect(page.getByRole('link', { name: 'Use the plain version' })).toBeVisible()
    misbehaviour.failures.length = 0
    misbehaviour.errors.length = 0
  })

  test('nothing is offered while the interface is only starting', async ({ page }) => {
    await page.route(/config\.json/, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2500))
      await route.continue()
    })
    await page.goto('index.html', { waitUntil: 'commit' })
    await page.waitForTimeout(1500)
    await expect(page.locator('#fallback')).toBeHidden()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page.locator('#fallback')).toHaveCount(0)
  })
})
