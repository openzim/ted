<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkCard from '@/components/TalkCard.vue'
import type { TalkPreview } from '@/types/zim'

const props = defineProps<{
  talks: TalkPreview[]
  titleOf: (talk: TalkPreview) => string
  /** language of the titles, when they are all in the same one */
  titleLanguage?: string | null
  /** whether more talks can be asked for */
  hasMore: boolean
  /** whether more talks are on their way */
  isLoading: boolean
}>()

const emit = defineEmits<{
  /** The reader is coming close to the end of what is shown */
  more: []
}>()

const { t } = useI18n()

// More talks are asked for as the reader comes close to the end of the list.
// The button stays for readers whose browser cannot tell, and for keyboard users.
const sentinel = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null

watch(
  sentinel,
  (element) => {
    observer?.disconnect()
    observer = null
    if (!element || typeof IntersectionObserver === 'undefined') return
    observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) emit('more')
      },
      { rootMargin: '600px 0px' }
    )
    observer.observe(element)
  },
  { immediate: true }
)

// An observer only tells about changes: on a tall screen the end of the list may
// still be in sight once talks were added. Look again.
watch(
  () => [props.talks.length, props.isLoading],
  async () => {
    if (props.isLoading) return
    await nextTick()
    if (observer && sentinel.value) {
      observer.unobserve(sentinel.value)
      observer.observe(sentinel.value)
    }
  }
)

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div>
    <ul class="talk-grid">
      <li v-for="talk in talks" :key="talk.id">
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
      <v-btn variant="outlined" :loading="isLoading" @click="emit('more')">
        {{ t('listing.showMore') }}
      </v-btn>
    </div>
  </div>
</template>

<style scoped>
.talk-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 32px 20px;
  margin: 0;
  padding: 0;
  list-style: none;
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
