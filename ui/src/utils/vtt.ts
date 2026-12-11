/** What we read of WebVTT subtitles, to show them as a transcript */

export interface Cue {
  /** seconds */
  start: number
  end: number
  text: string
}

export interface Paragraph {
  /** seconds at which the paragraph starts */
  start: number
  cues: Cue[]
}

// 00:01:02.345 or 01:02.345
const TIME = /(?:(\d+):)?(\d{2}):(\d{2})[.,](\d{3})/
const TIMING = new RegExp(`^\\s*(${TIME.source})\\s+-->\\s+(${TIME.source})`)

function seconds(time: string): number {
  const match = TIME.exec(time)
  if (!match) return 0
  const [, hours, minutes, secs, millis] = match
  return Number(hours ?? 0) * 3600 + Number(minutes) * 60 + Number(secs) + Number(millis) / 1000
}

/** Text of a cue without its markup (<i>, <v Speaker>, <00:01.000>…) */
function plainText(lines: string[]): string {
  return lines
    .join(' ')
    .replace(/<[^>]*>/g, '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

/** Cues of a WebVTT document, in the order of the document */
export function parseVtt(document: string): Cue[] {
  const cues: Cue[] = []
  // blocks are separated by blank lines; the first one is the header
  const blocks = document.replace(/\r\n?/g, '\n').split(/\n{2,}/)
  for (const block of blocks) {
    const lines = block.split('\n')
    const timingIndex = lines.findIndex((line) => TIMING.test(line))
    // header, notes, styles and regions have no timing line
    if (timingIndex === -1) continue
    const [start, end] = lines[timingIndex].split('-->')
    const text = plainText(lines.slice(timingIndex + 1))
    if (text) cues.push({ start: seconds(start), end: seconds(end), text })
  }
  return cues
}

/** Seconds of silence which start a new paragraph */
const PAUSE = 2
/** Characters after which a paragraph ends with its sentence */
const LONG_PARAGRAPH = 500
const END_OF_SENTENCE = /[.!?。！？…]["'»”)\]]*$/

/**
 * Cues gathered in paragraphs, for a transcript to be read rather than a list
 * of subtitles: a paragraph ends on a pause of the speaker, or at the end of a
 * sentence once it is long enough.
 */
export function toParagraphs(cues: readonly Cue[]): Paragraph[] {
  const paragraphs: Paragraph[] = []
  let current: Paragraph | null = null
  let length = 0
  for (const cue of cues) {
    const previous: Cue | undefined = current?.cues[current.cues.length - 1]
    const paused = previous !== undefined && cue.start - previous.end >= PAUSE
    const longEnough =
      previous !== undefined && length >= LONG_PARAGRAPH && END_OF_SENTENCE.test(previous.text)
    if (!current || paused || longEnough) {
      current = { start: cue.start, cues: [] }
      paragraphs.push(current)
      length = 0
    }
    current.cues.push(cue)
    length += cue.text.length
  }
  return paragraphs
}
