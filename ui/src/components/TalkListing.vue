<script setup lang="ts">
import { computed, toRef } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkFilters from '@/components/TalkFilters.vue'
import TalkGrid from '@/components/TalkGrid.vue'
import { useTalkListing } from '@/composables/useTalkListing'
import { useMainStore } from '@/stores/main'

const props = defineProps<{
  /** slug of the topic talks are restricted to, if any */
  topic?: string
}>()

const { t, locale } = useI18n()
const store = useMainStore()
const { choices, choose, talks, titleOf, titleLanguage, hasChoices } = useTalkListing(
  toRef(() => props.topic ?? '')
)

const isLoading = computed(() => store.talks === null)

/** Number of talks, written the way of the reader's language (7,000 or 7 000) */
const count = computed(() => {
  try {
    return new Intl.NumberFormat(locale.value).format(talks.value.length)
  } catch {
    return String(talks.value.length)
  }
})
</script>

<template>
  <section class="talk-listing" :aria-busy="isLoading" :aria-label="t('listing.label')">
    <TalkFilters :choices="choices" @choose="choose" />
    <v-progress-linear v-if="isLoading" class="mt-8" indeterminate color="primary" />
    <template v-else>
      <p class="talk-listing__count" aria-live="polite">
        {{ talks.length ? t('listing.count', { n: count }, talks.length) : t('listing.none') }}
      </p>
      <TalkGrid
        v-if="talks.length"
        :talks="talks"
        :title-of="titleOf"
        :title-language="titleLanguage"
      />
      <div v-else class="talk-listing__empty">
        <p>{{ t('listing.empty') }}</p>
        <v-btn
          v-if="hasChoices"
          variant="outlined"
          @click="choose({ query: '', language: '', duration: '' })"
        >
          {{ t('listing.reset') }}
        </v-btn>
      </div>
    </template>
  </section>
</template>

<style scoped>
.talk-listing__count {
  margin: 20px 0 16px;
  font-size: 0.875rem;
  color: rgb(var(--v-theme-muted));
}

.talk-listing__empty {
  padding: 48px 0;
  text-align: center;
}
</style>
