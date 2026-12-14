import { computed, onBeforeUnmount, ref, shallowRef, watch, type Ref } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { usePreferences } from '@/composables/usePreferences'
import { useMainStore } from '@/stores/main'
import type { TalkPreview } from '@/types/zim'
import {
  byPopularity,
  DEFAULT_SORT,
  isDuration,
  isFiltering,
  isSort,
  makeMatcher,
  type Duration,
  type Sort
} from '@/utils/listing'
import { listShown, listStarts } from '@/utils/listReady'
import { ALL_NEWEST, ALL_POPULAR } from '@/utils/paths'

/** Talks added each time the reader reaches the end of what is shown */
export const BATCH_SIZE = 24

/** What readers can change in a list of talks */
export interface ListingChoices {
  query: string
  duration: Duration | ''
  sort: Sort
}

function single(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

/** Where the talks of a list come from, one page after the other */
interface Source {
  /** number of pages */
  length: number
  /** talks of a page, in the order of the list */
  page(index: number): Promise<TalkPreview[]>
}

/** A list of talks other than the one of all talks */
export interface ListScope {
  /** its set of pages in the ZIM, most recent talks first */
  list: string
  /** its number of talks, null while it is not known */
  count: number | null
  /**
   * its number of talks in the language talks are listed in, when that is
   * known without reading the list
   */
  languageCount?: number | null
  /**
   * whether its talks are listed whatever their language: the talks of a
   * speaker are few, and the reader asked for that speaker
   */
  anyLanguage?: boolean
}

/**
 * A list of talks which is never loaded as a whole.
 *
 * Talks of the ZIM come in pages (see TalksPage). The list fetches pages one
 * after the other, keeps the talks which match what the reader asked for, and
 * stops as soon as it has enough of them to show; it goes on when the reader
 * scrolls. Without search nor filter, the first page is all it takes; a search
 * for something rare ends up reading every page, which only who searches pays.
 *
 * What the reader searches, filters and sorts on lives in the query of the
 * route (`?q=…&duration=…&sort=…`): the browser's back button brings a list
 * back as it was, and a list can be bookmarked. The language talks are listed
 * in is a preference of the reader, kept elsewhere.
 *
 * scope: the list talks are taken from when it is not all talks, as the talks
 *   of a topic or of a speaker
 */
export function useTalkListing(scope: Ref<ListScope | null>) {
  const route = useRoute()
  const router = useRouter()
  const store = useMainStore()
  const { talkLanguage } = usePreferences()

  const choices = computed<ListingChoices>(() => {
    const duration = single(route.query.duration)
    const sort = single(route.query.sort)
    return {
      query: single(route.query.q),
      // what comes from the address is not trusted to be a known value
      duration: isDuration(duration) ? duration : '',
      sort: isSort(sort) ? sort : DEFAULT_SORT
    }
  })

  /** Changes some choices, keeping the others */
  function choose(patch: Partial<ListingChoices>) {
    const next = { ...choices.value, ...patch }
    const query: LocationQueryRaw = {}
    if (next.query) query.q = next.query
    if (next.duration) query.duration = next.duration
    if (next.sort !== DEFAULT_SORT) query.sort = next.sort
    // replaced, not pushed: going back leaves the list, it does not undo a letter
    router.replace({ query })
  }

  const criteria = computed(() => ({
    query: choices.value.query,
    duration: choices.value.duration,
    language: scope.value?.anyLanguage ? '' : (talkLanguage.value ?? '')
  }))

  function titleOf(talk: TalkPreview): string {
    return store.titleOf(talk, talkLanguage.value)
  }

  /** Number of talks of the list before any filter, null while it is not known */
  const sourceCount = computed<number | null>(() => {
    if (!scope.value) return store.config?.talksCount ?? null
    return scope.value.count
  })

  function makeSource(count: number): Source {
    const length = store.nbPages(count)
    const list = scope.value?.list ?? ALL_NEWEST
    const sort = choices.value.sort
    if (sort === 'popular') {
      if (!scope.value) {
        return { length, page: (index) => store.fetchListPage(ALL_POPULAR, index) }
      }
      // Only all talks have a list by popularity: the pages of a topic, or of a
      // speaker, are all read, then sorted. The largest topic is a fifth of all
      // talks.
      let sorted: Promise<TalkPreview[]> | null = null
      return {
        length,
        async page(index) {
          sorted ??= Promise.all(
            Array.from({ length }, (_, page) => store.fetchListPage(list, page))
          )
            .then((pages) => byPopularity(pages.flat()))
            .catch((error) => {
              // not kept: asking again must be able to succeed
              sorted = null
              throw error
            })
          const size = store.pageSize
          return (await sorted).slice(index * size, (index + 1) * size)
        }
      }
    }
    if (sort === 'oldest') {
      // the list by date, read from its end
      return {
        length,
        async page(index) {
          const talks = await store.fetchListPage(list, length - 1 - index)
          return [...talks].reverse()
        }
      }
    }
    return { length, page: (index) => store.fetchListPage(list, index) }
  }

  // talks shown: as many as asked for so far, among those found
  const talks = shallowRef<TalkPreview[]>([])
  const isLoading = ref(false)
  const isComplete = ref(false)
  const hasFailed = ref(false)
  /** number of talks matching, once all pages have been read */
  const nbFound = ref<number | null>(null)

  // what is being read: replaced whenever the reader asks for something else,
  // which makes any reading under way pointless
  let reading: {
    source: Source
    nextPage: number
    matches: (talk: TalkPreview) => boolean
    /** talks found so far, in the order of the list: there may be more than shown */
    found: TalkPreview[]
    /** number of talks the reader asked to see so far */
    wanted: number
    /** talks without a date, which come last whichever way dates are sorted */
    undated: TalkPreview[]
    oldestFirst: boolean
    language: string
  } | null = null

  /** Adds the matching talks of a page just read to those found so far */
  function keep(current: NonNullable<typeof reading>, matching: TalkPreview[]) {
    if (current.oldestFirst) {
      // pages are read from the last one: talks of earlier pages come first
      const undated = matching.filter((talk) => !talk.publishedAt).reverse()
      current.undated = [...undated, ...current.undated]
      current.found.push(...matching.filter((talk) => talk.publishedAt))
    } else {
      current.found.push(...matching)
    }
    if (current.nextPage >= current.source.length) {
      current.found.push(...current.undated)
      current.undated = []
    }
  }

  /** Shows `wanted` talks, reading pages until that many are found or none is left */
  async function showUpTo(wanted: number) {
    const current = reading
    if (!current) return
    current.wanted = Math.max(current.wanted, wanted)
    if (isLoading.value) return
    isLoading.value = true
    hasFailed.value = false
    try {
      // `wanted` may grow while pages are read: the reader scrolls on
      while (current.found.length < current.wanted && current.nextPage < current.source.length) {
        const page = await current.source.page(current.nextPage)
        // titles are searched in the language talks are listed in
        if (current.language && choices.value.query) {
          await store.fetchTitles(current.language, page)
        }
        if (reading !== current) return
        current.nextPage += 1
        keep(current, page.filter(current.matches))
      }
      const shown = current.found.slice(0, current.wanted)
      // titles of what is about to be shown, so that cards do not change under the eyes
      if (current.language) {
        await store.fetchTitles(current.language, shown.slice(talks.value.length))
      }
      if (reading !== current) return
      talks.value = shown
      isComplete.value =
        current.nextPage >= current.source.length && shown.length >= current.found.length
      // the number of talks is known once all pages are read, shown or not
      nbFound.value = current.nextPage >= current.source.length ? current.found.length : null
    } catch (error) {
      if (reading !== current) return
      console.error('Failed to load talks:', error)
      hasFailed.value = true
    } finally {
      if (reading === current) {
        isLoading.value = false
        // shown or failed: the router may scroll to where the reader was
        listShown()
      }
    }
  }

  // A reader coming back to a list finds it as long as it was, hence at the same
  // scroll position, even after a reload: the number of talks shown is kept in
  // the entry of the browser's history. Any other visit starts from the top.
  function rememberedCount(): number {
    const count = Number(window.history.state?.shownTalks)
    return Number.isInteger(count) && count > BATCH_SIZE ? count : BATCH_SIZE
  }

  let isFirstReading = true
  listStarts()

  watch(
    [sourceCount, criteria, () => choices.value.sort, () => scope.value?.list],
    () => {
      const count = sourceCount.value
      talks.value = []
      nbFound.value = null
      isComplete.value = false
      isLoading.value = false
      hasFailed.value = false
      reading = null
      if (count === null) return
      reading = {
        source: makeSource(count),
        nextPage: 0,
        matches: makeMatcher(criteria.value, titleOf),
        found: [],
        wanted: 0,
        undated: [],
        oldestFirst: choices.value.sort === 'oldest',
        // titles are shown in the language of the reader even when talks of
        // all languages are listed
        language: talkLanguage.value ?? ''
      }
      const wanted = isFirstReading ? rememberedCount() : BATCH_SIZE
      isFirstReading = false
      showUpTo(wanted)
    },
    { immediate: true, deep: true }
  )

  watch(talks, (found) => {
    if (!found.length) return
    window.history.replaceState({ ...window.history.state, shownTalks: found.length }, '')
  })

  onBeforeUnmount(() => {
    reading = null
    listShown()
  })

  /** Adds a batch of talks to the list, if there are more */
  function loadMore() {
    // after a failure, it is for the reader to ask again: the end of the list
    // stays in sight, and would ask over and over
    if (!isComplete.value && !hasFailed.value) showUpTo(talks.value.length + BATCH_SIZE)
  }

  /**
   * Number of talks of the list, null while it is not known: when talks are
   * filtered, it takes reading the whole list to tell.
   */
  const total = computed<number | null>(() => {
    if (nbFound.value !== null) return nbFound.value
    const { query, duration, language } = criteria.value
    if (query.trim() || duration) return null
    if (!language) return sourceCount.value
    // languages know how many talks they have, among all talks
    const inLanguage = store.languagesByCode.get(language)?.talksCount ?? null
    if (!scope.value) return inLanguage
    if (typeof scope.value.languageCount === 'number') return scope.value.languageCount
    // a language all talks are in, as English often is, leaves no talk out
    return inLanguage === store.config?.talksCount ? sourceCount.value : null
  })

  /**
   * Number of talks of the list which are left out for not being in the
   * language talks are listed in; 0 when it is not known, as when the reader
   * searches or filters.
   */
  const otherLanguages = computed(() => {
    const { query, duration, language } = criteria.value
    if (!language || query.trim() || duration) return 0
    if (sourceCount.value === null || total.value === null) return 0
    return Math.max(0, sourceCount.value - total.value)
  })

  const hasChoices = computed(() => !!(choices.value.query || choices.value.duration))
  const isFiltered = computed(() => isFiltering(criteria.value))

  return {
    choices,
    choose,
    talks,
    total,
    otherLanguages,
    titleOf,
    titleLanguage: talkLanguage,
    /** language talks are restricted to, null when all languages are listed */
    listedLanguage: computed(() => criteria.value.language || null),
    isLoading,
    isComplete,
    hasFailed,
    hasChoices,
    isFiltered,
    loadMore,
    retry: () => showUpTo(Math.max(talks.value.length, BATCH_SIZE))
  }
}
