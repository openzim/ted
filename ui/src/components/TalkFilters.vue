<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiMagnify } from '@mdi/js'
import type { ListingChoices } from '@/composables/useTalkListing'
import { DURATIONS, SORTS } from '@/utils/listing'

/** Milliseconds without typing before the list follows the search field */
const SEARCH_DELAY = 250

const props = defineProps<{ choices: ListingChoices }>()
const emit = defineEmits<{ choose: [patch: Partial<ListingChoices>] }>()

const { t } = useI18n()

// The search field has a life of its own between two updates of the list
const query = ref(props.choices.query)
let pending: ReturnType<typeof setTimeout> | undefined

watch(
  () => props.choices.query,
  (value) => {
    if (value !== query.value.trim()) query.value = value
  }
)

function onQueryInput(value: string | null) {
  query.value = value ?? ''
  clearTimeout(pending)
  pending = setTimeout(() => emit('choose', { query: query.value.trim() }), SEARCH_DELAY)
}

onBeforeUnmount(() => clearTimeout(pending))

const sortItems = computed(() =>
  SORTS.map((value) => ({ value, title: t(`listing.sort.${value}`) }))
)

const durationItems = computed(() => [
  { value: '', title: t('listing.duration.any') },
  ...Object.keys(DURATIONS).map((value) => ({
    value,
    title: t(`listing.duration.${value.replace('+', 'plus')}`)
  }))
])
</script>

<template>
  <form class="talk-filters" role="search" :aria-label="t('listing.filters')" @submit.prevent>
    <v-text-field
      class="talk-filters__search"
      :model-value="query"
      :label="t('listing.search')"
      :prepend-inner-icon="mdiMagnify"
      type="search"
      variant="outlined"
      density="comfortable"
      bg-color="surface"
      hide-details
      clearable
      @update:model-value="onQueryInput"
    />
    <v-select
      class="talk-filters__select"
      :model-value="choices.sort"
      :items="sortItems"
      :label="t('listing.sort.label')"
      variant="outlined"
      density="comfortable"
      bg-color="surface"
      hide-details
      @update:model-value="emit('choose', { sort: $event })"
    />
    <v-select
      class="talk-filters__select"
      :model-value="choices.duration"
      :items="durationItems"
      :label="t('listing.duration.label')"
      variant="outlined"
      density="comfortable"
      bg-color="surface"
      hide-details
      @update:model-value="emit('choose', { duration: $event })"
    />
  </form>
</template>

<style scoped>
.talk-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.talk-filters__search {
  flex: 2 1 280px;
}

.talk-filters__select {
  flex: 1 1 150px;
}

/* on a phone: the search, then the two menus side by side */
@media (max-width: 600px) {
  .talk-filters__select {
    flex: 1 1 40%;
    min-width: 0;
  }
}
</style>
