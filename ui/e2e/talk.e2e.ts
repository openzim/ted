import {
  chooseSetting,
  closeSettings,
  expect,
  listedTalks,
  open,
  openSettings,
  STABLE_TALK,
  test
} from './fixtures'
import type { Page } from '@playwright/test'

/** State of the video of the page, as the browser sees it */
async function video(page: Page) {
  return page.evaluate(() => {
    const element = document.querySelector('video')
    if (!element) return null
    return {
      currentTime: element.currentTime,
      duration: element.duration,
      paused: element.paused,
      readyState: element.readyState,
      tracks: element.textTracks.length,
      showing: Array.from(element.textTracks)
        .filter((track) => track.mode === 'showing')
        .map((track) => ({ language: track.language, cues: track.cues?.length ?? 0 }))
    }
  })
}

async function openStableTalk(page: Page) {
  await open(page, `/talks/${STABLE_TALK.slug}`)
  await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
}

test.describe('talk page', () => {
  test('presents the talk', async ({ page }) => {
    await openStableTalk(page)
    await expect(page).toHaveTitle(`${STABLE_TALK.title} · TED tests`)
    await expect(page.locator('.talk__meta')).toContainText(STABLE_TALK.speaker)
    await expect(page.locator('.talk__description')).not.toBeEmpty()
    await expect(page.locator('.talk__speaker-name')).toHaveText(STABLE_TALK.speaker)
    const photo = page.locator('.talk__speaker-photo')
    expect(await photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0)
    expect(await page.locator('.topic-pill').count()).toBeGreaterThanOrEqual(3)
    const overflows = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    )
    expect(overflows).toBe(false)
  })

  test('plays its video, and seeks in it', async ({ page }) => {
    await openStableTalk(page)
    // the browser knows the video before it is asked to play it
    await expect.poll(async () => (await video(page))?.readyState).toBeGreaterThanOrEqual(1)
    const before = await video(page)
    expect(before?.paused).toBe(true)
    expect(Math.abs((before?.duration ?? 0) - STABLE_TALK.duration)).toBeLessThan(5)

    // a real click on the play button of the player: browsers refuse to play
    // what the reader did not ask for
    await page.locator('video-skin media-play-button').first().click()
    await expect.poll(async () => (await video(page))?.currentTime).toBeGreaterThan(1)
    expect((await video(page))?.paused).toBe(false)

    // far ahead: only works if the reader serves parts of files
    await page.evaluate(() => {
      document.querySelector('video')!.currentTime = 600
    })
    await expect.poll(async () => (await video(page))?.currentTime).toBeGreaterThan(601)
  })

  test('shows the subtitles chosen in the settings, in lists fit for fingers', async ({ page }) => {
    await openStableTalk(page)
    const state = await video(page)
    expect(state?.tracks).toBeGreaterThanOrEqual(20)
    // none is shown to who reads in the language spoken
    expect(state?.showing).toEqual([])

    await openSettings(page)
    const field = page.getByRole('combobox', { name: 'Subtitles' })
    await field.click()
    // entries a finger can hit, once the list has finished opening
    const entry = page.getByRole('option').first()
    await expect.poll(async () => (await entry.boundingBox())?.height).toBeGreaterThanOrEqual(44)
    await field.pressSequentially('العر')
    await page.getByRole('option', { name: 'العربية' }).click()
    await closeSettings(page)
    await expect
      .poll(async () => (await video(page))?.showing.map((track) => track.language))
      .toEqual(['ar'])
    // the subtitles themselves are in the ZIM
    await expect.poll(async () => (await video(page))?.showing[0]?.cues).toBeGreaterThan(100)

    // the choice holds for other talks, and other visits
    await page.reload()
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await expect
      .poll(async () => (await video(page))?.showing.map((track) => track.language))
      .toEqual(['ar'])
  })

  test('is read in the language chosen in the settings, subtitles following', async ({ page }) => {
    await openStableTalk(page)
    await openSettings(page)
    await chooseSetting(page, 'Language of talks', 'Fran', 'Français')
    await closeSettings(page)
    await expect(page.locator('h1.talk__title')).not.toHaveText(STABLE_TALK.title)
    await expect(page.locator('h1.talk__title')).toHaveAttribute('lang', 'fr')
    await expect
      .poll(async () => (await video(page))?.showing.map((track) => track.language))
      .toEqual(['fr'])
    await expect(page.locator('.transcript__language')).toHaveText('Français')
  })

  test('has no menu of its own under the video', async ({ page }) => {
    await openStableTalk(page)
    await expect(page.locator('.talk__main .v-select, .talk__main .v-autocomplete')).toHaveCount(0)
  })

  test('offers its transcript, which plays the video from where asked', async ({ page }) => {
    await openStableTalk(page)
    await page.locator('details.transcript summary').click()
    await expect(page.locator('.transcript__paragraph').first()).toBeVisible()
    expect(await page.locator('.transcript__paragraph').count()).toBeGreaterThan(5)
    await expect(page.locator('.transcript__text')).toContainText('religion')

    const moment = page.locator('.transcript__time').nth(4)
    const [minutes, seconds] = ((await moment.textContent()) ?? '').trim().split(':').map(Number)
    const position = minutes * 60 + seconds
    expect(position).toBeGreaterThan(30)
    await moment.click()
    await expect.poll(async () => (await video(page))?.currentTime).toBeGreaterThan(position)
    expect((await video(page))?.currentTime).toBeLessThan(position + 30)
    expect((await video(page))?.paused).toBe(false)
  })

  test('has the video of every talk, whole', async ({ page }) => {
    await open(page)
    const talks = await listedTalks(page)
    expect(talks.length).toBeGreaterThanOrEqual(4)
    for (const talk of talks) {
      await open(page, `/talks/${talk.slug}`)
      await expect(page.locator('h1.talk__title')).toHaveText(talk.title)
      await expect
        .poll(async () => (await video(page))?.readyState, { message: talk.slug })
        .toBeGreaterThanOrEqual(1)
      // recent talks come from TED's streams, cut from their intro: all of the talk is there
      const duration = (await video(page))?.duration ?? 0
      expect(Math.abs(duration - talk.duration), talk.slug).toBeLessThan(15)
    }
  })

  test('suggests other talks', async ({ page }) => {
    await openStableTalk(page)
    const suggestion = page.locator('.suggestion').first()
    // suggestions are talks sharing a topic: there may be none left some day
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await page.waitForLoadState('networkidle')
    test.skip((await suggestion.count()) === 0, 'no talk shares a topic with this one anymore')
    await expect(suggestion).toBeVisible()
    const title = (await suggestion.locator('.suggestion__title').textContent())?.trim()
    await suggestion.click()
    await expect(page.locator('h1.talk__title')).toHaveText(title ?? '')
    // another talk, another video
    await expect.poll(async () => (await video(page))?.readyState).toBeGreaterThanOrEqual(1)
    expect(Math.abs(((await video(page))?.duration ?? 0) - STABLE_TALK.duration)).toBeGreaterThan(5)
  })

  test('leads to its topics', async ({ page }) => {
    await openStableTalk(page)
    await page.locator('.topic-pill', { hasText: 'Hinduism' }).click()
    await expect(page).toHaveURL(/#\/topics\/hinduism$/)
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toBeVisible()
  })

  test('does without subtitles when the talk has none', async ({ page }) => {
    await open(page)
    // TED has no transcript for one talk of the selection
    const slugs = (await listedTalks(page))
      .filter((talk) => talk.languages.length === 1)
      .map((talk) => talk.slug)
    test.skip(slugs.length === 0, 'no untranslated talk in the selection anymore')
    await open(page, `/talks/${slugs[0]}`)
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await expect.poll(async () => (await video(page))?.readyState).toBeGreaterThanOrEqual(1)
    expect((await video(page))?.tracks).toBe(0)
    await expect(page.locator('details.transcript')).toHaveCount(0)
  })

  test('says so when the talk is not in the ZIM', async ({ page, misbehaviour }) => {
    await open(page, '/talks/not_a_talk')
    await expect(page.locator('h1')).toHaveText('This talk could not be found')
    // the missing file is asked for, and reported: this is expected here
    expect(misbehaviour.failures).toHaveLength(1)
    expect(misbehaviour.failures[0]).toContain('talks/not_a_talk.json')
    // the browser and the page each log it, and nothing else
    expect(misbehaviour.errors.length).toBeLessThanOrEqual(2)
    for (const error of misbehaviour.errors) expect(error).toMatch(/404|not_a_talk|Failed to load/)
    misbehaviour.failures.length = 0
    misbehaviour.errors.length = 0
  })
})

