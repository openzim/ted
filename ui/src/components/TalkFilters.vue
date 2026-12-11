<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiMagnify } from '@mdi/js'
import type { ListingChoices } from '@/composables/useTalkListing'
import { useMainStore } from '@/stores/main'
import { DURATIONS, SORTS } from '@/utils/listing'

/** Milliseconds without typing before the list follows the search field */
const SEARCH_DELAY = 250

const props = defineProps<{ choices: ListingChoices }>()
const emit = defineEmits<{ choose: [patch: Partial<ListingChoices>] }>()

const { t } = useI18n()
const store = useMainStore()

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

// U+2068 and U+2069 isolate the name: the count stays on the same side of a
// name written right to left as of the others
const languageItems = computed(() =>
  (store.config?.languages ?? []).map((language) => ({
    value: language.code,
    // readers look for their language under its own name
    title: `\u2068${language.endonym || language.name}\u2069 (${language.talksCount})`
  }))
)

// The language menu holds the name of the language chosen. What the reader
// types must replace it, not be appended to it: the name is selected whenever
// the field is entered, clicked or tapped. Nobody edits the name of a language.
function selectLanguageText(event?: Event) {
  const target = (event?.target ?? document.activeElement) as HTMLInputElement | null
  if (target?.tagName === 'INPUT') target.select()
}

// a ZIM in one language has nothing to choose from
const hasLanguages = computed(() => (store.config?.languages.length ?? 0) > 1)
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
    <v-autocomplete
      v-if="hasLanguages"
      class="talk-filters__select talk-filters__select--language"
      :model-value="choices.language || null"
      :items="languageItems"
      :label="t('listing.language.label')"
      :placeholder="t('listing.language.any')"
      persistent-placeholder
      variant="outlined"
      density="comfortable"
      bg-color="surface"
      hide-details
      auto-select-first
      clearable
      @update:focused="(focused: boolean) => focused && selectLanguageText()"
      @click="selectLanguageText"
      @update:model-value="emit('choose', { language: $event ?? '' })"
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

.talk-filters__select--language {
  flex: 1 1 200px;
}

/* on a phone: the search, then two menus side by side, then the language */
@media (max-width: 600px) {
  .talk-filters__select {
    flex: 1 1 40%;
    min-width: 0;
  }

  .talk-filters__select--language {
    order: 1;
    flex-basis: 100%;
  }
}
</style>
