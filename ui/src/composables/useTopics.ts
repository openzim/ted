import { computed, ref, watch } from 'vue'
import { usePreferences } from '@/composables/usePreferences'
import { useMainStore } from '@/stores/main'
import type { TopicInfo } from '@/types/zim'

/**
 * Topics as the reader sees them: those having talks in the language talks are
 * listed in, with how many they have in it. All topics when talks are listed
 * whatever their language.
 */
export function useTopics() {
  const store = useMainStore()
  const { talkLanguage } = usePreferences()

  /** languages whose numbers could not be had: all topics are then offered */
  const failed = ref<string[]>([])

  watch(
    talkLanguage,
    (language) => {
      if (!language || store.topicCounts[language]) return
      store.fetchTopicCounts(language).catch((error) => {
        console.error(`Failed to load topics in ${language}:`, error)
        failed.value = [...failed.value, language]
      })
    },
    { immediate: true }
  )

  /** language topics are restricted to, null when they are not */
  const language = computed(() => {
    const wanted = talkLanguage.value
    return wanted && !failed.value.includes(wanted) ? wanted : null
  })

  const counts = computed(() =>
    language.value ? (store.topicCounts[language.value] ?? null) : null
  )

  /** whether what topics hold in the language is known */
  const isReady = computed(
    () => store.topics !== null && (!language.value || counts.value !== null)
  )

  /**
   * Number of talks a topic has in the language talks are listed in, null
   * while it is not known or when talks are not restricted to a language.
   */
  function countOf(slug: string): number | null {
    return counts.value ? (counts.value[slug] ?? 0) : null
  }

  /** Topics having talks to list, most used first; null while not known */
  const topics = computed<TopicInfo[] | null>(() => {
    if (!isReady.value || !store.topics) return null
    const known = counts.value
    if (!known) return store.topics
    return (
      store.topics
        .filter((topic) => known[topic.slug])
        .map((topic) => ({ ...topic, talksCount: known[topic.slug] ?? 0 }))
        // as the scraper sorts topics.json
        .sort((a, b) => b.talksCount - a.talksCount || (a.name < b.name ? -1 : 1))
    )
  })

  /** Topics left out: their talks are all in other languages */
  const others = computed<TopicInfo[]>(() => {
    const known = counts.value
    if (!isReady.value || !store.topics || !known) return []
    return store.topics.filter((topic) => !known[topic.slug])
  })

  return { topics, others, countOf, language }
}