test.describe('speaker page', () => {
  test('is reached from a talk, and lists the talks of the speaker', async ({ page }) => {
    await openStableTalk(page)
    await page.locator('.talk__speaker-name a', { hasText: STABLE_TALK.speaker }).click()
    await expect(page).toHaveURL(/#\/speakers\/[^/]+$/)
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await expect(page).toHaveTitle(`${STABLE_TALK.speaker} · TED tests`)
    const photo = page.locator('.speaker__photo')
    expect(await photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0)
    // their talks, and no other
    const theirs = (await listedTalks(page)).filter((talk) => talk.speaker === STABLE_TALK.speaker)
    await expect(page.locator('.talk-card')).toHaveCount(theirs.length)
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toBeVisible()
    // and back to the talk
    await page.locator('.talk-card').first().click()
    await expect(page.locator('h1.talk__title')).toBeVisible()
  })

  test('is scrolled where the reader was when they come back to it', async ({ page }) => {
    // a screen short enough for the page of a single talk to scroll
    await page.setViewportSize({ width: 390, height: 420 })
    await openStableTalk(page)
    await page.locator('.talk__speaker-name a').first().click()
    const card = page.locator('.talk-card').first()
    await card.scrollIntoViewIfNeeded()
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
    const scrolled = await page.evaluate(() => window.scrollY)
    expect(scrolled).toBeGreaterThan(0)
    await card.click()
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await page.goBack()
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(scrolled)
  })

  test('leaves the next page name itself', async ({ page }) => {
    await openStableTalk(page)
    await page.locator('.talk__speaker-name a').first().click()
    await expect(page).toHaveTitle(`${STABLE_TALK.speaker} · TED tests`)
    await page.getByRole('link', { name: 'Topics', exact: true }).click()
    await expect(page).toHaveTitle('Topics · TED tests')
    // the same from a talk
    await openStableTalk(page)
    await page.getByRole('link', { name: 'Topics', exact: true }).click()
    await expect(page).toHaveTitle('Topics · TED tests')
  })

  test('survives a reload, and leads back to all talks', async ({ page }) => {
    await openStableTalk(page)
    await page.locator('.talk__speaker-name a').first().click()
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await page.reload()
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await page.getByRole('link', { name: 'All talks' }).click()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page).toHaveTitle('TED tests')
  })

  test('says so when the speaker is not in the ZIM', async ({ page, misbehaviour }) => {
    await open(page, '/speakers/not_a_speaker')
    await expect(page.locator('h1')).toHaveText('This speaker could not be found')
    expect(misbehaviour.failures).toHaveLength(1)
    expect(misbehaviour.failures[0]).toContain('speakers/not_a_speaker.json')
    misbehaviour.failures.length = 0
    misbehaviour.errors.length = 0
  })

  test('is what the search of readers finds for the name of a speaker', async ({ page }) => {
    await openStableTalk(page)
    const href = await page.locator('.talk__speaker-name a').first().getAttribute('href')
    const slug = href?.split('/speakers/')[1] ?? ''
    await page.goto(`index/speaker-${slug}`)
    await expect(page.locator('h1')).toHaveText(STABLE_TALK.speaker)
    await expect(page).toHaveURL(new RegExp(`index\\.html#/speakers/${slug}$`))
  })
})

test('what the search of readers finds leads to the talk', async ({ page }) => {
  // readers open the entries of their own search index as pages
  await page.goto(`index/${STABLE_TALK.slug}`)
  await expect(page.locator('h1.talk__title')).toHaveText(STABLE_TALK.title)
  await expect(page).toHaveURL(new RegExp(`index\\.html#/talks/${STABLE_TALK.slug}$`))
})
