<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <v-container class="text-center py-16">
    <h1 class="text-h4 mb-6">{{ t('notFound.title') }}</h1>
    <v-btn color="primary" :to="{ name: 'home' }">{{ t('notFound.backHome') }}</v-btn>
  </v-container>
</template>
