<script setup lang="ts">
import { useMainStore } from '@/stores/main'

const store = useMainStore()
</script>

<template>
  <v-app-bar flat border="b" density="comfortable">
    <v-container class="d-flex align-center py-0">
      <RouterLink :to="{ name: 'home' }" class="app-header__home">
        <span class="app-header__logo">TED</span>
        <span class="app-header__title">{{ store.config?.title }}</span>
      </RouterLink>
    </v-container>
  </v-app-bar>
</template>

<style scoped>
.app-header__home {
  display: flex;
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
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
