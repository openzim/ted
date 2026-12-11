import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import axios from 'axios'
import TalkView from './TalkView.vue'
import { makeConfig, makeRouter, makeStore, makeTalk } from '@/testing/fixtures'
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
  related: ['picked_by_ted'],
  videoPath: 'videos/42/video.webm',
  thumbnailPath: 'videos/42/thumbnail.webp'
}

const talks: TalkPreview[] = [
  makeTalk('42', { slug: 'jane_doe_a_talk', topics: ['science', 'global+issues'] }),
  makeTalk('1', { slug: 'same_topic', title: 'Same topic', topics: ['science'] }),
  makeTalk('2', { slug: 'picked_by_ted', title: 'Picked by TED', topics: ['cooking'] }),
  makeTalk('3', { slug: 'unrelated', title: 'Unrelated', topics: ['cooking'] })
]

async function mountView(
  fetchTalk: (slug: string) => Promise<TalkDetail> = async () => talk,
  { talkLanguage = null as string | null } = {}
) {
  const { pinia, store } = makeStore({
    config: makeConfig({ title: 'TED tests' }),
    talks,
    titles: { en: {}, fr: { '1': 'Même sujet' } }
  })
  store.fetchTalk = fetchTalk
  store.talkLanguage = talkLanguage
  const router = makeRouter()
  router.push('/talks/jane_doe_a_talk')
  await router.isReady()
  const wrapper = mount(TalkView, {
    props: { slug: 'jane_doe_a_talk' },
    global: { plugins: [pinia, router] },
    attachTo: document.body
  })
  await flushPromises()
  return { wrapper, store }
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
  })

  it('links to its topics', async () => {
    const { wrapper } = await mountView()
    const pills = wrapper.findAll('.topic-pill')
    expect(pills.map((pill) => pill.text())).toEqual(['Science', 'Global issues'])
    expect(pills[1].attributes('href')).toBe('/topics/global+issues')
  })

  it("suggests what to watch next: TED's picks, then talks on the same topics", async () => {
    const { wrapper } = await mountView()
    const titles = wrapper.findAll('.suggestion__title').map((title) => title.text())
    expect(titles).toEqual(['Picked by TED', 'Same topic'])
    expect(wrapper.find('.suggestion').attributes('href')).toBe('/talks/picked_by_ted')
  })

  it('names the page after the talk, for the history of readers', async () => {
    const { wrapper } = await mountView()
    expect(document.title).toBe('A talk · TED tests')
    wrapper.unmount()
    expect(document.title).toBe('TED tests')
  })

  it('tells the language of what comes from TED', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.find('h1').attributes('lang')).toBe('en')
    expect(wrapper.find('h1').attributes('dir')).toBe('auto')
    expect(wrapper.find('.talk__description').attributes('lang')).toBe('en')
  })

  it('is read in the language of the interface when the talk has it', async () => {
    const { wrapper } = await mountView()
    wrapper.vm.$i18n.locale = 'fr'
    try {
      await flushPromises()
      expect(wrapper.find('h1').text()).toBe('Un exposé')
      expect(wrapper.find('h1').attributes('lang')).toBe('fr')
      // suggestions follow, as far as they are translated
      const titles = wrapper.findAll('.suggestion__title').map((title) => title.text())
      expect(titles).toEqual(['Picked by TED', 'Même sujet'])
    } finally {
      // the interface is shared by all tests
      wrapper.vm.$i18n.locale = 'en'
    }
  })

  it('is read in the language chosen for a previous talk, if it has it', async () => {
    const french = await mountView(undefined, { talkLanguage: 'fr' })
    expect(french.wrapper.find('h1').text()).toBe('Un exposé')
    french.wrapper.unmount()
    const german = await mountView(undefined, { talkLanguage: 'de' })
    expect(german.wrapper.find('h1').text()).toBe('A talk')
  })

  it('remembers the language the reader chooses', async () => {
    const { wrapper, store } = await mountView()
    const select = wrapper.findComponent({ name: 'VAutocomplete' })
    expect(select.props('items')).toEqual([
      { value: 'en', title: 'English' },
      { value: 'fr', title: 'Français' }
    ])
    select.vm.$emit('update:modelValue', 'fr')
    await flushPromises()
    expect(store.talkLanguage).toBe('fr')
    expect(wrapper.find('h1').text()).toBe('Un exposé')
  })

  it('shows subtitles from the start to who reads in another language than spoken', async () => {
    const english = await mountView()
    const player = () => english.wrapper.findComponent({ name: 'TalkPlayer' })
    expect(player().props('defaultSubtitle')).toBeUndefined()
    english.wrapper.unmount()
    const french = await mountView(undefined, { talkLanguage: 'fr' })
    expect(french.wrapper.findComponent({ name: 'TalkPlayer' }).props('defaultSubtitle')).toBe('fr')
  })

  it('offers the transcript in the language read, and plays from where asked', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({
      data: 'WEBVTT\n\n00:00:04.000 --> 00:00:06.000\nBonjour à tous.\n\n00:01:10.000 --> 00:01:12.000\nMerci.\n'
    })
    const { wrapper } = await mountView(undefined, { talkLanguage: 'fr' })
    const transcript = wrapper.find('details')
    expect(transcript.text()).toContain('Transcript')
    expect(transcript.text()).toContain('Français')
    // nothing is fetched until the reader opens it
    expect(axios.get).not.toHaveBeenCalled()
    ;(transcript.element as HTMLDetailsElement).open = true
    await transcript.trigger('toggle')
    await flushPromises()
    expect(axios.get).toHaveBeenCalledWith('./videos/42/subs/fr.vtt', { responseType: 'text' })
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
      related: [],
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
    // a single language: nothing to choose from
    expect(wrapper.findComponent({ name: 'VAutocomplete' }).exists()).toBe(false)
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
