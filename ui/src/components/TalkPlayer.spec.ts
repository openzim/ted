import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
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

/** The part of the skin of the player which tells whether its controls show */
function skinContainer(wrapper: Awaited<ReturnType<typeof mountPlayer>>): Element {
  const container = wrapper.find('video-skin').element.shadowRoot?.querySelector('media-container')
  if (!container) throw new Error('the skin of the player has no container anymore')
  return container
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

  it('leaves the controls of the browser to a video whose skin did not come up', async () => {
    const working = await mountPlayer()
    expect(working.find('video').attributes('controls')).toBeUndefined()

    // a skin which is not there: an element which stayed unknown, or failed
    const closest = vi.spyOn(Element.prototype, 'closest').mockReturnValue(null)
    try {
      const wrapper = await mountPlayer()
      expect(wrapper.find('video').attributes('controls')).toBeDefined()
    } finally {
      closest.mockRestore()
    }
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

  it('shows no subtitles unless told to', async () => {
    const wrapper = await mountPlayer()
    expect(tracksOf(wrapper.find('video').element).showing).toEqual([])
    // subtitles are chosen in the settings of the application: no menu here
    expect(wrapper.find('.v-select').exists()).toBe(false)
  })

  it('starts with the subtitles the page asks for, when the talk has them', async () => {
    const wrapper = await mountPlayer({ defaultSubtitle: 'PT-BR' })
    expect(tracksOf(wrapper.find('video').element).showing).toEqual(['pt-br'])

    const other = await mountPlayer({ defaultSubtitle: 'fr' })
    expect(tracksOf(other.find('video').element).showing).toEqual([])
  })

  it('follows the page when it asks for other subtitles', async () => {
    const wrapper = await mountPlayer({ defaultSubtitle: 'en' })
    const tracks = tracksOf(wrapper.find('video').element)
    // the reader changed the settings while on the page
    await wrapper.setProps({ defaultSubtitle: 'ar' })
    expect(tracks.showing).toEqual(['ar'])
    await wrapper.setProps({ defaultSubtitle: undefined })
    expect(tracks.showing).toEqual([])
    expect(wrapper.emitted('subtitle-change')).toEqual([['ar'], [null]])
  })

  it('tells about the subtitles chosen with the controls of the player', async () => {
    const wrapper = await mountPlayer()
    const tracks = tracksOf(wrapper.find('video').element)
    tracks.show('en')
    await flushPromises()
    tracks.show(null)
    await flushPromises()
    expect(wrapper.emitted('subtitle-change')).toEqual([['en'], [null]])
  })

  it('keeps to the subtitles asked for when the browser adds its own', async () => {
    const wrapper = await mountPlayer({ defaultSubtitle: 'ar' })
    const tracks = tracksOf(wrapper.find('video').element)
    // what Chromium does once tracks are loaded, for the language of the browser
    tracks.tracks.find((track) => track.language === 'en')!.mode = 'showing'
    tracks.dispatchEvent(new Event('change'))
    await flushPromises()
    expect(tracks.showing).toEqual(['ar'])
    expect(wrapper.emitted('subtitle-change')).toBeUndefined()
  })

  it('moves subtitles up, clear of the controls of the player', async () => {
    const wrapper = await mountPlayer()
    skinContainer(wrapper).setAttribute('data-controls-visible', '')
    const tracks = tracksOf(wrapper.find('video').element)
    const arabic = tracks.tracks.find((track) => track.language === 'ar')!
    const english = tracks.tracks.find((track) => track.language === 'en')!
    const cuesOf = (track: object) => (track as { cues: { line: number | string }[] }).cues
    Object.assign(arabic, { cues: [{ line: 'auto' }, { line: 'auto' }] })
    Object.assign(english, { cues: [{ line: 'auto' }] })

    wrapper.vm.selectSubtitle('ar')
    // jsdom has no layout: the height of a common video is assumed, 360 pixels
    expect(cuesOf(arabic).map((cue) => cue.line)).toEqual([-5, -5])
    // only what is shown
    expect(cuesOf(english)[0].line).toBe('auto')

    // subtitles chosen with the controls of the player, or loaded later
    tracks.show('en')
    expect(cuesOf(english)[0].line).toBe(-5)
    cuesOf(english).push({ line: 'auto' })
    await wrapper.find('track[srclang="en"]').trigger('load')
    expect(cuesOf(english)[1].line).toBe(-5)
  })

  it('lets subtitles down when the controls of the player hide', async () => {
    const wrapper = await mountPlayer()
    const container = skinContainer(wrapper)
    container.setAttribute('data-controls-visible', '')

    const tracks = tracksOf(wrapper.find('video').element)
    const cue = { line: 'auto' as number | string }
    Object.assign(
      tracks.tracks.find((track) => track.language === 'en')!,
      { cues: [cue] }
    )
    wrapper.vm.selectSubtitle('en')
    expect(cue.line).toBe(-5)

    container.removeAttribute('data-controls-visible')
    await flushPromises()
    expect(cue.line).toBe(-3)
    container.setAttribute('data-controls-visible', '')
    await flushPromises()
    expect(cue.line).toBe(-5)
  })

  it('lets the page choose subtitles, and only these are shown', async () => {
    const wrapper = await mountPlayer()
    const tracks = tracksOf(wrapper.find('video').element)
    wrapper.vm.selectSubtitle('en')
    expect(tracks.showing).toEqual(['en'])
    wrapper.vm.selectSubtitle('ar')
    expect(tracks.showing).toEqual(['ar'])
    wrapper.vm.selectSubtitle(null)
    expect(tracks.showing).toEqual([])
  })

  it('shows subtitles in the fallback player the same way', async () => {
    vi.mocked(canPlayNatively).mockReturnValue(false)
    const wrapper = await mountPlayer({ defaultSubtitle: 'ar' })
    expect(tracksOf(wrapper.find('ogvjs-video').element).showing).toEqual(['ar'])
  })

  it('plays a talk without subtitles', async () => {
    const wrapper = await mountPlayer({ subtitles: [], defaultSubtitle: 'en' })
    expect(wrapper.find('video').exists()).toBe(true)
    expect(wrapper.findAll('track')).toHaveLength(0)
  })

  it('makes a new player for another video', async () => {
    const wrapper = await mountPlayer()
    const first = wrapper.find('video').element
    wrapper.vm.selectSubtitle('ar')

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
    expect(tracksOf(second).showing).toEqual([])
  })
})
