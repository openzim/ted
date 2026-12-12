<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { mdiArrowLeft } from '@mdi/js'
import TalkListing from '@/components/TalkListing.vue'
import { useMainStore } from '@/stores/main'
import type { SpeakerPage } from '@/types/zim'
import { listShown, listStarts } from '@/utils/listReady'
import { zimUrl } from '@/utils/paths'

/**
 * A speaker and their talks (#319). Readers come here from a talk, or from the
 * search of their reader, which knows speakers by name.
 */
const props = defineProps<{ slug: string }>()

const { t } = useI18n()
const store = useMainStore()

const speaker = ref<SpeakerPage | null>(null)
const state = ref<'loading' | 'ready' | 'missing'>('loading')

/** Talks from which searching and sorting are worth their room on the page */
const ENOUGH_TO_FILTER = 12

// The list of talks comes once the speaker is known: a reader coming back
// here is scrolled where they were once it is shown, not before
listStarts()

watch(
  () => props.slug,
  async (slug) => {
    state.value = 'loading'
    speaker.value = null
    try {
      const fetched = await store.fetchSpeaker(slug)
      // another speaker may have been asked for meanwhile
      if (slug !== props.slug) return
      speaker.value = fetched
      state.value = 'ready'
    } catch (error) {
      if (slug !== props.slug) return
      console.error(`Failed to load speaker ${slug}:`, error)
      state.value = 'missing'
      // no list to wait for
      listShown()
    }
  },
  { immediate: true }
)

// readers list their history and tabs by title of page
watch(
  [speaker, () => store.config?.title ?? ''],
  ([who, zimTitle]) => {
    document.title = who ? `${who.name} · ${zimTitle}` : zimTitle
  },
  { immediate: true }
)
// leaving, the next page names itself: nothing to put back
</script>

<template>
  <v-container class="page">
    <RouterLink :to="{ name: 'home' }" class="page__back">
      <v-icon :icon="mdiArrowLeft" size="small" />
      {{ t('listing.all') }}
    </RouterLink>

    <div v-if="state === 'missing'" class="text-center py-16">
      <h1 class="page__title mb-6">{{ t('speaker.notFound') }}</h1>
      <v-btn color="primary" :to="{ name: 'home' }">{{ t('listing.all') }}</v-btn>
    </div>
    <v-progress-linear v-else-if="!speaker" class="mt-8" indeterminate color="primary" />
    <template v-else>
      <header class="speaker" dir="auto">
        <img
          v-if="speaker.photoPath"
          :src="zimUrl(speaker.photoPath)"
          alt=""
          class="speaker__photo"
        />
        <div>
          <h1 class="speaker__name">{{ speaker.name }}</h1>
          <p v-if="speaker.description" class="speaker__role">{{ speaker.description }}</p>
        </div>
      </header>
      <!-- under the picture, not next to it: it may be long, on a narrow screen -->
      <p v-if="speaker.bio" class="speaker__bio" dir="auto">{{ speaker.bio }}</p>
      <!-- a list per speaker: what is searched for one is not for another -->
      <TalkListing
        :key="slug"
        :speaker="speaker"
        :filters="speaker.talksCount >= ENOUGH_TO_FILTER"
        @settings="store.isSettingsOpen = true"
      />
    </template>
  </v-container>
</template>

<style scoped>
.speaker {
  display: flex;
  gap: 24px;
  align-items: center;
  margin: 24px 0 16px;
}

.speaker__photo {
  flex: none;
  width: 112px;
  height: 112px;
  border-radius: 50%;
  object-fit: cover;
  background: rgb(var(--v-theme-placeholder));
}

.speaker__name {
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.2;
}

.speaker__role {
  margin: 4px 0 0;
  color: rgb(var(--v-theme-muted));
}

.speaker__bio {
  max-width: 860px;
  margin: 0 0 32px;
  line-height: 1.5;
}

@media (max-width: 600px) {
  .speaker {
    gap: 16px;
  }

  .speaker__photo {
    width: 72px;
    height: 72px;
  }

  .speaker__name {
    font-size: 1.5rem;
  }
}
</style>
