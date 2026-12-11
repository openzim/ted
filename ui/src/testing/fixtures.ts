import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { useMainStore } from '@/stores/main'
import type { Config, TalkPreview, TopicInfo } from '@/types/zim'

/** What tests share: sample data, and an application around a component */

export function makeTalk(id: string, overrides: Partial<TalkPreview> = {}): TalkPreview {
  return {
    id,
    slug: `talk_${id}`,
    title: `Talk ${id}`,
    speaker: 'Jane Doe',
    duration: 600,
    publishedAt: '2020-01-01',
    views: 0,
    audioLanguage: 'en',
    languages: ['en'],
    topics: [],
    ...overrides
  }
}

export function makeConfig(overrides: Partial<Config> = {}): Config {
  return {
    title: 'TED tests',
    description: 'Talks for tests',
    mode: 'topics',
    playlist: null,
    talksCount: 0,
    languages: [
      { code: 'en', name: 'English', endonym: 'English', rtl: false, talksCount: 3 },
      { code: 'fr', name: 'French', endonym: 'Français', rtl: false, talksCount: 1 }
    ],
    uiLocale: null,
    autoplay: false,
    videoFormat: 'webm',
    scraper: 'ted2zim tests',
    date: '2026-01-01',
    ...overrides
  }
}

const stub = { template: '<div />' }

/** A router knowing the names of the real routes, on pages which show nothing */
export function makeRouter(): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: stub },
      { path: '/topics', name: 'topics', component: stub },
      { path: '/topics/:slug', name: 'topic', component: stub },
      { path: '/talks/:slug', name: 'talk', component: stub }
    ]
  })
}

/** A store holding the given data, as if fetched from the ZIM */
export function makeStore(
  data: {
    config?: Config
    talks?: TalkPreview[] | null
    topics?: TopicInfo[] | null
    titles?: Record<string, Record<string, string>>
  } = {}
) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const store = useMainStore()
  store.config = data.config ?? makeConfig()
  store.talks = data.talks === undefined ? [] : data.talks
  store.topics = data.topics === undefined ? [] : data.topics
  store.titles = data.titles ?? {}
  return { pinia, store }
}
