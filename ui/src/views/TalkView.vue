<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useMainStore } from '@/stores/main'
import type { TalkDetail } from '@/types/zim'
import { formatMonth } from '@/utils/format'
import { zimUrl } from '@/utils/paths'

const props = defineProps<{ slug: string }>()

const { t, locale } = useI18n()
const store = useMainStore()

const talk = ref<TalkDetail | null>(null)
const state = ref<'loading' | 'ready' | 'missing'>('loading')

watch(
  () => props.slug,
  async (slug) => {
    state.value = 'loading'
    talk.value = null
    try {
      const fetched = await store.fetchTalk(slug)
      // the reader may have moved on to another talk while this one was coming
      if (slug !== props.slug) return
      talk.value = fetched
      state.value = 'ready'
    } catch (error) {
      if (slug !== props.slug) return
      console.error(`Failed to load talk ${slug}:`, error)
      state.value = 'missing'
    }
  },
  { immediate: true }
)

/** Language the talk is presented in: the reader's when the talk has it */
const language = computed(() => {
  if (!talk.value) return null
  const wanted = locale.value.toLowerCase()
  return wanted in talk.value.translations ? wanted : talk.value.defaultLanguage
})

const translation = computed(() =>
  talk.value && language.value ? talk.value.translations[language.value] : null
)

const videoType = computed(() => `video/${store.config?.videoFormat ?? 'webm'}`)
</script>

<template>
  <v-container class="talk py-8">
    <v-progress-linear v-if="state === 'loading'" indeterminate color="primary" />
    <div v-else-if="state === 'missing' || !talk || !translation" class="text-center py-16">
      <h1 class="text-h5 mb-6">{{ t('talk.notFound') }}</h1>
      <v-btn color="primary" :to="{ name: 'home' }">{{ t('notFound.backHome') }}</v-btn>
    </div>
    <article v-else>
      <video
        :key="talk.id"
        class="talk__video"
        controls
        playsinline
        preload="metadata"
        :autoplay="store.config?.autoplay"
        :poster="talk.thumbnailPath ? zimUrl(talk.thumbnailPath) : undefined"
      >
        <source :src="zimUrl(talk.videoPath)" :type="videoType" />
        <track
          v-for="subtitle in talk.subtitles"
          :key="subtitle.code"
          kind="subtitles"
          :src="zimUrl(subtitle.path)"
          :srclang="subtitle.code"
          :label="subtitle.name"
        />
      </video>

      <p class="talk__speaker" dir="auto">{{ talk.speaker }}</p>
      <!-- what comes from TED is not in the language of the interface -->
      <h1 class="talk__title" :lang="language ?? undefined" dir="auto">
        {{ translation.title }}
      </h1>
      <p class="talk__meta">
        <span v-if="talk.event">{{ talk.event }}</span>
        <span v-if="talk.event && talk.publishedAt"> · </span>
        <span v-if="talk.publishedAt">{{ formatMonth(talk.publishedAt, locale) }}</span>
      </p>
      <p class="talk__description" :lang="language ?? undefined" dir="auto">
        {{ translation.description }}
      </p>

      <section
        v-for="(speaker, index) in talk.speakers"
        :key="index"
        class="talk__speaker-card"
        dir="auto"
      >
        <img
          v-if="speaker.photoPath"
          :src="zimUrl(speaker.photoPath)"
          alt=""
          class="talk__speaker-photo"
        />
        <div>
          <div class="font-weight-bold">{{ speaker.name }}</div>
          <div class="talk__speaker-role">{{ speaker.description }}</div>
          <p v-if="speaker.bio" class="mt-2 mb-0">{{ speaker.bio }}</p>
        </div>
      </section>
    </article>
  </v-container>
</template>

<style scoped>
.talk {
  max-width: 960px;
}

.talk__video {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  border-radius: 8px;
  background: #000;
}

.talk__speaker {
  margin: 24px 0 4px;
  color: rgba(var(--v-theme-on-background), 0.7);
}

.talk__title {
  font-size: 2rem;
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: -0.02em;
}

.talk__meta {
  margin: 8px 0 16px;
  font-size: 0.875rem;
  color: rgba(var(--v-theme-on-background), 0.7);
}

.talk__description {
  font-size: 1.0625rem;
  line-height: 1.6;
}

.talk__speaker-card {
  display: flex;
  gap: 16px;
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.talk__speaker-photo {
  flex: none;
  width: 72px;
  height: 72px;
  border-radius: 50%;
  object-fit: cover;
}

.talk__speaker-role {
  font-size: 0.875rem;
  color: rgba(var(--v-theme-on-background), 0.7);
}

@media (max-width: 600px) {
  .talk__title {
    font-size: 1.5rem;
  }
}
</style>
