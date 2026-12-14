import axios from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { forgetPages, useMainStore, type Settings } from '@/stores/main'
import type { Config, SpeakerPage, TalkPreview, TopicInfo } from '@/types/zim'

/** What tests share: sample data, a ZIM to fetch it from, an application around a component */

let nextRank = 0

export function makeTalk(id: string, overrides: Partial<TalkPreview> = {}): TalkPreview {
  return {
    id,
    rank: nextRank++,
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
    pageSize: 120,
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
      { path: '/speakers/:slug', name: 'speaker', component: stub },
      { path: '/talks/:slug', name: 'talk', component: stub }
    ]
  })
}

/** A store holding the given data, as if fetched from the ZIM */
export function makeStore(
  data: {
    config?: Config
    topics?: TopicInfo[] | null
    settings?: Partial<Settings>
  } = {}
) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const store = useMainStore()
  store.config = data.config ?? makeConfig()
  store.topics = data.topics === undefined ? [] : data.topics
  store.settings = { talkLanguage: 'all', subtitles: 'auto', ...data.settings }
  return { pinia, store }
}

/**
 * A ZIM as the scraper writes it, for the given talks: lists in pages, titles in
 * pages, topics. `axios.get` answers from it, and tells what was asked.
 *
 * talks: most recently published first; their rank is set accordingly
 * titles: titles by talk ID, by language, where they differ from the default
 */
export function serveZim(
  talks: TalkPreview[],
  options: {
    pageSize?: number
    titles?: Record<string, Record<string, string>>
    config?: Partial<Config>
    /** speakers of the ZIM, and the talks of each by ID: these get a page and a list */
    speakers?: (Omit<SpeakerPage, 'talksCount'> & { talks: string[] })[]
  } = {}
) {
  forgetPages()
  const pageSize = options.pageSize ?? 120
  talks.forEach((talk, rank) => (talk.rank = rank))
  const files = new Map<string, unknown>()

  function addList(path: string, list: TalkPreview[]) {
    const nbPages = Math.max(1, Math.ceil(list.length / pageSize))
    for (let page = 0; page < nbPages; page++) {
      files.set(`./${path}/${page}.json`, {
        talks: list.slice(page * pageSize, (page + 1) * pageSize)
      })
    }
  }

  addList('lists/all/newest', talks)
  addList(
    'lists/all/popular',
    [...talks].sort((a, b) => (b.views ?? -1) - (a.views ?? -1))
  )
  const topicSlugs = Array.from(new Set(talks.flatMap((talk) => talk.topics)))
  const topics: TopicInfo[] = topicSlugs.map((slug) => {
    const ofTopic = talks.filter((talk) => talk.topics.includes(slug))
    addList(`lists/topics/${slug}`, ofTopic)
    return { slug, name: slug.replace(/\+/g, ' '), talksCount: ofTopic.length }
  })
  topics.sort((a, b) => b.talksCount - a.talksCount)
  files.set('./topics.json', { topics })

  const languages = Array.from(new Set(talks.flatMap((talk) => talk.languages)))
  const nbPages = Math.max(1, Math.ceil(talks.length / pageSize))
  for (const language of languages) {
    const counts: Record<string, number> = {}
    for (const talk of talks.filter((talk) => talk.languages.includes(language))) {
      for (const slug of new Set(talk.topics)) counts[slug] = (counts[slug] ?? 0) + 1
    }
    files.set(`./topics/${language}.json`, { language, counts })
    for (let page = 0; page < nbPages; page++) {
      const titles: Record<string, string> = {}
      for (const talk of talks.slice(page * pageSize, (page + 1) * pageSize)) {
        const title = options.titles?.[language]?.[talk.id]
        if (title) titles[talk.id] = title
      }
      files.set(`./titles/${language}/${page}.json`, { language, titles })
    }
  }

  const config = makeConfig({
    talksCount: talks.length,
    pageSize,
    languages: languages.map((code) => ({
      code,
      name: code === 'fr' ? 'French' : code === 'en' ? 'English' : code,
      endonym: code === 'fr' ? 'Français' : code === 'en' ? 'English' : code,
      rtl: false,
      talksCount: talks.filter((talk) => talk.languages.includes(code)).length
    })),
    ...options.config
  })
  files.set('./config.json', config)

  for (const { talks: ids, ...speaker } of options.speakers ?? []) {
    const theirs = talks.filter((talk) => ids.includes(talk.id))
    addList(`lists/speakers/${speaker.slug}`, theirs)
    files.set(`./speakers/${speaker.slug}.json`, { ...speaker, talksCount: theirs.length })
  }

  const requests: string[] = []
  const failing = new Set<string>()
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    requests.push(url)
    if (failing.has(url) || !files.has(url)) throw new Error(`404 ${url}`)
    // each reader gets its own copy, as from the network
    return { data: JSON.parse(JSON.stringify(files.get(url))) }
  })

  return {
    config,
    topics,
    files,
    /** what was fetched so far, in order */
    requests,
    /** paths which fail until removed from there */
    failing,
    /** what was fetched under a path, without the "./" and the ".json" */
    fetched: (prefix: string) =>
      requests
        .filter((url) => url.startsWith(`./${prefix}`))
        .map((url) => url.slice(2, -'.json'.length))
  }
}
