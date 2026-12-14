<script setup lang="ts">
import { onMounted, ref, watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterView, useRoute } from 'vue-router'
import AppHeader from '@/components/AppHeader.vue'
import SettingsDialog from '@/components/SettingsDialog.vue'
import { useMainStore } from '@/stores/main'
import { PLAIN_HOME } from '@/utils/paths'
import { topicLabel } from '@/utils/topics'

const { t } = useI18n()
const store = useMainStore()
const route = useRoute()
const failed = ref(false)

// Readers list their history and their tabs by title of page. The page of a
// talk and the page of a speaker name themselves, once they know who or what.
watchEffect(() => {
  const zimTitle = store.config?.title ?? ''
  let pageTitle = ''
  if (route.name === 'topics') {
    pageTitle = t('topics.title')
  } else if (route.name === 'topic') {
    const topic = store.topicsBySlug.get(String(route.params.slug))
    pageTitle = topic ? topicLabel(topic.name) : ''
  } else if (route.name === 'talk' || route.name === 'speaker') {
    return
  }
  document.title = pageTitle ? `${pageTitle} · ${zimTitle}` : zimTitle
})

// Topics are needed by most pages, and are fetched once
onMounted(async () => {
  try {
    await store.fetchTopics()
  } catch (error) {
    console.error('Failed to load topics:', error)
    failed.value = true
  }
})
</script>

<template>
  <v-app>
    <AppHeader />
    <SettingsDialog />
    <v-main>
      <v-container v-if="failed">
        <v-alert type="error" variant="tonal">
          {{ t('app.loadFailure') }}
          <a :href="PLAIN_HOME" class="app__plain">{{ t('app.plainVersion') }}</a>
        </v-alert>
      </v-container>
      <RouterView v-else />
    </v-main>
  </v-app>
</template>

<style scoped>
.app__plain {
  display: block;
  margin-top: 8px;
  color: inherit;
  font-weight: 600;
}
</style>
