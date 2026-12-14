<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiArrowLeft, mdiMagnify } from '@mdi/js'
import TopicPills from '@/components/TopicPills.vue'
import { useTopics } from '@/composables/useTopics'
import { useMainStore } from '@/stores/main'
import type { TopicInfo } from '@/types/zim'
import { makeCollator, searchable } from '@/utils/listing'
import { topicLabel } from '@/utils/topics'

const { t } = useI18n()
const store = useMainStore()

const query = ref('')

// topics are named in English
const collator = makeCollator('en')

// topics having talks in the language talks are listed in, with how many
const { topics: listed, others } = useTopics()

function matching(topics: readonly TopicInfo[]): TopicInfo[] {
  const wanted = searchable(query.value.trim())
  return topics.filter((topic) => searchable(topic.name).includes(wanted))
}

const topics = computed(() =>
  matching(listed.value ?? []).sort((a, b) =>
    collator.compare(topicLabel(a.name), topicLabel(b.name))
  )
)

/** Number of topics which would be listed, were talks listed in all languages */
const nbOthers = computed(() => matching(others.value).length)
</script>

<template>
  <v-container class="page">
    <!-- as pages of topics lead back here, this one leads back to all talks -->
    <RouterLink :to="{ name: 'home' }" class="page__back">
      <v-icon :icon="mdiArrowLeft" size="small" />
      {{ t('listing.all') }}
    </RouterLink>

    <header class="page__header">
      <h1 class="page__title">{{ t('topics.title') }}</h1>
      <p class="page__lead" aria-live="polite">
        {{
          topics.length ? t('topics.count', { n: topics.length }, topics.length) : t('topics.none')
        }}
      </p>
    </header>

    <v-text-field
      v-model="query"
      class="topics__search"
      :label="t('topics.search')"
      :prepend-inner-icon="mdiMagnify"
      type="search"
      variant="outlined"
      density="comfortable"
      bg-color="surface"
      hide-details
      clearable
      @click:clear="query = ''"
    />

    <v-progress-linear v-if="listed === null" indeterminate color="primary" />
    <TopicPills v-else-if="topics.length" :topics="topics" counts />
    <p v-else-if="!nbOthers" class="text-center py-12">{{ t('topics.empty') }}</p>

    <!-- topics are only those of a language: say so, and how to change it -->
    <p v-if="nbOthers" class="topics__others">
      {{ t('topics.otherLanguages', { n: nbOthers }, nbOthers) }}
      <button type="button" class="topics__language" @click="store.isSettingsOpen = true">
        {{ t('listing.changeLanguage') }}
      </button>
    </p>
  </v-container>
</template>

<style scoped>
.topics__search {
  max-width: 420px;
  margin: 0 auto 32px;
}

.topics__others {
  margin: 32px 0 0;
  color: rgb(var(--v-theme-muted));
  font-size: 0.875rem;
  text-align: center;
}

.topics__language {
  /* tall enough for a finger */
  min-height: 44px;
  padding: 0 4px;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.topics__language:hover,
.topics__language:focus-visible {
  color: rgb(var(--v-theme-on-background));
}

.page :deep(.topic-pills) {
  justify-content: center;
}
</style>
