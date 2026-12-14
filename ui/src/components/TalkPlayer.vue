<script setup lang="ts">
/**
 * Video player of a talk: Video.js 10 and its packaged skin around a native
 * `<video>`, or around ogv.js in browsers which cannot play the video.
 *
 * Ported from openzim/youtube (zimui/src/components/video/VideoPlayer.vue),
 * GPL-3.0 like this project.
 *
 * Subtitles shown at first are told by the page (`defaultSubtitle`), which
 * takes them from the preferences of the reader: these are set in the settings
 * of the application, in lists fit for fingers. The skin has its own choice
 * (the captions button and the settings menu of the control bar), good for a
 * change on the spot, but its entries are 32 pixels high, in a list showing
 * three of them at a time on a phone, and it lives in the shadow DOM of the
 * skin where a page cannot style it: too small to be the only way among 30 to
 * 60 languages (#236).
 */
import { computed, ref, watch } from 'vue'
import '@videojs/html/video/player'
import '@videojs/html/video/skin'
import type { SubtitleInfo } from '@/types/zim'
import { canPlayNatively } from '@/utils/media'
import { zimUrl } from '@/utils/paths'

const props = defineProps<{
  /** URL of the video */
  src: string
  /** MIME type of the video, e.g. "video/webm" */
  type: string
  /** URL of the picture shown until the video plays */
  poster?: string
  subtitles: SubtitleInfo[]
  autoplay?: boolean
  /** Accessible name of the video */
  title?: string
  /**
   * Code of the subtitles shown when the video is loaded, none when absent or
   * when the talk has no such subtitles. The page decides: typically the
   * language of the interface when it is not the one spoken in the talk.
   */
  defaultSubtitle?: string
}>()

const emit = defineEmits<{
  /** The subtitles shown changed, from here or from the controls of the player */
  'subtitle-change': [code: string | null]
}>()

/** What both a `<video>` and the ogv.js element give about their text tracks */
type MediaElement = HTMLElement & { textTracks?: TextTrackList }

// value of the menu when no subtitles are shown: Vuetify takes null for "no choice"
const OFF = ''

const mediaEl = ref<MediaElement | null>(null)
const selected = ref<string>(OFF)

// ogv.js only plays WebM: anything else is left to the browser, which says so
// when it cannot play it
const native = computed(() => props.type !== 'video/webm' || canPlayNatively(props.type))

// ogv.js is only fetched by the browsers which need it
const fallbackReady = ref(false)
watch(
  native,
  async (isNative) => {
    if (isNative || fallbackReady.value) return
    try {
      await import('@/plugins/ogvjs-video')
      fallbackReady.value = true
    } catch (error) {
      console.error('Failed to load the fallback video player:', error)
    }
  },
  { immediate: true }
)

function isSubtitles(track: TextTrack): boolean {
  return track.kind === 'subtitles' || track.kind === 'captions'
}

function subtitleTracks(): TextTrack[] {
  return Array.from(mediaEl.value?.textTracks ?? []).filter(isSubtitles)
}

/** Show the subtitles of this language and no other */
function show(code: string) {
  for (const track of subtitleTracks()) {
    const mode = code !== OFF && track.language === code ? 'showing' : 'disabled'
    if (track.mode !== mode) track.mode = mode
  }
  liftCues()
}

/** Height the controls of the player take at the bottom of the video, in pixels */
const CONTROLS_HEIGHT = 56
/**
 * Height of a line of subtitles, as a share of the height of the video: what
 * Chromium does, measured. A browser with taller lines moves subtitles a bit
 * higher.
 */
const LINE_HEIGHT = 0.0575

/**
 * Whether the skin of the player made its controls. Until it has, the video
 * keeps the controls of the browser: a skin which fails, for a reason nobody
 * thought of, leaves a video which can be played.
 */
const skinIsUp = ref(false)

function skinContainerOf(element: Element | null): Element | null {
  return element?.closest('video-skin')?.shadowRoot?.querySelector('media-container') ?? null
}

/** The part of the skin which tells whether its controls show */
let skinContainer: Element | null = null
const skinObserver =
  typeof MutationObserver === 'undefined' ? null : new MutationObserver(() => liftCues())

/** Whether the controls of the player show; they are taken to when the skin does not tell */
function controlsShow(): boolean {
  if (!skinContainer?.isConnected) {
    skinContainer = skinContainerOf(mediaEl.value)
    if (skinContainer) {
      skinObserver?.disconnect()
      skinObserver?.observe(skinContainer, {
        attributes: true,
        attributeFilter: ['data-controls-visible']
      })
    }
  }
  return skinContainer ? skinContainer.hasAttribute('data-controls-visible') : true
}

