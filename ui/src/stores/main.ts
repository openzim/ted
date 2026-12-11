import axios from 'axios'
import { defineStore } from 'pinia'
import type { Config, TalkDetail, TalkPreview, Talks, TopicInfo, Topics } from '@/types/zim'
import { CONFIG_PATH, TALKS_PATH, TOPICS_PATH, talkPath } from '@/utils/paths'

async function fetchJson<T>(path: string): Promise<T> {
  const response = await axios.get<T>(path)
  return response.data
}

export const useMainStore = defineStore('main', {
  state: () => ({
    config: null as Config | null,
    talks: null as TalkPreview[] | null,
    topics: null as TopicInfo[] | null
  }),
  getters: {
    talksBySlug: (state): Map<string, TalkPreview> =>
      new Map((state.talks ?? []).map((talk) => [talk.slug, talk]))
  },
  actions: {
    /** What the application cannot start without */
    async fetchConfig(): Promise<Config> {
      this.config ??= await fetchJson<Config>(CONFIG_PATH)
      return this.config
    },
    async fetchTalks(): Promise<TalkPreview[]> {
      this.talks ??= (await fetchJson<Talks>(TALKS_PATH)).talks
      return this.talks
    },
    async fetchTopics(): Promise<TopicInfo[]> {
      this.topics ??= (await fetchJson<Topics>(TOPICS_PATH)).topics
      return this.topics
    },
    /** Details of a talk: not kept, a ZIM may hold thousands of them */
    async fetchTalk(slug: string): Promise<TalkDetail> {
      return fetchJson<TalkDetail>(talkPath(slug))
    }
  }
})
