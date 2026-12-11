import { computed, watch, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { findLocale } from '@/plugins/i18n'
import { useMainStore } from '@/stores/main'
import type { TalkPreview } from '@/types/zim'
import { DEFAULT_SORT, isDuration, isSort, listTalks, type ListingCriteria } from '@/utils/listing'

/** What readers can change in a list of talks */
export type ListingChoices = Omit<ListingCriteria, 'topic'>

function single(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

/**
 * A list of talks driven by the address of the page.
 *
 * What the reader searches, filters and sorts on lives in the query of the
 * route (`?q=…&lang=…&duration=…&sort=…`): the browser's back button brings a
 * list back as it was, and a list can be bookmarked.
 *
 * topic: slug of the topic the list is restricted to, if any.
 */
export function useTalkListing(topic?: Ref<string>) {
  const route = useRoute()
  const router = useRouter()
  const store = useMainStore()
  const { locale } = useI18n()

  const choices = computed<ListingChoices>(() => {
    const language = single(route.query.lang)
    const duration = single(route.query.duration)
    const sort = single(route.query.sort)
    return {
      query: single(route.query.q),
      // what comes from the address is not trusted to be a known value
      language: store.languageCodes.includes(language) ? language : '',
      duration: isDuration(duration) ? duration : '',
      sort: isSort(sort) ? sort : DEFAULT_SORT
    }
  })

  /** Changes some choices, keeping the others */
  function choose(patch: Partial<ListingChoices>) {
    const next = { ...choices.value, ...patch }
    const query: LocationQueryRaw = {}
    if (next.query) query.q = next.query
    if (next.language) query.lang = next.language
    if (next.duration) query.duration = next.duration
    if (next.sort !== DEFAULT_SORT) query.sort = next.sort
    // replaced, not pushed: going back leaves the list, it does not undo a letter
    router.replace({ query })
  }

  /**
   * Language titles are shown in: the one talks are filtered on, otherwise the
   * reader's own language when talks have titles in it.
   */
  const titleLanguage = computed(
    () => choices.value.language || findLocale([locale.value], store.languageCodes)
  )

  watch(
    titleLanguage,
    (language) => {
      if (language) store.fetchTitles(language)
    },
    { immediate: true }
  )

  function titleOf(talk: TalkPreview): string {
    return store.titleOf(talk, titleLanguage.value)
  }

  /** Language of the titles shown, null when they are in the language of each talk */
  const shownTitleLanguage = computed(() =>
    titleLanguage.value && titleLanguage.value in store.titles ? titleLanguage.value : null
  )

  // a language of titles which has not come yet, or never will, sorts as the browser does
  const talks = computed(() =>
    listTalks(
      store.talks ?? [],
      { ...choices.value, topic: topic?.value ?? '' },
      titleOf,
      titleLanguage.value
    )
  )

  const hasChoices = computed(
    () => !!(choices.value.query || choices.value.language || choices.value.duration)
  )

  return { choices, choose, talks, titleOf, titleLanguage: shownTitleLanguage, hasChoices }
}
