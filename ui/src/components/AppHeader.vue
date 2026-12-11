<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { mdiCog } from '@mdi/js'
import { useMainStore } from '@/stores/main'

const { t } = useI18n()
const store = useMainStore()
const route = useRoute()

/**
 * A link to the page the reader is on goes nowhere: it brings back to the top
 * of the page, which is what it is clicked for.
 */
function backToTop(name: string) {
  if (route.name === name && !Object.keys(route.query).length) {
    window.scrollTo({ top: 0 })
  }
}
</script>

<template>
  <v-app-bar flat density="comfortable" color="surface" class="app-header-bar">
    <v-container class="app-header">
      <RouterLink :to="{ name: 'home' }" class="app-header__home" @click="backToTop('home')">
        <span class="app-header__logo">TED</span>
        <span class="app-header__title" dir="auto">{{ store.config?.title }}</span>
      </RouterLink>
      <nav class="app-header__nav" :aria-label="t('nav.label')">
        <RouterLink :to="{ name: 'home' }" class="app-header__link" @click="backToTop('home')">
          {{ t('nav.talks') }}
        </RouterLink>
        <!-- the page of a topic is under Topics too -->
        <RouterLink
          :to="{ name: 'topics' }"
          class="app-header__link"
          active-class="app-header__link--active"
          @click="backToTop('topics')"
        >
          {{ t('nav.topics') }}
        </RouterLink>
      </nav>
      <v-btn
        :icon="mdiCog"
        variant="text"
        density="comfortable"
        :aria-label="t('settings.title')"
        class="app-header__settings"
        @click="store.isSettingsOpen = true"
      />
    </v-container>
  </v-app-bar>
</template>

<style scoped>
.app-header-bar {
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.app-header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding-block: 0;
}

.app-header__home {
  display: flex;
  flex: 1;
  align-items: baseline;
  gap: 12px;
  min-width: 0;
  color: inherit;
  text-decoration: none;
}

.app-header__logo {
  color: rgb(var(--v-theme-primary));
  font-size: 1.75rem;
  font-weight: 900;
  letter-spacing: -0.04em;
}

.app-header__title {
  overflow: hidden;
  font-size: 0.9375rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.app-header__nav {
  display: flex;
  flex: none;
  gap: 20px;
}

.app-header__link {
  padding: 6px 0;
  border-bottom: 2px solid transparent;
  color: inherit;
  font-size: 0.8125rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-decoration: none;
  text-transform: uppercase;
}

.app-header__link:hover,
.app-header__link--active,
.app-header__link.router-link-exact-active {
  border-bottom-color: rgb(var(--v-theme-primary));
}

@media (max-width: 600px) {
  .app-header__title {
    display: none;
  }
}
</style>
