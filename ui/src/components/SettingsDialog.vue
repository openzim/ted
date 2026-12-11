<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiClose } from '@mdi/js'
import { availableLocales, localeName, setLocale } from '@/plugins/i18n'
import { ALL, AUTO, OFF, useMainStore } from '@/stores/main'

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
      title: withCount ? `${name} (${language.talksCount})` : name
    }
  })
}

const talkLanguageItems = computed(() => [
  { value: AUTO, title: t('settings.talkLanguage.auto') },
  { value: ALL, title: t('settings.talkLanguage.all') },
  ...languageItems(true)
])

const subtitlesItems = computed(() => [
  { value: AUTO, title: t('settings.subtitles.auto') },
  { value: OFF, title: t('settings.subtitles.off') },
  ...languageItems(false)
])

const interfaceItems = computed(() =>
  availableLocales
    .map((code) => ({ value: code, title: localeName(code) }))
    .sort((a, b) => a.title.localeCompare(b.title))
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
  <v-dialog v-model="store.isSettingsOpen" max-width="520" scrollable>
    <v-card class="settings">
      <header class="settings__header">
        <h2 class="settings__title">{{ t('settings.title') }}</h2>
        <v-btn
          :icon="mdiClose"
          variant="text"
          density="comfortable"
          :aria-label="t('settings.close')"
          @click="store.isSettingsOpen = false"
        />
      </header>
      <div class="settings__body">
        <v-autocomplete
          class="settings__field settings__talk-language"
          :model-value="store.settings.talkLanguage"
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
          :model-value="store.settings.subtitles"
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
