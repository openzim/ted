<script setup lang="ts">
import type { TopicInfo } from '@/types/zim'
import { topicLabel } from '@/utils/topics'

defineProps<{
  topics: TopicInfo[]
  /** whether to tell how many talks each topic has */
  counts?: boolean
}>()
</script>

<template>
  <ul class="topic-pills">
    <li v-for="topic in topics" :key="topic.slug">
      <RouterLink :to="{ name: 'topic', params: { slug: topic.slug } }" class="topic-pill">
        {{ topicLabel(topic.name) }}
        <span v-if="counts" class="topic-pill__count">{{ topic.talksCount }}</span>
      </RouterLink>
    </li>
  </ul>
</template>

<style scoped>
.topic-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.topic-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  border: 1px solid rgba(var(--v-border-color), 0.2);
  border-radius: 999px;
  background: rgb(var(--v-theme-surface));
  color: inherit;
  font-size: 0.9375rem;
  font-weight: 600;
  line-height: 1.3;
  text-decoration: none;
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}

.topic-pill:focus-visible {
  border-color: rgb(var(--v-theme-on-surface));
  background: rgb(var(--v-theme-on-surface));
  color: rgb(var(--v-theme-surface));
}

/* not on touch screens, where a pill would stay highlighted once tapped */
@media (hover: hover) {
  .topic-pill:hover {
    border-color: rgb(var(--v-theme-on-surface));
    background: rgb(var(--v-theme-on-surface));
    color: rgb(var(--v-theme-surface));
  }
}

.topic-pill__count {
  font-size: 0.8125rem;
  font-weight: 400;
  opacity: 0.7;
}
</style>
