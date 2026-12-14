import {
  cardTitles,
  chooseSetting,
  closeSettings,
  expect,
  listedTalks,
  open,
  openSettings,
  STABLE_TALK,
  talksInEnglish,
  test
} from './fixtures'

test.describe('home page', () => {
  test('presents the ZIM and lists its talks', async ({ page }) => {
    await open(page)
    await expect(page.locator('h1')).toHaveText('TED tests')
    // said once: the top bar only has the logo
    await expect(page.locator('.app-header__home')).toHaveText('TED')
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

  test('is dark for who reads in the dark, without being asked', async ({ page }) => {
    const background = () =>
      page.evaluate(
        () => getComputedStyle(document.querySelector('.v-application')!).backgroundColor
      )
    await page.emulateMedia({ colorScheme: 'dark' })
    await open(page)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    expect(await background()).toBe('rgb(18, 18, 18)')
    const title = page.locator('.talk-card__title').first()
    // light text, however the browser writes that colour
    expect(await title.evaluate((element) => getComputedStyle(element).color)).toMatch(
      /241, 241, 241|0\.945/
    )
    // and follows the system when it changes
    await page.emulateMedia({ colorScheme: 'light' })
    await expect.poll(background).toBe('rgb(246, 246, 246)')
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
    // words of its title and of its speaker, which no other talk can have all of
    const search = 'religion trick appiah'
    await page.getByRole('searchbox').fill(search)
    await expect(page.locator('.talk-card')).toHaveCount(1)
    await expect(page).toHaveURL(/q=religion/)
    expect(await cardTitles(page)).toEqual([STABLE_TALK.title])

    // the address alone brings the list back
    await page.reload()
    await expect(page.locator('.talk-card')).toHaveCount(1)
    await expect(page.getByRole('searchbox')).toHaveValue(search)
  })

  test('says so when nothing matches, and starts again', async ({ page }) => {
    await open(page, '/?q=nothing+like+this+anywhere')
    await expect(page.locator('.talk-listing__empty')).toBeVisible()
    await page.locator('.talk-listing__empty button').click()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await expect(page).not.toHaveURL(/q=/)
  })

  test('shows its first talks from one small file', async ({ page }) => {
    const fetched: string[] = []
    page.on('request', (request) => {
      if (request.url().endsWith('.json')) fetched.push(request.url().split('/content/')[1])
    })
    await open(page)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await page.waitForLoadState('networkidle')
    const lists = fetched.filter((url) => url.includes('/lists/'))
    expect(lists).toHaveLength(1)
    expect(lists[0]).toMatch(/lists\/all\/newest\/0\.json$/)
  })

  test('sorts talks', async ({ page }) => {
    await open(page)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const talks = await talksInEnglish(page)
    // most recent first unless asked otherwise
    expect(await cardTitles(page)).toEqual(talks.map((talk) => talk.title))

    await open(page, '/?sort=oldest')
    await expect(page.locator('.talk-card__title').first()).toHaveText(
      talks[talks.length - 1].title
    )
    expect(await cardTitles(page)).toEqual(talks.map((talk) => talk.title).reverse())

    await open(page, '/?sort=popular')
    const mostViewed = [...talks].sort((a, b) => (b.views ?? -1) - (a.views ?? -1))[0]
    await expect(page.locator('.talk-card__title').first()).toHaveText(mostViewed.title)
    const views = (await cardTitles(page)).map(
      (title) => talks.find((talk) => talk.title === title)?.views ?? -1
    )
    expect(views).toEqual([...views].sort((a, b) => b - a))
    expect(views).toHaveLength(talks.length)
  })

  test('filters talks on their duration', async ({ page }) => {
    await open(page)
    const talks = await talksInEnglish(page)
    const ranges: [string, number, number][] = [
      ['0-6', 0, 6],
      ['6-12', 6, 12],
      ['12-18', 12, 18],
      ['18%2B', 18, Infinity]
    ]
    for (const [range, from, to] of ranges) {
      const expected = talks
        .filter((talk) => talk.duration / 60 >= from && talk.duration / 60 < to)
        .map((talk) => talk.title)
      await open(page, `/?duration=${range}`)
      if (expected.length) {
        await expect(page.locator('.talk-card__title').first()).toHaveText(expected[0])
        expect(await cardTitles(page)).toEqual(expected)
      } else {
        await expect(page.locator('.talk-listing__empty')).toBeVisible()
      }
    }
  })

  test('lists the talks of the language chosen in the settings, titled in it', async ({ page }) => {
    // all talks at first, whatever the language of the reader
    await open(page)
    await openSettings(page)
    await chooseSetting(page, 'Language of talks', 'All', 'All languages')
    await closeSettings(page)
    await expect(page.locator('.talk-listing__language')).toHaveCount(0)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    const all = (await cardTitles(page)).length
    await openSettings(page)
    await chooseSetting(page, 'Language of talks', 'Fran', 'Français')
    await closeSettings(page)
    // the stable talk is translated to French, and shown so
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toHaveCount(0)
    const titles = await cardTitles(page)
    // those talks, and no other
    const inFrench = (await listedTalks(page)).filter((talk) => talk.languages.includes('fr'))
    expect(inFrench.length).toBeGreaterThanOrEqual(1)
    expect(titles).toHaveLength(inFrench.length)
    expect(all).toBe((await listedTalks(page)).length)
    expect(titles.join(' ')).toMatch(/religion/i)
    // the reader is told what is listed, and what is left out
    const others = all - inFrench.length
    await expect(page.locator('.talk-listing__language')).toHaveText(
      others
        ? `Talks available in Français · ${others} more in other languages`
        : 'Talks available in Français'
    )

    // the choice is kept for the next visit
    await page.reload()
    await expect(page.locator('.talk-listing__language')).toBeVisible()
    expect(await cardTitles(page)).toEqual(titles)

    // the reminder leads back to the settings
    await page.locator('.talk-listing__language').click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await chooseSetting(page, 'Language of talks', 'All', 'All languages')
    await closeSettings(page)
    await expect(page.locator('.talk-card')).toHaveCount(all)
  })

  test('comes back from a talk to the list as it was', async ({ page }) => {
    await open(page, '/?sort=oldest')
    // from the last talk, down the page
    const last = page.locator('.talk-card').last()
    await last.scrollIntoViewIfNeeded()
    const scrolled = await page.evaluate(() => window.scrollY)
    expect(scrolled).toBeGreaterThan(0)
    await last.click()
    await expect(page.locator('h1.talk__title')).toBeVisible()
    await page.goBack()
    await expect(page).toHaveURL(/sort=oldest/)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    // scrolled where the reader was
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(scrolled)
  })
})

test.describe('topics', () => {
  test('are offered on the home page, and lead to their talks', async ({ page }) => {
    await open(page)
    // whichever topic comes first: which ones are offered depends on the talks of the day
    const pill = page.locator('.topic-pill').first()
    const name = ((await pill.textContent()) ?? '').trim()
    const slug = (await pill.getAttribute('href'))?.split('/topics/')[1] ?? ''
    await pill.click()
    await expect(page.locator('h1')).toHaveText(name)
    await expect(page.locator('.talk-card').first()).toBeVisible()
    // its talks, and no other
    const talks = await talksInEnglish(page)
    const expected = talks.filter((talk) => talk.topics.includes(decodeURIComponent(slug)))
    expect(await cardTitles(page)).toEqual(expected.map((talk) => talk.title))
  })

  test('are all listed, and can be searched', async ({ page }) => {
    await open(page, '/topics')
    await expect(page.locator('h1')).toHaveText('Topics')
    // a way back to all talks, as pages of topics have one to all topics
    await page.getByRole('link', { name: 'All talks' }).click()
    await expect(page.locator('.talk-card').first()).toBeVisible()
    await page.goBack()
    expect(await page.locator('.topic-pill').count()).toBeGreaterThanOrEqual(10)
    await page.getByRole('searchbox').fill('hinduism')
    await expect(page.locator('.topic-pill')).toHaveCount(1)
    await page.locator('.topic-pill').click()
    await expect(page.locator('.talk-card__title', { hasText: STABLE_TALK.title })).toBeVisible()
  })

  test('follow the language talks are listed in', async ({ page }) => {
    await open(page, '/topics')
    // the language with the fewest talks: the one most likely to leave topics out
    const { language, counts, slugs } = await page.evaluate(async () => {
      const read = async (path: string) => (await fetch(path)).json()
      const { languages } = await read('./config.json')
      const language: string = languages[languages.length - 1].code
      const counts: Record<string, number> = (await read(`./topics/${language}.json`)).counts
      const topics: { slug: string }[] = (await read('./topics.json')).topics
      return { language, counts, slugs: topics.map((topic) => topic.slug) }
    })
    await page.evaluate(
      (talkLanguage) =>
        window.localStorage.setItem('ted2zim-ui-settings', JSON.stringify({ talkLanguage })),
      language
    )
    await page.reload()
    // only the topics having talks in that language, with how many
    const listed = Object.keys(counts)
    await expect(page.locator('.topic-pill')).toHaveCount(listed.length)
    const others = slugs.filter((slug) => !counts[slug])
    if (others.length) {
      await expect(page.locator('.topics__others')).toContainText(
        others.length === 1 ? '1 more topic has' : `${others.length} more topics have`
      )
    } else {
      await expect(page.locator('.topics__others')).toHaveCount(0)
    }
    const pill = page.locator('.topic-pill').first()
    const slug = decodeURIComponent((await pill.getAttribute('href'))?.split('/topics/')[1] ?? '')
    await expect(pill.locator('.topic-pill__count')).toHaveText(String(counts[slug]))
    // which is what their page lists
    await pill.click()
    await expect(page.locator('.talk-card')).toHaveCount(counts[slug])
    await expect(page.locator('.talk-listing__count')).toHaveText(
      counts[slug] === 1 ? '1 talk' : `${counts[slug]} talks`
    )
    // a topic of other languages says so, rather than looking empty
    test.skip(!others.length, 'all topics have talks in every language of this selection')
    await open(page, `/topics/${others[0]}`)
    await expect(page.locator('.talk-listing__empty')).toContainText('in other languages')
    await page.getByRole('button', { name: 'Change language' }).click()
    await expect(page.getByRole('dialog', { name: 'Settings' })).toBeVisible()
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
