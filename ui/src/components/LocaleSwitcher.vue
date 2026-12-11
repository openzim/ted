<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiTranslate } from '@mdi/js'
import { availableLocales, localeName, setLocale } from '@/plugins/i18n'

/**
 * Choice of the language of the interface. It follows the language of the
 * reader by default: this is for who wants another one, and for readers which
 * do not tell. Not shown while the interface exists in a single language.
 */
const { t, locale } = useI18n()

const locales = computed(() =>
  availableLocales
    .map((code) => ({ code, name: localeName(code) }))
    .sort((a, b) => a.name.localeCompare(b.name))
)

function choose(code: string) {
  // kept for the next visits
  setLocale(code, { persist: true })
}
</script>

<template>
  <v-menu v-if="locales.length > 1" location="bottom end">
    <template #activator="{ props }">
      <v-btn
        v-bind="props"
        :icon="mdiTranslate"
        variant="text"
        density="comfortable"
        :aria-label="t('nav.language')"
        class="locale-switcher"
      />
    </template>
    <v-list class="locale-switcher__list" density="comfortable">
      <v-list-item
        v-for="item in locales"
        :key="item.code"
        :active="item.code === locale"
        :lang="item.code"
        :title="item.name"
        min-height="48"
        @click="choose(item.code)"
      />
    </v-list>
  </v-menu>
</template>

<style scoped>
.locale-switcher__list {
  max-height: min(70vh, 480px);
  overflow-y: auto;
}
</style>
