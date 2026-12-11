<script setup lang="ts">
/**
 * Video player of a talk: Video.js 10 and its packaged skin around a native
 * `<video>`, or around ogv.js in browsers which cannot play the video.
 *
 * Ported from openzim/youtube (zimui/src/components/video/VideoPlayer.vue),
 * GPL-3.0 like this project.
 *
 * Subtitles are chosen in the menu below the video. The skin has its own choice
 * (the captions button and the settings menu of the control bar), which keeps
 * working and is the one available in fullscreen, but its entries are 32 pixels
 * high, in a list showing three of them at a time on a phone, and it lives in
 * the shadow DOM of the skin where a page cannot style it: too small for a
 * finger among 30 to 60 languages (#236).
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiSubtitlesOutline } from '@mdi/js'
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

const { t } = useI18n()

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

const choices = computed(() => [
  { title: t('player.subtitles.off'), value: OFF },
  ...props.subtitles.map((subtitle) => ({ title: subtitle.name, value: subtitle.code }))
])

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
}

/** Follow what was chosen with the controls of the player */
function onTracksChange() {
  const code = subtitleTracks().find((track) => track.mode === 'showing')?.language ?? OFF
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
    selected.value = initialSubtitle()
    show(selected.value)
    const tracks = element.textTracks
    tracks?.addEventListener('change', onTracksChange)
    onCleanup(() => tracks?.removeEventListener('change', onTracksChange))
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
          />
        </ogvjs-video>
      </video-skin>
    </video-player>

    <v-select
      v-if="subtitles.length"
      class="talk-player__subtitles"
      :model-value="selected"
      :items="choices"
      :label="t('player.subtitles.label')"
      :prepend-inner-icon="mdiSubtitlesOutline"
      variant="outlined"
      bg-color="surface"
      hide-details
      @update:model-value="choose"
    />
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

/*
 * Subtitles drawn by the browser sit at the bottom of the video, under the
 * controls whenever these show: lift them above, where the fallback player
 * draws its own. Browsers without this pseudo-element keep theirs at the bottom.
 */
.talk-player__media::-webkit-media-text-track-container {
  /* the height of the controls, which does not follow the size of the video */
  transform: translateY(-3.75rem);
}

.talk-player__subtitles {
  max-width: 360px;
  margin-top: 12px;
}

@media (max-width: 600px) {
  .talk-player__subtitles {
    max-width: none;
  }
}
</style>
