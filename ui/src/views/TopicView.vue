<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiArrowLeft } from '@mdi/js'
import TalkListing from '@/components/TalkListing.vue'
import { useMainStore } from '@/stores/main'
import { topicLabel } from '@/utils/topics'

const props = defineProps<{ slug: string }>()

const { t } = useI18n()
const store = useMainStore()

const topic = computed(() => store.topicsBySlug.get(props.slug) ?? null)
const isUnknown = computed(() => store.topics !== null && topic.value === null)
</script>

<template>
  <v-container class="page">
    <RouterLink v-if="!isUnknown" :to="{ name: 'topics' }" class="topic__back">
      <v-icon :icon="mdiArrowLeft" size="small" class="topic__back-icon" />
      {{ t('topics.all') }}
    </RouterLink>

    <div v-if="isUnknown" class="text-center py-16">
      <h1 class="page__title mb-6">{{ t('topics.notFound') }}</h1>
      <v-btn color="primary" :to="{ name: 'topics' }">{{ t('topics.all') }}</v-btn>
    </div>
    <template v-else>
      <header class="page__header">
        <h1 class="page__title">{{ topic ? topicLabel(topic.name) : '' }}</h1>
      </header>
      <!-- a list per topic: choices made for a topic do not leak to another -->
      <TalkListing :key="slug" :topic="slug" @settings="store.isSettingsOpen = true" />
    </template>
  </v-container>
</template>

<style scoped>
.topic__back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: inherit;
  font-size: 0.875rem;
  font-weight: 600;
  text-decoration: none;
}

.topic__back:hover {
  text-decoration: underline;
}

/* the arrow points the other way in right-to-left languages */
[dir='rtl'] .topic__back-icon {
  transform: scaleX(-1);
}
</style>
