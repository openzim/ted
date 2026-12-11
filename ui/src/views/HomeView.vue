<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import TalkCard from '@/components/TalkCard.vue'
import { useMainStore } from '@/stores/main'

const { t } = useI18n()
const store = useMainStore()
const failed = ref(false)

onMounted(async () => {
  try {
    await store.fetchTalks()
  } catch (error) {
    console.error('Failed to load talks:', error)
    failed.value = true
  }
})
</script>

<template>
  <v-container class="py-8">
    <v-alert v-if="failed" type="error" variant="tonal">{{ t('app.loadFailure') }}</v-alert>
    <v-progress-linear v-else-if="!store.talks" indeterminate color="primary" />
    <v-row v-else>
      <v-col v-for="talk in store.talks" :key="talk.id" cols="12" sm="6" md="4" lg="3">
        <TalkCard :talk="talk" />
      </v-col>
    </v-row>
  </v-container>
</template>
