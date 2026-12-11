/**
 * Where things are in the ZIM, relative to index.html.
 *
 * Mirrors scraper/src/ted2zim/paths.py.
 */

export const CONFIG_PATH = './config.json'
export const TALKS_PATH = './talks.json'
export const TOPICS_PATH = './topics.json'

export function titlesPath(language: string): string {
  return `./titles/${language}.json`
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
