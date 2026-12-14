import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TalkView from './TalkView.vue'
import { makeRouter, makeStore, makeTalk, serveZim } from '@/testing/fixtures'
import type { Settings } from '@/stores/main'
import { installFakeTextTracks } from '@/testing/textTracks'
import type { TalkDetail, TalkPreview } from '@/types/zim'

// jsdom plays nothing: stand for a browser which plays the video by itself
vi.mock('@/utils/media', () => ({ canPlayNatively: vi.fn(() => true) }))
installFakeTextTracks()

const talk: TalkDetail = {
  id: '42',
  slug: 'jane_doe_a_talk',
  speaker: 'Jane Doe',
  speakers: [
    {
      slug: 'jane_doe',
      name: 'Jane Doe',
      description: 'Scientist',
      bio: 'Jane Doe studies things.',
      photoPath: 'speakers/jane_doe.webp'
    }
  ],
  duration: 243,
  recordedOn: '2020-02-03',
  publishedAt: '2020-05-04',
  event: 'TED2020',
  views: 1234567,
  audioLanguage: 'en',
  defaultLanguage: 'en',
  translations: {
    en: { title: 'A talk', description: 'About things' },
    fr: { title: 'Un exposé', description: 'À propos de choses' }
  },
  topics: [
    { slug: 'science', name: 'science' },
    { slug: 'global+issues', name: 'global issues' }
  ],
  subtitles: [
    { code: 'en', name: 'English', rtl: false, path: 'videos/42/subs/en.vtt' },
    { code: 'fr', name: 'Français', rtl: false, path: 'videos/42/subs/fr.vtt' },
    { code: 'ar', name: 'العربية', rtl: true, path: 'videos/42/subs/ar.vtt' }
  ],
  suggested: [],
  videoPath: 'videos/42/video.webm',
  thumbnailPath: 'videos/42/thumbnail.webp'
}

// what the ZIM suggests after the talk: TED's pick, then a talk on the same topic
const suggested: TalkPreview[] = [
  makeTalk('2', { slug: 'picked_by_ted', title: 'Picked by TED', topics: ['cooking'] }),
  makeTalk('1', {
    slug: 'same_topic',
    title: 'Same topic',
    topics: ['science'],
    languages: ['en', 'fr']
  })
]
talk.suggested = suggested

async function mountView(
  fetchTalk: (slug: string) => Promise<TalkDetail> = async () => talk,
  settings: Partial<Settings> = {}
) {
  const zim = serveZim(suggested, {
    titles: { fr: { '1': 'Même sujet' } },
    config: { title: 'TED tests' }
  })
  zim.files.set(
    './videos/42/subs/fr.vtt',
    'WEBVTT\n\n00:00:04.000 --> 00:00:06.000\nBonjour à tous.\n\n00:01:10.000 --> 00:01:12.000\nMerci.\n'
  )
  const { pinia, store } = makeStore({ config: zim.config, topics: zim.topics, settings })
  store.fetchTalk = fetchTalk
  const router = makeRouter()
  router.push('/talks/jane_doe_a_talk')
  await router.isReady()
  const wrapper = mount(TalkView, {
    props: { slug: 'jane_doe_a_talk' },
    global: { plugins: [pinia, router] },
    attachTo: document.body
  })
  await flushPromises()
  return { wrapper, store, zim }
}

