import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { VSelect } from 'vuetify/components'
import TalkPlayer from './TalkPlayer.vue'
import type { SubtitleInfo } from '@/types/zim'
import { installFakeTextTracks, tracksOf } from '@/testing/textTracks'
import { canPlayNatively } from '@/utils/media'

vi.mock('@/utils/media', () => ({ canPlayNatively: vi.fn(() => true) }))
// ogv.js needs a real browser: <ogvjs-video> stays an unknown element here
vi.mock('@/plugins/ogvjs-video', () => ({}))

const subtitles: SubtitleInfo[] = [
  { code: 'en', name: 'English', rtl: false, path: 'videos/42/subs/en.vtt' },
  { code: 'ar', name: 'العربية', rtl: true, path: 'videos/42/subs/ar.vtt' },
  { code: 'pt-br', name: 'Português brasileiro', rtl: false, path: 'videos/42/subs/pt-br.vtt' }
]

installFakeTextTracks()

async function mountPlayer(props: Record<string, unknown> = {}) {
  const wrapper = mount(TalkPlayer, {
    props: {
      src: './videos/42/video.webm',
      type: 'video/webm',
      poster: './videos/42/thumbnail.webp',
      subtitles,
      ...props
    }
  })
  await flushPromises()
  return wrapper
}

