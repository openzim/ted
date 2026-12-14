import axios from 'axios'
import { defineStore } from 'pinia'
import { markRaw } from 'vue'
import type {
  Config,
  LanguageInfo,
  SpeakerPage,
  TalkDetail,
  TalkPreview,
  TalksPage,
  TitlesPage,
  TopicCounts,
  TopicInfo,
  Topics
} from '@/types/zim'
import {
  CONFIG_PATH,
  TOPICS_PATH,
  listPagePath,
  talkPath,
  titlesPagePath,
  topicCountsPath,
  speakerPath
} from '@/utils/paths'

async function fetchJson<T>(path: string): Promise<T> {
  const response = await axios.get<T>(path)
  return response.data
}

/**
 * What the reader prefers, kept from one visit to the next.
 *
 * talkLanguage: language talks are listed and read in. "auto" follows the
 *   language of the reader (the one chosen for the interface, else those of
 *   the browser) when talks exist in it, "all" lists all talks
 *   under their default title, a code is a language of the ZIM.
 * subtitles: "auto" shows subtitles when a talk is not spoken in the language
 *   it is read in, "off" never does, a code always asks for that language.
 */
export interface Settings {
  talkLanguage: string
  subtitles: string
}

export const AUTO = 'auto'
export const ALL = 'all'
export const OFF = 'off'

const DEFAULT_SETTINGS: Settings = { talkLanguage: AUTO, subtitles: AUTO }
const SETTINGS_KEY = 'ted2zim-ui-settings'

function storedSettings(): Settings {
  try {
    const stored = JSON.parse(window.localStorage.getItem(SETTINGS_KEY) ?? '{}')
    return {
      talkLanguage: typeof stored.talkLanguage === 'string' ? stored.talkLanguage : AUTO,
      subtitles: typeof stored.subtitles === 'string' ? stored.subtitles : AUTO
    }
  } catch {
    // storage is unavailable in some readers, or holds something else
    return { ...DEFAULT_SETTINGS }
  }
}

// Pages of lists and of titles are kept once fetched, and asked once however
// many pages of the interface want them at the same time. They are not part of
// the state: thousands of talks which never change need not be watched.
const listPages = new Map<string, Promise<TalkPreview[]>>()
const titlesPages = new Map<string, Promise<Record<string, string> | null>>()
const topicCounts = new Map<string, Promise<void>>()

/** Forgets what was fetched: for tests, which each have their own ZIM */
export function forgetPages() {
  listPages.clear()
  titlesPages.clear()
  topicCounts.clear()
}

export const useMainStore = defineStore('main', {
  state: () => ({
    config: null as Config | null,
    topics: null as TopicInfo[] | null,
    /**
     * Titles of talks by talk ID, by page, by language, for what was asked so
     * far. A talk whose title in a language is its default title is not listed.
     */
    titles: {} as Record<string, Record<number, Record<string, string>>>,
    /**
     * Number of talks of topics by slug, by language, for the languages asked
     * so far. A topic which is not listed has no talk in the language.
     */
    topicCounts: {} as Record<string, Record<string, number>>,
    settings: storedSettings(),
    /** whether the dialog of settings is shown */
    isSettingsOpen: false
  }),
  getters: {
    topicsBySlug: (state): Map<string, TopicInfo> =>
      new Map((state.topics ?? []).map((topic) => [topic.slug, topic])),
    /** Codes of the languages talks are available in */
    languageCodes: (state): string[] =>
      (state.config?.languages ?? []).map((language) => language.code),
    languagesByCode: (state): Map<string, LanguageInfo> =>
      new Map((state.config?.languages ?? []).map((language) => [language.code, language])),
    pageSize: (state): number => state.config?.pageSize || 120
  },
  actions: {
    /** What the application cannot start without */
    async fetchConfig(): Promise<Config> {
      this.config ??= await fetchJson<Config>(CONFIG_PATH)
      return this.config
    },
    async fetchTopics(): Promise<TopicInfo[]> {
      this.topics ??= (await fetchJson<Topics>(TOPICS_PATH)).topics
      return this.topics
    },
    /** Fetches how many talks topics have in a language, unless known */
    fetchTopicCounts(language: string): Promise<void> {
      let pending = topicCounts.get(language)
      if (!pending) {
        pending = fetchJson<TopicCounts>(topicCountsPath(language)).then((file) => {
          this.topicCounts[language] = markRaw(file.counts)
        })
        topicCounts.set(language, pending)
        // a failure is not kept: counts are asked again next time
        pending.catch(() => topicCounts.delete(language))
      }
      return pending
    },
    /** Talks of a page of a list (see TalksPage) */
    fetchListPage(list: string, page: number): Promise<TalkPreview[]> {
      const key = `${list}/${page}`
      let pending = listPages.get(key)
      if (!pending) {
        pending = fetchJson<TalksPage>(listPagePath(list, page)).then((file) => file.talks)
        listPages.set(key, pending)
        // a failure is not kept: the reader may well try again
        pending.catch(() => listPages.delete(key))
      }
      return pending
    },
    /** Number of pages of a list of that many talks */
    nbPages(talksCount: number): number {
      return Math.max(1, Math.ceil(talksCount / this.pageSize))
    },
    /** Fetches the titles of talks in a language, for those not known yet */
    async fetchTitles(language: string, talks: readonly TalkPreview[]): Promise<void> {
      const pages = new Set(talks.map((talk) => Math.floor(talk.rank / this.pageSize)))
      await Promise.all(
        Array.from(pages, async (page) => {
          if (this.titles[language]?.[page]) return
          const key = `${language}/${page}`
          let pending = titlesPages.get(key)
          if (!pending) {
            pending = fetchJson<TitlesPage>(titlesPagePath(language, page))
              .then((file) => file.titles)
              .catch((error) => {
                // talks are then shown with their default title; not kept, so
                // that titles are asked again next time
                console.error(`Failed to load titles ${key}:`, error)
                titlesPages.delete(key)
                return null
              })
            titlesPages.set(key, pending)
          }
          const titles = await pending
          if (!titles) return
          this.titles[language] ??= {}
          this.titles[language][page] ??= markRaw(titles)
        })
      )
    },
    /** Title of a talk in a language if fetched and available, its default title else */
    titleOf(talk: TalkPreview, language: string | null): string {
      if (!language) return talk.title
      const page = Math.floor(talk.rank / this.pageSize)
      return this.titles[language]?.[page]?.[talk.id] || talk.title
    },
    /** Details of a talk: not kept, a ZIM may hold thousands of them */
    async fetchTalk(slug: string): Promise<TalkDetail> {
      return fetchJson<TalkDetail>(talkPath(slug))
    },
    /** Who a speaker is: not kept either */
    async fetchSpeaker(slug: string): Promise<SpeakerPage> {
      return fetchJson<SpeakerPage>(speakerPath(slug))
    },
    /** Changes preferences of the reader, and remembers them */
    saveSettings(changes: Partial<Settings>) {
      // on top of what is stored: another tab may have changed the rest
      this.settings = { ...storedSettings(), ...changes }
      try {
        window.localStorage.setItem(SETTINGS_KEY, JSON.stringify(this.settings))
      } catch {
        // not being able to remember is not worth failing for
      }
    }
  }
})
