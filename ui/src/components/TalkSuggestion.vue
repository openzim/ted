<script setup lang="ts">
import { ref } from 'vue'
import type { TalkPreview } from '@/types/zim'
import { formatDuration } from '@/utils/format'
import { thumbnailPath } from '@/utils/paths'

/** A talk suggested next to another one: a small picture beside its title */
defineProps<{
  talk: TalkPreview
  title: string
  /** language of that title, when known */
  titleLanguage?: string | null
}>()

const hasThumbnail = ref(true)
</script>

<template>
  <RouterLink :to="{ name: 'talk', params: { slug: talk.slug } }" class="suggestion">
    <div class="suggestion__picture">
      <img
        v-if="hasThumbnail"
        :src="thumbnailPath(talk.id)"
        alt=""
        loading="lazy"
        @error="hasThumbnail = false"
      />
      <span class="suggestion__duration">{{ formatDuration(talk.duration) }}</span>
    </div>
    <div class="suggestion__text">
      <h3 class="suggestion__title" :lang="titleLanguage || undefined" dir="auto">{{ title }}</h3>
      <div class="suggestion__speaker" dir="auto">{{ talk.speaker }}</div>
    </div>
  </RouterLink>
</template>

<style scoped>
.suggestion {
  display: flex;
  gap: 12px;
  color: inherit;
  text-decoration: none;
}

.suggestion:focus-visible {
  outline: 3px solid rgb(var(--v-theme-primary));
  outline-offset: 4px;
}

.suggestion__picture {
  position: relative;
  flex: none;
  width: 168px;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 4px;
  background: rgb(var(--v-theme-placeholder));
}

.suggestion__picture img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.suggestion__duration {
  position: absolute;
  inset-inline-end: 4px;
  bottom: 4px;
  padding: 0 5px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.85);
  color: #fff;
  font-size: 0.6875rem;
  font-weight: 700;
}

.suggestion__text {
  min-width: 0;
}

.suggestion__title {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 700;
  line-height: 1.3;
}

.suggestion:hover .suggestion__title {
  text-decoration: underline;
}

.suggestion__speaker {
  margin-top: 4px;
  font-size: 0.8125rem;
  color: rgb(var(--v-theme-muted));
}

@media (max-width: 420px) {
  .suggestion__picture {
    width: 128px;
  }
}
</style>
