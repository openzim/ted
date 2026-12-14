/**
 * JSON files of the ZIM, as written by the scraper.
 *
 * This is the contract with scraper/src/ted2zim/schemas.py: change both sides
 * together.
 */

export interface LanguageInfo {
  /** TED code, e.g. "en" or "pt-br" */
  code: string
  /** name of the language in English */
  name: string
  /** name of the language in the language itself, empty if unknown */
  endonym: string
  rtl: boolean
  talksCount: number
}

export interface PlaylistInfo {
  id: string
  title: string
  description: string
}

/** config.json */
export interface Config {
  title: string
  description: string
  mode: 'topics' | 'playlist' | 'links'
  playlist: PlaylistInfo | null
  talksCount: number
  /** number of talks per page of a list, see TalksPage */
  pageSize: number
  /** languages of the talks, most used first */
  languages: LanguageInfo[]
  /** interface language forced when building the ZIM, null to follow the reader's */
  uiLocale: string | null
  autoplay: boolean
  videoFormat: 'webm' | 'mp4'
  scraper: string
  date: string
}

export interface TopicInfo {
  slug: string
  name: string
  talksCount: number
}

/** topics.json */
export interface Topics {
  topics: TopicInfo[]
}

/** topics/<language>.json: how many talks each topic has in one language */
export interface TopicCounts {
  language: string
  /** by slug of topic: a topic which is not listed has no talk in this language */
  counts: Record<string, number>
}

export interface TalkPreview {
  id: string
  /**
   * Position of the talk among all talks, most recently published first: tells
   * which page of titles holds its title in a language, see TitlesPage
   */
  rank: number
  slug: string
  /** in the talk's default language */
  title: string
  speaker: string
  /** seconds */
  duration: number
  /** ISO date, empty if unknown */
  publishedAt: string
  views: number | null
  audioLanguage: string
  /** codes of the languages the title is available in */
  languages: string[]
  /** slugs of the topics */
  topics: string[]
}

/**
 * <list>/<page>.json: a page of a list of talks.
 *
 * Lists are cut in pages of `Config.pageSize` talks, numbered from 0, so that
 * all talks never have to be loaded at once:
 * - lists/all/newest: all talks, most recently published first
 * - lists/all/popular: all talks, most viewed first
 * - lists/topics/<slug>: talks of a topic, most recently published first
 *
 * The number of pages of a list follows from its number of talks
 * (`Config.talksCount`, `TopicInfo.talksCount`); a list without talk has one
 * empty page.
 */
export interface TalksPage {
  talks: TalkPreview[]
}

/**
 * titles/<language>/<page>.json: titles of talks in one language.
 *
 * Page N holds the titles of the talks of page N of lists/all/newest, that is
 * of the talks whose rank is in [N * pageSize, (N + 1) * pageSize).
 */
export interface TitlesPage {
  language: string
  /**
   * By talk ID, for the talks whose title in this language is not their default
   * title: a talk which is not listed has its default title
   */
  titles: Record<string, string>
}

export interface SpeakerInfo {
  /** what the files of the speaker are named after, empty when they have no page */
  slug: string
  name: string
  description: string
  bio: string
  photoPath: string | null
}

/** speakers/<slug>.json; their talks are the list lists/speakers/<slug> */
export interface SpeakerPage extends SpeakerInfo {
  talksCount: number
}

export interface SubtitleInfo {
  code: string
  name: string
  rtl: boolean
  path: string
}

export interface TopicRef {
  slug: string
  name: string
}

export interface TalkTranslation {
  title: string
  description: string
}

/** talks/<slug>.json */
export interface TalkDetail {
  id: string
  slug: string
  speaker: string
  speakers: SpeakerInfo[]
  /** seconds */
  duration: number
  recordedOn: string
  publishedAt: string
  event: string
  views: number | null
  audioLanguage: string
  defaultLanguage: string
  /** by language code */
  translations: Record<string, TalkTranslation>
  topics: TopicRef[]
  subtitles: SubtitleInfo[]
  /**
   * What to watch next: talks of the ZIM which TED relates to this one, then
   * talks sharing its topics
   */
  suggested: TalkPreview[]
  videoPath: string
  thumbnailPath: string | null
}
