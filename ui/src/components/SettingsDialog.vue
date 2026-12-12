<script setup lang="ts">
import { computed, nextTick, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiClose } from '@mdi/js'
import { availableLocales, localeName, setLocale } from '@/plugins/i18n'
import { ALL, AUTO, OFF, useMainStore } from '@/stores/main'
import { searchable } from '@/utils/listing'

/**
 * Preferences of the reader, which hold for all talks: the language talks are
 * listed and presented in, and subtitles. Both follow the language of the
 * reader unless told otherwise, so most readers never come here.
 *
 * Lists of languages are long (TED has a hundred of them): entries are sized
 * for fingers, and can be searched (#236).
 */
const { t, locale } = useI18n()
const store = useMainStore()

// U+2068 and U+2069 isolate the name: what follows a name written right to
// left stays on the same side as for the others
function languageItems(withCount: boolean) {
  return (store.config?.languages ?? []).map((language) => {
    const name = `⁨${language.endonym || language.name}⁩`
    return {
      value: language.code,
      // readers look for their language under its own name
      title: withCount ? `${name} (${language.talksCount})` : name,
      // and may type its name in English, or its code
      search: searchable(`${language.endonym} ${language.name} ${language.code}`)
    }
  })
}

const talkLanguageItems = computed(() => [
  { value: AUTO, title: t('settings.talkLanguage.auto'), search: '' },
  { value: ALL, title: t('settings.talkLanguage.all'), search: '' },
  ...languageItems(true)
])

const subtitlesItems = computed(() => [
  { value: AUTO, title: t('settings.subtitles.auto'), search: '' },
  { value: OFF, title: t('settings.subtitles.off'), search: '' },
  ...languageItems(false)
])

const interfaceItems = computed(() =>
  availableLocales
    .map((code) => ({ value: code, title: localeName(code) }))
    .sort((a, b) => a.title.localeCompare(b.title))
)

/** Whether an entry of a list of languages is what the reader types */
function matches(_value: string, query: string, item?: { raw: { title: string; search: string } }) {
  if (!item) return false
  const wanted = searchable(query)
  return searchable(item.raw.title).includes(wanted) || item.raw.search.includes(wanted)
}

// A language chosen while reading another ZIM may not exist in this one: the
// setting then works as the automatic one, and is shown as such
const talkLanguage = computed(() =>
  talkLanguageItems.value.some((item) => item.value === store.settings.talkLanguage)
    ? store.settings.talkLanguage
    : AUTO
)
const subtitles = computed(() =>
  subtitlesItems.value.some((item) => item.value === store.settings.subtitles)
    ? store.settings.subtitles
    : AUTO
)

// Closing the dialog gives the focus back to what opened it
let opener: HTMLElement | null = null
watch(
  () => store.isSettingsOpen,
  async (isOpen) => {
    if (isOpen) {
      opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
      return
    }
    await nextTick()
    if (opener?.isConnected) opener.focus()
    opener = null
  }
)

// What the reader types in a list of languages replaces the choice it holds,
// instead of being appended to its name. Nobody edits the name of a language.
function selectText(event?: Event) {
  const target = (event?.target ?? document.activeElement) as HTMLInputElement | null
  if (target?.tagName === 'INPUT') target.select()
}

// emptying a field does not mean anything: the former choice is kept
function chooseTalkLanguage(value: string | null) {
  if (value) store.saveSettings({ talkLanguage: value })
}

function chooseSubtitles(value: string | null) {
  if (value) store.saveSettings({ subtitles: value })
}

function chooseInterface(value: string | null) {
  // kept for the next visits
  if (value) setLocale(value, { persist: true })
}
</script>

<template>
  <v-dialog
    v-model="store.isSettingsOpen"
    max-width="520"
    scrollable
    aria-labelledby="settings-title"
  >
    <v-card class="settings">
      <header class="settings__header">
        <h2 id="settings-title" class="settings__title">{{ t('settings.title') }}</h2>
        <v-btn
          :icon="mdiClose"
          variant="text"
          :aria-label="t('settings.close')"
          @click="store.isSettingsOpen = false"
        />
      </header>
      <div class="settings__body">
        <v-autocomplete
          class="settings__field settings__talk-language"
          :model-value="talkLanguage"
          :custom-filter="matches"
          :items="talkLanguageItems"
          :label="t('settings.talkLanguage.label')"
          :hint="t('settings.talkLanguage.hint')"
          persistent-hint
          variant="outlined"
          auto-select-first
          :menu-props="{ maxHeight: 320 }"
          @update:focused="(focused: boolean) => focused && selectText()"
          @click="selectText"
          @update:model-value="chooseTalkLanguage"
        />
        <v-autocomplete
          class="settings__field settings__subtitles"
          :model-value="subtitles"
          :custom-filter="matches"
          :items="subtitlesItems"
          :label="t('settings.subtitles.label')"
          :hint="t('settings.subtitles.hint')"
          persistent-hint
          variant="outlined"
          auto-select-first
          :menu-props="{ maxHeight: 320 }"
          @update:focused="(focused: boolean) => focused && selectText()"
          @click="selectText"
          @update:model-value="chooseSubtitles"
        />
        <!-- nothing to choose while the interface exists in a single language -->
        <v-select
          v-if="interfaceItems.length > 1"
          class="settings__field settings__interface"
          :model-value="locale"
          :items="interfaceItems"
          :label="t('settings.interface.label')"
          variant="outlined"
          hide-details
          @update:model-value="chooseInterface"
        />
      </div>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.settings__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 16px 8px 24px;
}

.settings__title {
  font-size: 1.25rem;
  font-weight: 700;
}

.settings__body {
  display: grid;
  gap: 24px;
  padding: 16px 24px 28px;
  overflow-y: auto;
}
</style>

<style>
/* entries of the lists of settings are sized for fingers; menus are not inside
   the dialog, hence not within reach of scoped styles */
.v-overlay .v-list-item {
  min-height: 48px;
}
</style>
