<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkCard from '@/components/TalkCard.vue'
import type { TalkPreview } from '@/types/zim'

/** Talks added each time the reader reaches the end of the list */
const BATCH_SIZE = 24

const props = defineProps<{
  talks: TalkPreview[]
  titleOf: (talk: TalkPreview) => string
  /** language of the titles, when they are all in the same one */
  titleLanguage?: string | null
}>()

const { t } = useI18n()

// How many talks are shown is remembered in the entry of the browser's history:
// a reader coming back to a list finds it as long as it was, hence at the same
// scroll position, even after a reload. Any other visit starts from the top.
function rememberedCount(): number {
  const count = Number(window.history.state?.shownTalks)
  return Number.isInteger(count) && count > BATCH_SIZE ? count : BATCH_SIZE
}

const shown = ref(rememberedCount())
const visibleTalks = computed(() => props.talks.slice(0, shown.value))
const hasMore = computed(() => shown.value < props.talks.length)

watch(shown, (count) => {
  window.history.replaceState({ ...window.history.state, shownTalks: count }, '')
})

// another list: start again from its beginning
watch(
  () => props.talks,
  (talks, previous) => {
    if (previous && talks !== previous) shown.value = BATCH_SIZE
  }
)

// Talks are added as the reader comes close to the end of the list. The button
// stays for readers whose browser cannot tell, and for keyboard users.
const sentinel = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null

async function showMore() {
  shown.value = Math.min(shown.value + BATCH_SIZE, props.talks.length)
  // An observer only tells about changes: on a tall screen the end of the list
  // may still be in sight once the batch is there. Look again.
  await nextTick()
  if (observer && sentinel.value) {
    observer.unobserve(sentinel.value)
    observer.observe(sentinel.value)
  }
}

watch(
  sentinel,
  (element) => {
    observer?.disconnect()
    observer = null
    if (!element || typeof IntersectionObserver === 'undefined') return
    observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) showMore()
      },
      { rootMargin: '600px 0px' }
    )
    observer.observe(element)
  },
  { immediate: true }
)

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div>
    <ul class="talk-grid">
      <li v-for="talk in visibleTalks" :key="talk.id">
        <!-- a talk which is not available in the language of titles shows its own -->
        <TalkCard
          :talk="talk"
          :title="titleOf(talk)"
          :title-language="
            titleLanguage && talk.languages.includes(titleLanguage) ? titleLanguage : null
          "
        />
      </li>
    </ul>
    <div v-if="hasMore" ref="sentinel" class="talk-grid__more">
      <v-btn variant="outlined" @click="showMore">{{ t('listing.showMore') }}</v-btn>
    </div>
  </div>
</template>

<style scoped>
.talk-grid {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 32px 20px;
}

.talk-grid__more {
  display: flex;
  justify-content: center;
  padding: 32px 0 8px;
}

@media (max-width: 600px) {
  .talk-grid {
    grid-template-columns: 1fr;
    gap: 28px;
  }
}
</style>