describe('TalkPlayer', () => {
  beforeEach(() => {
    vi.mocked(canPlayNatively).mockReset().mockReturnValue(true)
  })

  it('plays what the browser can play in a <video>, inside the Video.js skin', async () => {
    const wrapper = await mountPlayer({ title: 'A talk' })
    expect(canPlayNatively).toHaveBeenCalledWith('video/webm')
    const video = wrapper.find('video-player video-skin video')
    expect(video.exists()).toBe(true)
    expect(video.attributes('src')).toBe('./videos/42/video.webm')
    expect(video.attributes('poster')).toBe('./videos/42/thumbnail.webp')
    expect(video.attributes('aria-label')).toBe('A talk')
    expect(video.attributes('playsinline')).toBeDefined()
    expect(video.attributes('autoplay')).toBeUndefined()
    // the controls are those of the skin
    expect(video.attributes('controls')).toBeUndefined()
    expect(wrapper.find('ogvjs-video').exists()).toBe(false)
  })

  it('falls back on ogv.js for what the browser cannot play', async () => {
    vi.mocked(canPlayNatively).mockReturnValue(false)
    const wrapper = await mountPlayer()
    expect(wrapper.find('video').exists()).toBe(false)
    const fallback = wrapper.find('video-player video-skin ogvjs-video')
    expect(fallback.exists()).toBe(true)
    expect(fallback.attributes('src')).toBe('./videos/42/video.webm')
    expect(fallback.findAll('track').map((track) => track.attributes('srclang'))).toEqual([
      'en',
      'ar',
      'pt-br'
    ])
  })

  it('leaves to the browser what ogv.js cannot play either', async () => {
    vi.mocked(canPlayNatively).mockReturnValue(false)
    const wrapper = await mountPlayer({ src: './videos/42/video.mp4', type: 'video/mp4' })
    // the browser fails on it, and the skin says so
    expect(wrapper.find('video').exists()).toBe(true)
    expect(wrapper.find('ogvjs-video').exists()).toBe(false)
  })

  it('starts by itself when asked to', async () => {
    const wrapper = await mountPlayer({ autoplay: true })
    expect(wrapper.find('video').attributes('autoplay')).toBeDefined()
  })

  it('has one text track per subtitle', async () => {
    const wrapper = await mountPlayer()
    const tracks = wrapper.findAll('video track')
    expect(tracks).toHaveLength(3)
    expect(tracks.map((track) => track.attributes('kind'))).toEqual(Array(3).fill('subtitles'))
    expect(tracks[1].attributes('src')).toBe('./videos/42/subs/ar.vtt')
    expect(tracks[1].attributes('srclang')).toBe('ar')
    expect(tracks[1].attributes('label')).toBe('العربية')
  })

  it('offers every subtitle below the video, after a way to have none', async () => {
    const wrapper = await mountPlayer()
    const select = wrapper.findComponent(VSelect)
    expect(select.props('label')).toBe('Subtitles')
    expect(select.props('items')).toEqual([
      { title: 'Off', value: '' },
      { title: 'English', value: 'en' },
      { title: 'العربية', value: 'ar' },
      { title: 'Português brasileiro', value: 'pt-br' }
    ])
    expect(select.props('modelValue')).toBe('')
    expect(tracksOf(wrapper.find('video').element).showing).toEqual([])
  })

  it('shows the subtitles chosen below the video, and only these', async () => {
    const wrapper = await mountPlayer()
    const select = wrapper.findComponent(VSelect)
    const tracks = tracksOf(wrapper.find('video').element)

    await select.setValue('ar')
    expect(tracks.showing).toEqual(['ar'])
    await select.setValue('pt-br')
    expect(tracks.showing).toEqual(['pt-br'])
    await select.setValue('')
    expect(tracks.showing).toEqual([])
    expect(wrapper.emitted('subtitle-change')).toEqual([['ar'], ['pt-br'], [null]])
  })

  it('follows the subtitles chosen with the controls of the player', async () => {
    const wrapper = await mountPlayer()
    const tracks = tracksOf(wrapper.find('video').element)

    tracks.show('en')
    await flushPromises()
    expect(wrapper.findComponent(VSelect).props('modelValue')).toBe('en')
    tracks.show(null)
    await flushPromises()
    expect(wrapper.findComponent(VSelect).props('modelValue')).toBe('')
    expect(wrapper.emitted('subtitle-change')).toEqual([['en'], [null]])
  })

  it('chooses subtitles for the fallback player the same way', async () => {
    vi.mocked(canPlayNatively).mockReturnValue(false)
    const wrapper = await mountPlayer()
    await wrapper.findComponent(VSelect).setValue('ar')
    expect(tracksOf(wrapper.find('ogvjs-video').element).showing).toEqual(['ar'])
  })

  it('starts with the subtitles the page asks for, when the talk has them', async () => {
    const wrapper = await mountPlayer({ defaultSubtitle: 'PT-BR' })
    expect(tracksOf(wrapper.find('video').element).showing).toEqual(['pt-br'])
    expect(wrapper.findComponent(VSelect).props('modelValue')).toBe('pt-br')

    const other = await mountPlayer({ defaultSubtitle: 'fr' })
    expect(tracksOf(other.find('video').element).showing).toEqual([])
    expect(other.findComponent(VSelect).props('modelValue')).toBe('')
  })

  it('lets the page choose subtitles', async () => {
    const wrapper = await mountPlayer()
    wrapper.vm.selectSubtitle('en')
    await flushPromises()
    expect(tracksOf(wrapper.find('video').element).showing).toEqual(['en'])
    expect(wrapper.findComponent(VSelect).props('modelValue')).toBe('en')
  })

  it('has no subtitles menu for a talk without subtitles', async () => {
    const wrapper = await mountPlayer({ subtitles: [] })
    expect(wrapper.find('video').exists()).toBe(true)
    expect(wrapper.findAll('track')).toHaveLength(0)
    expect(wrapper.findComponent(VSelect).exists()).toBe(false)
  })

  it('makes a new player for another video', async () => {
    const wrapper = await mountPlayer()
    const first = wrapper.find('video').element
    await wrapper.findComponent(VSelect).setValue('ar')

    await wrapper.setProps({
      src: './videos/43/video.webm',
      subtitles: [{ code: 'fr', name: 'Français', rtl: false, path: 'videos/43/subs/fr.vtt' }]
    })
    await flushPromises()
    const second = wrapper.find('video').element
    expect(second).not.toBe(first)
    expect(second.getAttribute('src')).toBe('./videos/43/video.webm')
    expect(wrapper.findAll('track').map((track) => track.attributes('srclang'))).toEqual(['fr'])
    // nothing is left of the choice made for the previous video
    expect(wrapper.findComponent(VSelect).props('modelValue')).toBe('')
    expect(tracksOf(second).showing).toEqual([])
  })
})
