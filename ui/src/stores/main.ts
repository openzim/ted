import axios from 'axios'
import { defineStore } from 'pinia'
import { markRaw } from 'vue'
import type { Config, TalkDetail, TalkPreview, Talks, Titles, TopicInfo, Topics } from '@/types/zim'
import { CONFIG_PATH, TALKS_PATH, TOPICS_PATH, talkPath, titlesPath } from '@/utils/paths'

async function fetchJson<T>(path: string): Promise<T> {
  const response = await axios.get<T>(path)
  return response.data
}

/** Titles being fetched, by language */
const pendingTitles: Record<string, Promise<Record<string, string>>> = {}

export const useMainStore = defineStore('main', {
  state: () => ({
    config: null as Config | null,
    talks: null as TalkPreview[] | null,
    topics: null as TopicInfo[] | null,
    /**
     * Titles of talks by talk ID, by language, for the languages asked so far. A
     * talk whose title in a language is its default title is not listed.
     */
    titles: {} as Record<string, Record<string, string>>,
    /** language the reader chose to read about talks in, which stays from talk to talk */
    talkLanguage: null as string | null
  }),
  getters: {
    talksBySlug: (state): Map<string, TalkPreview> =>
      new Map((state.talks ?? []).map((talk) => [talk.slug, talk])),
    topicsBySlug: (state): Map<string, TopicInfo> =>
      new Map((state.topics ?? []).map((topic) => [topic.slug, topic])),
    /** Codes of the languages talks have their title in */
    languageCodes: (state): string[] =>
      (state.config?.languages ?? []).map((language) => language.code)
  },
  actions: {
    /** What the application cannot start without */
    async fetchConfig(): Promise<Config> {
      this.config ??= await fetchJson<Config>(CONFIG_PATH)
      return this.config
    },
    async fetchTalks(): Promise<TalkPreview[]> {
      // raw: thousands of talks which never change need not be watched
      this.talks ??= markRaw((await fetchJson<Talks>(TALKS_PATH)).talks)
      return this.talks
    },
    async fetchTopics(): Promise<TopicInfo[]> {
      this.topics ??= (await fetchJson<Topics>(TOPICS_PATH)).topics
      return this.topics
    },
    /** Titles of talks in a language, an empty list if they cannot be had */
    async fetchTitles(language: string): Promise<Record<string, string>> {
      if (language in this.titles) return this.titles[language]
      // asked once, however many pages want it at the same time
      pendingTitles[language] ??= fetchJson<Titles>(titlesPath(language))
        .then((file) => file.titles)
        .catch((error) => {
          // talks are then shown with their default title
          console.error(`Failed to load titles in ${language}:`, error)
          return {}
        })
      const titles = await pendingTitles[language]
      this.titles[language] ??= markRaw(titles)
      delete pendingTitles[language]
      return this.titles[language]
    },
    /** Title of a talk in a language if loaded and available, its default title else */
    titleOf(talk: TalkPreview, language: string | null): string {
      return (language && this.titles[language]?.[talk.id]) || talk.title
    },
    /** Details of a talk: not kept, a ZIM may hold thousands of them */
    async fetchTalk(slug: string): Promise<TalkDetail> {
      return fetchJson<TalkDetail>(talkPath(slug))
    }
  }
})
