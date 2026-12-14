/**
 * Where things are in the ZIM, relative to index.html.
 *
 * Mirrors scraper/src/ted2zim/paths.py.
 */

export const CONFIG_PATH = './config.json'
export const TOPICS_PATH = './topics.json'

/** Number of talks of each topic in a language */
export function topicCountsPath(language: string): string {
  return `./topics/${language}.json`
}

/** Sets of pages listing all talks, in the orders readers can ask for */
export const ALL_NEWEST = 'lists/all/newest'
export const ALL_POPULAR = 'lists/all/popular'

/** Set of pages listing the talks of a topic, most recent first */
export function topicList(slug: string): string {
  return `lists/topics/${slug}`
}

/** Set of pages listing the talks of a speaker, most recent first */
export function speakerList(slug: string): string {
  return `lists/speakers/${slug}`
}

/** Who a speaker is, and how many talks they have */
export function speakerPath(slug: string): string {
  return `./speakers/${slug}.json`
}

export function listPagePath(list: string, page: number): string {
  return `./${list}/${page}.json`
}

/** Titles in a language of the talks of a page of the list of all talks */
export function titlesPagePath(language: string, page: number): string {
  return `./titles/${language}/${page}.json`
}

export function talkPath(slug: string): string {
  return `./talks/${slug}.json`
}

export function thumbnailPath(talkId: string): string {
  return `./videos/${talkId}/thumbnail.webp`
}

/** Path stored in a JSON file of the ZIM, as a URL usable from index.html */
export function zimUrl(path: string): string {
  return `./${path}`
}

/**
 * The list of all talks as a plain page, for readers in which the interface
 * does not work; "#plain" keeps plain pages from forwarding to the interface.
 * index.html holds the same link, for when the interface does not even start.
 */
export const PLAIN_HOME = './plain/all/0.html#plain'

/** The plain page of a talk, see PLAIN_HOME */
export function plainTalkPath(slug: string): string {
  return `./plain/talks/${encodeURIComponent(slug)}.html#plain`
}

/** The plain page of a speaker, see PLAIN_HOME */
export function plainSpeakerPath(slug: string): string {
  return `./plain/speakers/${encodeURIComponent(slug)}.html#plain`
}
