<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkPlayer from '@/components/TalkPlayer.vue'
import TalkSuggestion from '@/components/TalkSuggestion.vue'
import TalkTranscript from '@/components/TalkTranscript.vue'
import TopicPills from '@/components/TopicPills.vue'
import { findLocale } from '@/plugins/i18n'
import { useMainStore } from '@/stores/main'
import type { TalkDetail } from '@/types/zim'
import { formatCompact, formatMonth } from '@/utils/format'
import { zimUrl } from '@/utils/paths'
import { suggestTalks } from '@/utils/related'

/** Number of talks suggested after a talk */
const NB_SUGGESTIONS = 8

const props = defineProps<{ slug: string }>()

const { t, locale } = useI18n()
const store = useMainStore()

const talk = ref<TalkDetail | null>(null)
const state = ref<'loading' | 'ready' | 'missing'>('loading')
const player = ref<InstanceType<typeof TalkPlayer> | null>(null)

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

/**
 * Language the talk is presented in: the one the reader chose for a previous
 * talk if this one has it, else the language of the interface, else the default
 * language of the talk.
 */
const language = computed(() => {
  if (!talk.value) return null
  const available = Object.keys(talk.value.translations)
  const chosen = store.talkLanguage
  if (chosen && available.includes(chosen)) return chosen
  return findLocale([locale.value], available) ?? talk.value.defaultLanguage
})

const translation = computed(() =>
  talk.value && language.value ? talk.value.translations[language.value] : null
)

/** Languages the reader can read about the talk in, under their own name */
const languageItems = computed(() => {
  if (!talk.value) return []
  const names = new Map<string, string>()
  for (const item of store.config?.languages ?? []) {
    names.set(item.code, item.endonym || item.name)
  }
  return Object.keys(talk.value.translations).map((code) => ({
    value: code,
    title: names.get(code) ?? code
  }))
})

function chooseLanguage(code: string | null) {
  if (code) store.talkLanguage = code
}

// What the reader types in the menu of languages replaces the name it holds,
// instead of being appended to it
function selectLanguageText(event?: Event) {
  const target = (event?.target ?? document.activeElement) as HTMLInputElement | null
  if (target?.tagName === 'INPUT') target.select()
}

function subtitleIn(code: string | null) {
  return talk.value?.subtitles.find((subtitle) => subtitle.code === code) ?? null
}

/** Subtitles are shown from the start to who reads in another language than spoken */
const defaultSubtitle = computed(() =>
  language.value && language.value !== talk.value?.audioLanguage && subtitleIn(language.value)
    ? language.value
    : undefined
)

/** Transcript in the language the talk is read in, else in the one it is given in */
const transcript = computed(
  () => subtitleIn(language.value) ?? subtitleIn(talk.value?.audioLanguage ?? null)
)

const videoType = computed(() => `video/${store.config?.videoFormat ?? 'webm'}`)

const topics = computed(() =>
  (talk.value?.topics ?? []).map((topic) => ({ ...topic, talksCount: 0 }))
)

const suggestions = computed(() => {
  if (!talk.value || !store.talks) return []
  return suggestTalks(
    { slug: talk.value.slug, topics: talk.value.topics.map((topic) => topic.slug) },
    talk.value.related,
    store.talks,
    NB_SUGGESTIONS
  )
})

// suggested talks are titled in the language the talk is read in
watch(
  language,
  (code) => {
    if (code) store.fetchTitles(code)
  },
  { immediate: true }
)

/** Plays the talk from a position of its transcript */
function seek(position: number) {
  const media = player.value?.media as (HTMLElement & Partial<HTMLMediaElement>) | null | undefined
  if (!media) return
  media.currentTime = position
  // playing may be refused, e.g. before the reader ever touched the page
  Promise.resolve(media.play?.()).catch(() => {})
  media.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
}

// readers list their history and tabs by title of page
watch(
  translation,
  (value) => {
    const zimTitle = store.config?.title ?? ''
    document.title = value ? `${value.title} · ${zimTitle}` : zimTitle
  },
  { immediate: true }
)
onBeforeUnmount(() => {
  document.title = store.config?.title ?? ''
})
</script>

