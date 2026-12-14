<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkListing from '@/components/TalkListing.vue'
import TopicPills from '@/components/TopicPills.vue'
import { useTopics } from '@/composables/useTopics'
import { useMainStore } from '@/stores/main'

/** Number of topics offered on the home page, the most used ones */
const NB_POPULAR_TOPICS = 14

const { t } = useI18n()
const store = useMainStore()

const playlist = computed(() => store.config?.playlist ?? null)
// those having talks in the language talks are listed in: none leads nowhere
const { topics } = useTopics()
const popularTopics = computed(() => (topics.value ?? []).slice(0, NB_POPULAR_TOPICS))
</script>

<template>
  <v-container class="page">
    <header class="page__header">
      <h1 class="page__title" dir="auto">{{ playlist?.title ?? store.config?.title }}</h1>
      <p v-if="playlist?.description ?? store.config?.description" class="page__lead" dir="auto">
        {{ playlist?.description ?? store.config?.description }}
      </p>
    </header>

    <nav v-if="popularTopics.length > 1" class="home__topics" :aria-label="t('topics.title')">
      <TopicPills :topics="popularTopics" />
      <RouterLink
        v-if="(store.topics?.length ?? 0) > popularTopics.length"
        :to="{ name: 'topics' }"
        class="home__all-topics"
      >
        {{ t('topics.seeAll') }}
      </RouterLink>
    </nav>

    <TalkListing @settings="store.isSettingsOpen = true" />
  </v-container>
</template>

<style scoped>
.home__topics {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  margin-bottom: 40px;
}

.home__topics :deep(.topic-pills) {
  justify-content: center;
}

.home__all-topics {
  color: inherit;
  font-weight: 600;
}
</style>
