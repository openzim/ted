<script setup lang="ts">
import { ref } from 'vue'
import type { TalkPreview } from '@/types/zim'
import { formatDuration } from '@/utils/format'
import { thumbnailPath } from '@/utils/paths'

defineProps<{ talk: TalkPreview }>()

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
    <div class="talk-card__speaker">{{ talk.speaker }}</div>
    <div class="talk-card__title">{{ talk.title }}</div>
  </RouterLink>
</template>

<style scoped>
.talk-card {
  display: block;
  color: inherit;
  text-decoration: none;
}

.talk-card__picture {
  position: relative;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 8px;
  background: rgb(var(--v-theme-surface-variant));
}

.talk-card__picture img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.2s ease;
}

.talk-card:hover .talk-card__picture img,
.talk-card:focus-visible .talk-card__picture img {
  transform: scale(1.04);
}

.talk-card__duration {
  position: absolute;
  inset-inline-end: 8px;
  bottom: 8px;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.8);
  color: #fff;
  font-size: 0.75rem;
  font-weight: 600;
}

.talk-card__speaker {
  margin-top: 12px;
  font-size: 0.875rem;
  color: rgba(var(--v-theme-on-background), 0.7);
}

.talk-card__title {
  margin-top: 2px;
  font-size: 1.0625rem;
  font-weight: 700;
  line-height: 1.3;
}

.talk-card:hover .talk-card__title {
  text-decoration: underline;
}
</style>