<template>
  <v-container class="page talk">
    <v-progress-linear v-if="state === 'loading'" indeterminate color="primary" />
    <div v-else-if="state === 'missing' || !talk || !translation" class="text-center py-16">
      <h1 class="page__title mb-6">{{ t('talk.notFound') }}</h1>
      <v-btn color="primary" :to="{ name: 'home' }">{{ t('notFound.backHome') }}</v-btn>
    </div>
    <div v-else class="talk__layout">
      <article class="talk__main">
        <TalkPlayer
          ref="player"
          :src="zimUrl(talk.videoPath)"
          :type="videoType"
          :poster="talk.thumbnailPath ? zimUrl(talk.thumbnailPath) : undefined"
          :subtitles="talk.subtitles"
          :autoplay="store.config?.autoplay"
          :title="translation.title"
          :default-subtitle="defaultSubtitle"
        />

        <!-- what comes from TED is not in the language of the interface -->
        <h1 class="talk__title" :lang="language ?? undefined" dir="auto">
          {{ translation.title }}
        </h1>
        <ul class="talk__meta">
          <li v-if="talk.views">
            {{ t('talk.views', { count: formatCompact(talk.views, locale) }) }}
          </li>
          <li v-if="talk.speaker" dir="auto">{{ talk.speaker }}</li>
          <li v-if="talk.event" dir="auto">{{ talk.event }}</li>
          <li v-if="talk.publishedAt">{{ formatMonth(talk.publishedAt, locale) }}</li>
        </ul>

        <v-autocomplete
          v-if="languageItems.length > 1"
          class="talk__language"
          :model-value="language"
          :items="languageItems"
          :label="t('talk.language')"
          variant="outlined"
          density="compact"
          bg-color="surface"
          hide-details
          auto-select-first
          @update:focused="(focused: boolean) => focused && selectLanguageText()"
          @click="selectLanguageText"
          @update:model-value="chooseLanguage"
        />

        <p class="talk__description" :lang="language ?? undefined" dir="auto">
          {{ translation.description }}
        </p>

        <nav v-if="topics.length" class="talk__section" :aria-label="t('talk.topics')">
          <TopicPills :topics="topics" />
        </nav>

        <section v-if="talk.speakers.length" class="talk__section">
          <h2 class="talk__heading">
            {{ t('talk.aboutSpeaker', talk.speakers.length) }}
          </h2>
          <div
            v-for="(speaker, index) in talk.speakers"
            :key="index"
            class="talk__speaker"
            dir="auto"
          >
            <img
              v-if="speaker.photoPath"
              :src="zimUrl(speaker.photoPath)"
              alt=""
              class="talk__speaker-photo"
            />
            <div>
              <div class="talk__speaker-name">{{ speaker.name }}</div>
              <div class="talk__speaker-role">{{ speaker.description }}</div>
              <p v-if="speaker.bio" class="talk__speaker-bio">{{ speaker.bio }}</p>
            </div>
          </div>
        </section>

        <TalkTranscript
          v-if="transcript"
          class="talk__section"
          :subtitle="transcript"
          @seek="seek"
        />
      </article>

      <aside v-if="suggestions.length" class="talk__aside">
        <h2 class="talk__heading">{{ t('talk.watchNext') }}</h2>
        <ul class="talk__suggestions">
          <li v-for="item in suggestions" :key="item.id">
            <TalkSuggestion
              :talk="item"
              :title="store.titleOf(item, language)"
              :title-language="language && item.languages.includes(language) ? language : null"
            />
          </li>
        </ul>
      </aside>
    </div>
  </v-container>
</template>

<style scoped>
.talk__layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 40px;
}

@media (min-width: 1100px) {
  .talk__layout {
    grid-template-columns: minmax(0, 1fr) 360px;
  }
}

.talk__title {
  margin-top: 20px;
  font-size: clamp(1.5rem, 1.1rem + 1.6vw, 2.125rem);
  font-weight: 500;
  line-height: 1.2;
  letter-spacing: -0.02em;
}

.talk__meta {
  display: flex;
  flex-wrap: wrap;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
  font-size: 0.9375rem;
  color: rgb(var(--v-theme-muted));
}

.talk__meta li:not(:last-child)::after {
  content: '|';
  margin-inline: 8px;
  opacity: 0.5;
}

.talk__language {
  max-width: 280px;
  margin-top: 20px;
}

.talk__description {
  margin: 20px 0 0;
  font-size: 1.0625rem;
  line-height: 1.6;
}

.talk__section {
  margin-top: 32px;
}

.talk__heading {
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  font-size: 1.25rem;
  font-weight: 700;
}

.talk__speaker {
  display: flex;
  gap: 16px;
}

.talk__speaker + .talk__speaker {
  margin-top: 24px;
}

.talk__speaker-photo {
  flex: none;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  object-fit: cover;
}

.talk__speaker-name {
  font-weight: 700;
}

.talk__speaker-role {
  font-size: 0.875rem;
  color: rgb(var(--v-theme-muted));
}

.talk__speaker-bio {
  margin: 8px 0 0;
  line-height: 1.5;
}

.talk__suggestions {
  display: grid;
  gap: 16px;
  margin: 0;
  padding: 0;
  list-style: none;
}

/* suggestions sit side by side where there is room below the talk */
@media (min-width: 700px) and (max-width: 1099px) {
  .talk__suggestions {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
