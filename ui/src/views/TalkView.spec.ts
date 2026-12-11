import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import TalkView from './TalkView.vue'
import { useMainStore } from '@/stores/main'
import { installFakeTextTracks } from '@/testing/textTracks'
import type { Config, TalkDetail } from '@/types/zim'
import { canPlayNatively } from '@/utils/media'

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
  views: 1234,
  audioLanguage: 'en',
  defaultLanguage: 'en',
  translations: {
    en: { title: 'A talk', description: 'About things' },
    fr: { title: 'Un exposé', description: 'À propos de choses' }
  },
  topics: [{ slug: 'science', name: 'science' }],
  subtitles: [
    { code: 'en', name: 'English', rtl: false, path: 'videos/42/subs/en.vtt' },
    { code: 'ar', name: 'العربية', rtl: true, path: 'videos/42/subs/ar.vtt' }
  ],
  related: [],
  videoPath: 'videos/42/video.webm',
  thumbnailPath: 'videos/42/thumbnail.webp'
}

const config = { videoFormat: 'webm', autoplay: false } as Config

async function mountView(fetchTalk: (slug: string) => Promise<TalkDetail>) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const store = useMainStore()
  store.config = config
  store.fetchTalk = fetchTalk
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', name: 'home', component: { template: '<div />' } }]
  })
  const wrapper = mount(TalkView, {
    props: { slug: 'jane_doe_a_talk' },
    global: { plugins: [pinia, router] }
  })
  await router.isReady()
  await flushPromises()
  return wrapper
}

describe('TalkView', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  it('plays the video of the talk, with its subtitles', async () => {
    const wrapper = await mountView(async () => talk)
    const video = wrapper.find('video-player video')
    expect(video.attributes('poster')).toBe('./videos/42/thumbnail.webp')
    expect(video.attributes('src')).toBe('./videos/42/video.webm')
    expect(canPlayNatively).toHaveBeenCalledWith('video/webm')
    expect(video.attributes('aria-label')).toBe('A talk')
    const tracks = video.findAll('track')
    expect(tracks.map((track) => track.attributes('srclang'))).toEqual(['en', 'ar'])
    expect(tracks[1].attributes('src')).toBe('./videos/42/subs/ar.vtt')
    expect(tracks[1].attributes('label')).toBe('العربية')
  })

  it('presents the talk and its speaker', async () => {
    const wrapper = await mountView(async () => talk)
    expect(wrapper.find('h1').text()).toBe('A talk')
    expect(wrapper.text()).toContain('About things')
    expect(wrapper.text()).toContain('TED2020')
    expect(wrapper.text()).toContain('May 2020')
    expect(wrapper.text()).toContain('Scientist')
    expect(wrapper.text()).toContain('Jane Doe studies things.')
    expect(wrapper.find('.talk__speaker-photo').attributes('src')).toBe('./speakers/jane_doe.webp')
  })

  it('does without what a talk does not have', async () => {
    const bare: TalkDetail = {
      ...talk,
      thumbnailPath: null,
      subtitles: [],
      event: '',
      publishedAt: '',
      speakers: [{ ...talk.speakers[0], photoPath: null }]
    }
    const wrapper = await mountView(async () => bare)
    expect(wrapper.find('video').attributes('poster')).toBeUndefined()
    expect(wrapper.findAll('track')).toHaveLength(0)
    expect(wrapper.find('.talk-player__subtitles').exists()).toBe(false)
    expect(wrapper.find('.talk__speaker-photo').exists()).toBe(false)
    expect(wrapper.find('.talk__meta').text()).toBe('')
  })

  it('says so when the talk is not in the ZIM', async () => {
    const wrapper = await mountView(async () => {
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
      translations: { en: { title: 'Another talk', description: '' } }
    }
    let answerFirst: (value: TalkDetail) => void = () => {}
    const fetchTalk = vi.fn((slug: string) =>
      slug === talk.slug
        ? new Promise<TalkDetail>((resolve) => (answerFirst = resolve))
        : Promise.resolve(other)
    )
    const wrapper = await mountView(fetchTalk)
    await wrapper.setProps({ slug: 'john_doe_another_talk' })
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Another talk')
    // the answer about the first talk comes late: it must not replace the second
    answerFirst(talk)
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Another talk')
  })

  it('tells the language of what comes from TED', async () => {
    const wrapper = await mountView(async () => talk)
    expect(wrapper.find('h1').attributes('lang')).toBe('en')
    expect(wrapper.find('h1').attributes('dir')).toBe('auto')
    expect(wrapper.find('.talk__description').attributes('lang')).toBe('en')
  })

  it('loads the other talk when the reader moves on', async () => {
    const other: TalkDetail = {
      ...talk,
      id: '43',
      slug: 'john_doe_another_talk',
      videoPath: 'videos/43/video.webm',
      translations: { en: { title: 'Another talk', description: '' } }
    }
    const fetchTalk = vi.fn(async (slug: string) => (slug === talk.slug ? talk : other))
    const wrapper = await mountView(fetchTalk)
    await wrapper.setProps({ slug: 'john_doe_another_talk' })
    await flushPromises()
    expect(fetchTalk).toHaveBeenCalledTimes(2)
    expect(wrapper.find('h1').text()).toBe('Another talk')
    expect(wrapper.find('video').attributes('src')).toBe('./videos/43/video.webm')
  })
})