describe('TalkView', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.restoreAllMocks()
  })

  it('plays the video of the talk, with its subtitles', async () => {
    const { wrapper } = await mountView()
    const video = wrapper.find('video')
    expect(video.attributes('src')).toBe('./videos/42/video.webm')
    expect(video.attributes('poster')).toBe('./videos/42/thumbnail.webp')
    const tracks = video.findAll('track')
    expect(tracks.map((track) => track.attributes('srclang'))).toEqual(['en', 'fr', 'ar'])
  })

  it('presents the talk', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.find('h1').text()).toBe('A talk')
    expect(wrapper.find('.talk__description').text()).toBe('About things')
    const meta = wrapper.findAll('.talk__meta li').map((item) => item.text())
    expect(meta).toEqual(['1.2M views', 'Jane Doe', 'TED2020', 'May 2020'])
  })

  it('presents its speaker', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.text()).toContain('About the speaker')
    expect(wrapper.text()).toContain('Scientist')
    expect(wrapper.text()).toContain('Jane Doe studies things.')
    expect(wrapper.find('.talk__speaker-photo').attributes('src')).toBe('./speakers/jane_doe.webp')
    // their name leads to the page of their talks
    expect(wrapper.find('.talk__speaker-name a').attributes('href')).toBe('/speakers/jane_doe')
  })

  it('names a speaker who has no page without a link', async () => {
    const { wrapper } = await mountView(async () => ({
      ...talk,
      speakers: [{ ...talk.speakers[0], slug: '' }]
    }))
    expect(wrapper.find('.talk__speaker-name').text()).toBe('Jane Doe')
    expect(wrapper.find('.talk__speaker-name a').exists()).toBe(false)
  })

  it('links to its topics', async () => {
    const { wrapper } = await mountView()
    const pills = wrapper.findAll('.topic-pill')
    expect(pills.map((pill) => pill.text())).toEqual(['Science', 'Global issues'])
    expect(pills[1].attributes('href')).toBe('/topics/global+issues')
  })

  it('suggests what the ZIM says to watch next', async () => {
    const { wrapper } = await mountView()
    const titles = wrapper.findAll('.suggestion__title').map((title) => title.text())
    expect(titles).toEqual(['Picked by TED', 'Same topic'])
    expect(wrapper.find('.suggestion').attributes('href')).toBe('/talks/picked_by_ted')
  })

  it('names the page after the talk, for the history of readers', async () => {
    const { wrapper } = await mountView()
    expect(document.title).toBe('A talk · TED tests')
    // leaving, the next page names itself: the title it set is not undone here
    document.title = 'Topics · TED tests'
    wrapper.unmount()
    expect(document.title).toBe('Topics · TED tests')
  })

  it('tells the language of what comes from TED', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.find('h1').attributes('lang')).toBe('en')
    expect(wrapper.find('h1').attributes('dir')).toBe('auto')
    expect(wrapper.find('.talk__description').attributes('lang')).toBe('en')
  })

  it('is read in the language the reader lists talks in, suggestions too', async () => {
    const { wrapper, zim } = await mountView(undefined, { talkLanguage: 'fr' })
    expect(wrapper.find('h1').text()).toBe('Un exposé')
    expect(wrapper.find('h1').attributes('lang')).toBe('fr')
    // suggestions follow, as far as they are translated
    const titles = wrapper.findAll('.suggestion__title')
    expect(titles.map((title) => title.text())).toEqual(['Picked by TED', 'Même sujet'])
    expect(titles.map((title) => title.attributes('lang'))).toEqual([undefined, 'fr'])
    // only the titles of the talks suggested were fetched
    expect(zim.fetched('titles/')).toEqual(['titles/fr/0'])
  })

  it('is read in its default language when it is not available in the one of the reader', async () => {
    const { wrapper } = await mountView(undefined, { talkLanguage: 'de' })
    expect(wrapper.find('h1').text()).toBe('A talk')
  })

  it('follows the reader changing language in the settings', async () => {
    const { wrapper, store } = await mountView()
    expect(wrapper.find('h1').text()).toBe('A talk')
    store.saveSettings({ talkLanguage: 'fr' })
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Un exposé')
    expect(wrapper.findComponent({ name: 'TalkPlayer' }).props('defaultSubtitle')).toBe('fr')
  })

  it('shows the subtitles chosen in the settings even when they were the default ones', async () => {
    const { wrapper, store } = await mountView()
    const player = wrapper.findComponent({ name: 'TalkPlayer' })
    // chosen with the controls of the player
    player.vm.selectSubtitle('fr')
    // off is what an English reader has by default: the reader asks for it all the same
    store.saveSettings({ subtitles: 'off' })
    await flushPromises()
    expect(player.emitted('subtitle-change')?.pop()).toEqual([null])
  })

  it('has no menu of its own: languages and subtitles are settings', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.find('.v-autocomplete').exists()).toBe(false)
    expect(wrapper.find('.v-select').exists()).toBe(false)
  })

  it('shows subtitles as the reader prefers', async () => {
    const player = (mounted: Awaited<ReturnType<typeof mountView>>) =>
      mounted.wrapper.findComponent({ name: 'TalkPlayer' }).props('defaultSubtitle')
    // automatic: none for who reads the language spoken
    expect(player(await mountView())).toBeUndefined()
    // automatic: those of the language read otherwise
    expect(player(await mountView(undefined, { talkLanguage: 'fr' }))).toBe('fr')
    expect(player(await mountView(undefined, { talkLanguage: 'fr', subtitles: 'off' }))).toBe(
      undefined
    )
    expect(player(await mountView(undefined, { subtitles: 'fr' }))).toBe('fr')
    // a language chosen in another ZIM, which this one does not have: automatic
    expect(player(await mountView(undefined, { subtitles: 'ja' }))).toBeUndefined()
  })

  it('offers the transcript in the language read, and plays from where asked', async () => {
    const { wrapper, zim } = await mountView(undefined, { talkLanguage: 'fr' })
    const transcript = wrapper.find('details')
    expect(transcript.text()).toContain('Transcript')
    expect(transcript.text()).toContain('Français')
    // nothing is fetched until the reader opens it
    expect(zim.fetched('videos/')).toEqual([])
    ;(transcript.element as HTMLDetailsElement).open = true
    await transcript.trigger('toggle')
    await flushPromises()
    expect(zim.requests).toContain('./videos/42/subs/fr.vtt')
    expect(transcript.text()).toContain('Bonjour à tous.')

    const video = wrapper.find('video').element as HTMLVideoElement
    video.play = vi.fn(() => Promise.resolve())
    video.scrollIntoView = vi.fn()
    const buttons = transcript.findAll('button')
    expect(buttons.map((button) => button.text())).toEqual(['0:04', '1:10'])
    await buttons[1].trigger('click')
    expect(video.currentTime).toBe(70)
    expect(video.play).toHaveBeenCalled()
  })

  it('does without what a talk does not have', async () => {
    const bare: TalkDetail = {
      ...talk,
      thumbnailPath: null,
      subtitles: [],
      topics: [],
      suggested: [],
      event: '',
      publishedAt: '',
      views: null,
      translations: { en: talk.translations.en },
      speakers: [{ ...talk.speakers[0], photoPath: null, bio: '' }]
    }
    const { wrapper } = await mountView(async () => bare)
    expect(wrapper.find('video').attributes('poster')).toBeUndefined()
    expect(wrapper.findAll('track')).toHaveLength(0)
    expect(wrapper.find('.talk__speaker-photo').exists()).toBe(false)
    expect(wrapper.find('.talk__speaker-bio').exists()).toBe(false)
    expect(wrapper.findAll('.talk__meta li').map((item) => item.text())).toEqual(['Jane Doe'])
    expect(wrapper.find('details').exists()).toBe(false)
    expect(wrapper.findAll('.topic-pill')).toHaveLength(0)
    expect(wrapper.find('.talk__aside').exists()).toBe(false)
  })

  it('says so when the talk is not in the ZIM', async () => {
    const { wrapper } = await mountView(async () => {
      throw new Error('404')
    })
    expect(wrapper.find('video').exists()).toBe(false)
    expect(wrapper.text()).toContain('This talk could not be found')
    expect(wrapper.find('a').attributes('href')).toBe('/')
  })

  it('shows the talk asked for last, whatever the order answers come in', async () => {
    const other: TalkDetail = {
      ...talk,
      id: '43',
      slug: 'john_doe_another_talk',
      videoPath: 'videos/43/video.webm',
      translations: { en: { title: 'Another talk', description: '' } }
    }
    let answerFirst: (value: TalkDetail) => void = () => {}
    const fetchTalk = vi.fn((slug: string) =>
      slug === talk.slug
        ? new Promise<TalkDetail>((resolve) => (answerFirst = resolve))
        : Promise.resolve(other)
    )
    const { wrapper } = await mountView(fetchTalk)
    await wrapper.setProps({ slug: 'john_doe_another_talk' })
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Another talk')
    expect(wrapper.find('video').attributes('src')).toBe('./videos/43/video.webm')
    // the answer about the first talk comes late: it must not replace the second
    answerFirst(talk)
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Another talk')
    expect(fetchTalk).toHaveBeenCalledTimes(2)
  })
})
