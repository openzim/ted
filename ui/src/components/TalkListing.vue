<script setup lang="ts">
import { computed, toRef } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkFilters from '@/components/TalkFilters.vue'
import TalkGrid from '@/components/TalkGrid.vue'
import { useTalkListing, type ListScope } from '@/composables/useTalkListing'
import { useTopics } from '@/composables/useTopics'
import { useMainStore } from '@/stores/main'
import { speakerList, topicList } from '@/utils/paths'

const props = withDefaults(
  defineProps<{
    /** slug of the topic talks are restricted to, if any */
    topic?: string
    /** speaker talks are restricted to, if any */
    speaker?: { slug: string; talksCount: number }
    /** whether the reader may search, filter and sort: of little use for a few talks */
    filters?: boolean
  }>(),
  { topic: undefined, speaker: undefined, filters: true }
)

const emit = defineEmits<{
  /** The reader wants to change the language talks are listed in */
  settings: []
}>()

const { t, locale } = useI18n()
const store = useMainStore()
const { countOf } = useTopics()
const {
  choices,
  choose,
  talks,
  total,
  otherLanguages,
  titleOf,
  titleLanguage,
  listedLanguage,
  isLoading,
  isComplete,
  hasFailed,
  hasChoices,
  loadMore,
  retry
} = useTalkListing(
  toRef((): ListScope | null => {
    if (props.speaker) {
      return {
        list: speakerList(props.speaker.slug),
        count: props.speaker.talksCount,
        anyLanguage: true
      }
    }
    if (!props.topic) return null
    // the number of talks of a topic comes with topics
    const count =
      store.topics === null ? null : (store.topicsBySlug.get(props.topic)?.talksCount ?? 0)
    return { list: topicList(props.topic), count, languageCount: countOf(props.topic) }
  })
)

/** Number of talks, written the way of the reader's language (7,000 or 7 000) */
const count = computed(() => {
  if (total.value === null) return null
  try {
    return new Intl.NumberFormat(locale.value).format(total.value)
  } catch {
    return String(total.value)
  }
})

/** Name of the language talks are listed in, in that language */
const languageName = computed(() => {
  // only said when talks are left out for it
  const language = listedLanguage.value ? store.languagesByCode.get(listedLanguage.value) : null
  return language ? language.endonym || language.name : null
})

/** What tells talks are those of a language, and that other languages have more */
const languageReminder = computed(() => {
  const reminder = t('listing.inLanguage', { language: languageName.value })
  if (!otherLanguages.value) return reminder
  const more = t('listing.moreInOtherLanguages', { n: otherLanguages.value }, otherLanguages.value)
  return `${reminder} · ${more}`
})

const isEmpty = computed(() => isComplete.value && !talks.value.length)
</script>

<template>
  <section class="talk-listing" :aria-busy="isLoading" :aria-label="t('listing.label')">
    <TalkFilters v-if="filters" :choices="choices" @choose="choose" />

    <p class="talk-listing__status">
      <span class="talk-listing__count" aria-live="polite">
        <template v-if="count !== null">
          {{ total ? t('listing.count', { n: count }, total) : t('listing.none') }}
        </template>
      </span>
      <!-- talks are only those of a language: say so, and how to change it -->
      <button
        v-if="languageName"
        type="button"
        class="talk-listing__language"
        @click="emit('settings')"
      >
        {{ languageReminder }}
      </button>
    </p>

    <TalkGrid
      v-if="talks.length"
      :talks="talks"
      :title-of="titleOf"
      :title-language="titleLanguage"
      :has-more="!isComplete"
      :is-loading="isLoading"
      @more="loadMore"
    />
    <v-progress-linear v-else-if="isLoading" indeterminate color="primary" />

    <v-alert v-if="hasFailed" type="error" variant="tonal" class="talk-listing__failure">
      {{ t('app.loadFailure') }}
      <template #append>
        <v-btn variant="outlined" @click="retry">{{ t('listing.retry') }}</v-btn>
      </template>
    </v-alert>

    <!-- nothing in the language talks are listed in: other languages have some -->
    <div v-if="isEmpty && otherLanguages && languageName" class="talk-listing__empty">
      <p>{{ t('listing.emptyInLanguage', { language: languageName }) }}</p>
      <p>{{ t('listing.inOtherLanguages', { n: otherLanguages }, otherLanguages) }}</p>
      <v-btn variant="outlined" @click="emit('settings')">
        {{ t('listing.changeLanguage') }}
      </v-btn>
    </div>
    <div v-else-if="isEmpty" class="talk-listing__empty">
      <p>{{ t('listing.empty') }}</p>
      <v-btn v-if="hasChoices" variant="outlined" @click="choose({ query: '', duration: '' })">
        {{ t('listing.reset') }}
      </v-btn>
    </div>
  </section>
</template>

<style scoped>
.talk-listing__status {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 16px;
  min-height: 1.5em;
  margin: 20px 0 16px;
  font-size: 0.875rem;
  color: rgb(var(--v-theme-muted));
}

.talk-listing__language {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
  /* tall enough for a finger */
  min-height: 44px;
}

.talk-listing__language:hover,
.talk-listing__language:focus-visible {
  color: rgb(var(--v-theme-on-background));
}

.talk-listing__failure {
  margin-top: 16px;
}

.talk-listing__empty {
  padding: 48px 0;
  text-align: center;
}
</style>
