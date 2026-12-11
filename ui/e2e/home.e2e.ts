import { cardTitles, expect, open, STABLE_TALK, test } from './fixtures'

test.describe('home page', () => {
  test('presents the ZIM and lists its talks', async ({ page }) => {
    await open(page)
    await expect(page.locator('h1')).toHaveText('TED tests')
    await expect(page).toHaveTitle('TED tests')
    // the selection holds five talks, one may come and go
    expect((await cardTitles(page)).length).toBeGreaterThanOrEqual(4)
    await expect(page.locator('.talk-listing__count')).toContainText('talks')
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toBeVisible()
    // pictures of talks are in the ZIM
    const picture = page.locator('.talk-card img').first()
    await expect(picture).toBeVisible()
    expect(await picture.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0)
  })

  test('fits the screen', async ({ page }) => {
    await open(page)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const overflows = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    )
    expect(overflows).toBe(false)
  })

  test('searches talks, and keeps the search in the address', async ({ page }) => {
    await open(page)
    await page.getByRole('searchbox').fill('religion')
    await expect(page.locator('.talk-card')).toHaveCount(1)
    await expect(page).toHaveURL(/q=religion/)
    expect(await cardTitles(page)).toEqual([STABLE_TALK.title])

    // the address alone brings the list back
    await page.reload()
    await expect(page.locator('.talk-card')).toHaveCount(1)
    await expect(page.getByRole('searchbox')).toHaveValue('religion')
  })

  test('says so when nothing matches, and starts again', async ({ page }) => {
    await open(page, '/?q=nothing+like+this+anywhere')
    await expect(page.locator('.talk-listing__empty')).toBeVisible()
    await page.locator('.talk-listing__empty button').click()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page).not.toHaveURL(/q=/)
  })

  test('sorts talks', async ({ page }) => {
    await open(page, '/?sort=title')
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const titles = await cardTitles(page)
    const sorted = [...titles].sort((a, b) =>
      a.localeCompare(b, undefined, { sensitivity: 'base' })
    )
    expect(titles).toEqual(sorted)
  })

  test('lists talks of a language with their title in that language', async ({ page }) => {
    await open(page, '/?lang=fr')
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const titles = await cardTitles(page)
    expect(titles.length).toBeGreaterThanOrEqual(1)
    // the stable talk is translated to French, and shown so
    expect(titles).not.toContain(STABLE_TALK.title)
    expect(titles.join(' ')).toMatch(/religion/i)
  })

  test('comes back from a talk to the list as it was', async ({ page }) => {
    await open(page, '/?sort=oldest')
    await page.locator('.talk-card').first().click()
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await page.goBack()
    await expect(page).toHaveURL(/sort=oldest/)
    await expect(page.locator('.talk-card').first()).toBeVisible()
  })
})

test.describe('topics', () => {
  test('are offered on the home page, and lead to their talks', async ({ page }) => {
    await open(page)
    await page.locator('.topic-pill', { hasText: 'Drawing' }).click()
    await expect(page).toHaveURL(/#\/topics\/drawing$/)
    await expect(page.locator('h1')).toHaveText('Drawing')
    expect((await cardTitles(page)).length).toBeGreaterThanOrEqual(1)
  })

  test('are all listed, and can be searched', async ({ page }) => {
    await open(page, '/topics')
    await expect(page.locator('h1')).toHaveText('Topics')
    expect(await page.locator('.topic-pill').count()).toBeGreaterThanOrEqual(10)
    await page.getByRole('searchbox').fill('hindu')
    await expect(page.locator('.topic-pill')).toHaveCount(1)
    await page.locator('.topic-pill').click()
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toBeVisible()
  })

  test('survive a reload, even with a plus sign in their address', async ({ page }) => {
    await open(page, '/topics')
    const pill = page.locator('.topic-pill[href*="+"]').first()
    test.skip((await pill.count()) === 0, 'no topic with a plus sign in this selection')
    await pill.click()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const heading = await page.locator('h1').textContent()
    await page.reload()
    await expect(page.locator('h1')).toHaveText(heading ?? '')
    await expect(page.locator('.talk-card').first()).toBeVisible()
  })

  test('say so when they are not in the ZIM', async ({ page }) => {
    await open(page, '/topics/not-a-topic')
    await expect(page.locator('h1')).toHaveText('This topic could not be found')
  })
})

test('an unknown page says so', async ({ page }) => {
  await open(page, '/nowhere')
  await expect(page.locator('h1')).toHaveText('Page not found')
})
