<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import type { SubtitleInfo } from '@/types/zim'
import { formatPosition } from '@/utils/format'
import { zimUrl } from '@/utils/paths'
import { parseVtt, toParagraphs, type Paragraph } from '@/utils/vtt'

/**
 * What is said in a talk, to be read: the subtitles of a language gathered in
 * paragraphs. Closed at first, and only fetched when opened: subtitles of a
 * long talk weigh as much as the rest of the page.
 */
const props = defineProps<{ subtitle: SubtitleInfo }>()

const emit = defineEmits<{
  /** The reader wants to hear what is said from this position, in seconds */
  seek: [position: number]
}>()

const { t } = useI18n()

const isOpen = ref(false)
const state = ref<'idle' | 'loading' | 'ready' | 'failed'>('idle')
const paragraphs = ref<Paragraph[]>([])

async function load() {
  const path = props.subtitle.path
  state.value = 'loading'
  try {
    const response = await axios.get<string>(zimUrl(path), { responseType: 'text' })
    // another language may have been asked for meanwhile
    if (path !== props.subtitle.path) return
    paragraphs.value = toParagraphs(parseVtt(response.data))
    state.value = 'ready'
  } catch (error) {
    if (path !== props.subtitle.path) return
    console.error(`Failed to load transcript ${path}:`, error)
    state.value = 'failed'
  }
}

function onToggle(event: Event) {
  isOpen.value = (event.target as HTMLDetailsElement).open
  // opening again is the way to try again after a failure
  if (isOpen.value && (state.value === 'idle' || state.value === 'failed')) load()
}

// another language: what was read is not the transcript anymore
watch(
  () => props.subtitle.path,
  () => {
    paragraphs.value = []
    state.value = 'idle'
    if (isOpen.value) load()
  }
)
</script>

<template>
  <details class="transcript" @toggle="onToggle">
    <summary class="transcript__summary">
      {{ t('talk.transcript.title') }}
      <span class="transcript__language">{{ subtitle.name }}</span>
    </summary>
    <v-progress-linear v-if="state === 'loading'" indeterminate color="primary" />
    <p v-else-if="state === 'failed'" class="transcript__message">
      {{ t('talk.transcript.failed') }}
    </p>
    <p v-else-if="state === 'ready' && !paragraphs.length" class="transcript__message">
      {{ t('talk.transcript.empty') }}
    </p>
    <div v-else class="transcript__text" :lang="subtitle.code" :dir="subtitle.rtl ? 'rtl' : 'ltr'">
      <p v-for="paragraph in paragraphs" :key="paragraph.start" class="transcript__paragraph">
        <button
          type="button"
          class="transcript__time"
          :aria-label="t('talk.transcript.playFrom', { time: formatPosition(paragraph.start) })"
          @click="emit('seek', paragraph.start)"
        >
          {{ formatPosition(paragraph.start) }}
        </button>
        <template v-for="cue in paragraph.cues" :key="cue.start">{{ cue.text }}{{ ' ' }}</template>
      </p>
    </div>
  </details>
</template>

<style scoped>
.transcript {
  border-block: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.transcript__summary {
  padding: 16px 0;
  font-size: 1.125rem;
  font-weight: 700;
  cursor: pointer;
}

.transcript__summary:focus-visible {
  outline: 3px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.transcript__language {
  margin-inline-start: 8px;
  font-size: 0.875rem;
  font-weight: 400;
  color: rgb(var(--v-theme-muted));
}

.transcript__message {
  padding-bottom: 16px;
  color: rgb(var(--v-theme-muted));
}

.transcript__text {
  max-height: 480px;
  overflow-y: auto;
  padding-bottom: 16px;
}

.transcript__paragraph {
  margin: 0 0 16px;
  line-height: 1.6;
}

.transcript__time {
  /* a comfortable target for a finger, without spreading lines apart */
  min-width: 44px;
  min-height: 32px;
  margin-inline-end: 8px;
  padding: 4px 8px;
  border: 0;
  border-radius: 4px;
  background: rgb(var(--v-theme-placeholder));
  color: inherit;
  font: inherit;
  font-size: 0.8125rem;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}

.transcript__time:hover,
.transcript__time:focus-visible {
  background: rgb(var(--v-theme-on-surface));
  color: rgb(var(--v-theme-surface));
}
</style>