/**
 * Browsers draw subtitles at the very bottom of the video, which is where the
 * controls of the player show. While these show, subtitles are moved up by as
 * many lines as it takes to clear them; they come back down, a line above the
 * edge, when the controls hide. This is told to each cue, the one way all
 * browsers understand.
 */
function liftCues() {
  let lines = 1
  if (controlsShow()) {
    const height = mediaEl.value?.clientHeight || 360
    lines = Math.ceil(CONTROLS_HEIGHT / (height * LINE_HEIGHT))
  }
  // counted from the bottom, where -1 is the last line; browsers keep a line
  // of margin of their own, which does not count as moving up
  const line = -(lines + 2)
  for (const track of subtitleTracks()) {
    if (track.mode !== 'showing') continue
    for (const cue of Array.from(track.cues ?? []) as VTTCue[]) {
      if (cue.line !== line) cue.line = line
    }
  }
}

/** Follow what was chosen with the controls of the player */
function onTracksChange() {
  liftCues()
  const showing = subtitleTracks().filter((track) => track.mode === 'showing')
  // browsers may turn on subtitles of their own language next to those asked
  // for (Chromium does, once tracks are loaded): the controls never show two
  if (showing.length > 1 && showing.some((track) => track.language === selected.value)) {
    show(selected.value)
    return
  }
  const code = showing[0]?.language ?? OFF
  if (code === selected.value) return
  selected.value = code
  emit('subtitle-change', code === OFF ? null : code)
}

function choose(code: string | null) {
  selected.value = code ?? OFF
  show(selected.value)
  emit('subtitle-change', selected.value === OFF ? null : selected.value)
}

function initialSubtitle(): string {
  const wanted = props.defaultSubtitle?.toLowerCase()
  if (!wanted) return OFF
  return props.subtitles.find((subtitle) => subtitle.code.toLowerCase() === wanted)?.code ?? OFF
}

// a new media element is made for every video: start over on each of them
watch(
  mediaEl,
  (element, _previous, onCleanup) => {
    if (!element) return
    skinIsUp.value = skinContainerOf(element) !== null
    selected.value = initialSubtitle()
    show(selected.value)
    const tracks = element.textTracks
    tracks?.addEventListener('change', onTracksChange)
    // lines are a share of the height of the video: full screen changes it
    const resizing = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(liftCues)
    resizing?.observe(element)
    onCleanup(() => {
      tracks?.removeEventListener('change', onTracksChange)
      resizing?.disconnect()
      skinObserver?.disconnect()
      skinContainer = null
    })
  },
  { flush: 'post' }
)

watch(
  () => props.defaultSubtitle,
  () => choose(initialSubtitle())
)

defineExpose({
  /** The `<video>`, or the element standing for it: same playback API */
  media: mediaEl,
  /** Show the subtitles of a language, none with null */
  selectSubtitle: choose
})
</script>

<template>
  <div class="talk-player">
    <video-player :key="src" class="talk-player__player">
      <video-skin class="talk-player__skin">
        <video
          v-if="native"
          ref="mediaEl"
          class="talk-player__media"
          :src="src"
          :poster="poster"
          :autoplay="autoplay"
          :aria-label="title"
          :controls="!skinIsUp"
          playsinline
          preload="metadata"
        >
          <track
            v-for="subtitle in subtitles"
            :key="subtitle.code"
            kind="subtitles"
            :src="zimUrl(subtitle.path)"
            :srclang="subtitle.code"
            :label="subtitle.name"
            @load="liftCues"
          />
        </video>
        <ogvjs-video
          v-else-if="fallbackReady"
          ref="mediaEl"
          class="talk-player__media"
          :src="src"
          :poster="poster"
          :autoplay="autoplay"
          :aria-label="title"
          preload="metadata"
        >
          <track
            v-for="subtitle in subtitles"
            :key="subtitle.code"
            kind="subtitles"
            :src="zimUrl(subtitle.path)"
            :srclang="subtitle.code"
            :label="subtitle.name"
            @load="liftCues"
          />
        </ogvjs-video>
      </video-skin>
    </video-player>
  </div>
</template>

<style scoped>
.talk-player__player {
  display: block;
  /* what the packaged skin lets a page set */
  --media-accent-color: rgb(var(--v-theme-primary));
  --media-accent-text-color: #fff;
  --media-border-radius: 4px;
  --media-border-color: transparent;
  --media-font-family: 'Inter Variable', Inter, system-ui, sans-serif;
}

.talk-player__skin {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 4px;
  background: #000;
}

.talk-player__media {
  display: block;
  width: 100%;
  height: 100%;
  background: #000;
}
</style>
