<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <v-container>
    <h1 class="text-h4">{{ t('app.name') }}</h1>
  </v-container>
</template>
