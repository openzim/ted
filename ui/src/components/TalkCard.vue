<script setup lang="ts">
import { ref } from 'vue'
import type { TalkPreview } from '@/types/zim'
import { formatDuration } from '@/utils/format'
import { thumbnailPath } from '@/utils/paths'

defineProps<{
  talk: TalkPreview
  /** title to show, when it is not the default one of the talk */
  title?: string
  /** language of that title, when known */
  titleLanguage?: string | null
}>()

// a talk may have no picture: the card then shows a plain background
const hasThumbnail = ref(true)
</script>

<template>
  <RouterLink :to="{ name: 'talk', params: { slug: talk.slug } }" class="talk-card">
    <div class="talk-card__picture">
      <img
        v-if="hasThumbnail"
        :src="thumbnailPath(talk.id)"
        alt=""
        loading="lazy"
        @error="hasThumbnail = false"
      />
      <span class="talk-card__duration">{{ formatDuration(talk.duration) }}</span>
    </div>
    <h2 class="talk-card__title" :lang="titleLanguage || undefined" dir="auto">
      {{ title ?? talk.title }}
    </h2>
    <div class="talk-card__speaker" dir="auto">{{ talk.speaker }}</div>
  </RouterLink>
</template>

<style scoped>
.talk-card {
  display: block;
  color: inherit;
  text-decoration: none;
}

.talk-card:focus-visible {
  outline: 3px solid rgb(var(--v-theme-primary));
  outline-offset: 4px;
}

.talk-card__picture {
  position: relative;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 4px;
  background: rgb(var(--v-theme-placeholder));
}

.talk-card__picture img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.25s ease;
}

.talk-card:hover .talk-card__picture img,
.talk-card:focus-visible .talk-card__picture img {
  transform: scale(1.04);
}

.talk-card__duration {
  position: absolute;
  inset-inline-end: 6px;
  bottom: 6px;
  padding: 1px 6px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.85);
  color: #fff;
  font-size: 0.75rem;
  font-weight: 700;
}

.talk-card__title {
  margin: 12px 0 0;
  font-size: 1.125rem;
  font-weight: 700;
  line-height: 1.25;
  letter-spacing: -0.01em;
}

.talk-card:hover .talk-card__title {
  text-decoration: underline;
}

.talk-card__speaker {
  margin-top: 6px;
  font-size: 0.8125rem;
  color: rgb(var(--v-theme-muted));
}

@media (prefers-reduced-motion: reduce) {
  .talk-card__picture img {
    transition: none;
  }
}
</style>
