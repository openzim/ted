import { describe, expect, it } from 'vitest'
import { parseVtt, toParagraphs, type Cue } from './vtt'

describe('parseVtt', () => {
  it('reads cues with their times', () => {
    const cues = parseVtt(`WEBVTT

00:00:04.096 --> 00:00:08.088
People say things
about religion all the time.

00:00:08.088 --> 00:00:10.082
(Laughter)
`)
    expect(cues).toEqual([
      { start: 4.096, end: 8.088, text: 'People say things about religion all the time.' },
      { start: 8.088, end: 10.082, text: '(Laughter)' }
    ])
  })

  it('copes with what real files hold', () => {
    const cues = parseVtt(
      [
        'WEBVTT - with a title',
        'Kind: captions',
        '',
        'NOTE this is a comment',
        'over two lines',
        '',
        'STYLE',
        '::cue { color: red }',
        '',
        'intro',
        '01:02.500 --> 01:04.000 align:start position:10%',
        '<v Jane><i>Hello</i> &amp; welcome</v>',
        '',
        '01:00:00.000 --> 01:00:01.000',
        '',
        '',
        '01:00:02,000 --> 01:00:03,000',
        'Bye'
      ].join('\r\n')
    )
    expect(cues).toEqual([
      // identifier, settings and markup are dropped; hours are optional
      { start: 62.5, end: 64, text: 'Hello & welcome' },
      // an empty cue is skipped; a comma is accepted as decimal separator
      { start: 3602, end: 3603, text: 'Bye' }
    ])
  })

  it('reads nothing from what is not subtitles', () => {
    expect(parseVtt('')).toEqual([])
    expect(parseVtt('<html><body>Not found</body></html>')).toEqual([])
  })
})

describe('toParagraphs', () => {
  function cue(start: number, text: string, duration = 2): Cue {
    return { start, end: start + duration, text }
  }

  it('starts a paragraph when the speaker pauses', () => {
    const paragraphs = toParagraphs([
      cue(0, 'First.'),
      cue(2, 'Still first.'),
      cue(10, 'Second, after a pause.')
    ])
    expect(paragraphs.map((paragraph) => paragraph.cues.length)).toEqual([2, 1])
    expect(paragraphs.map((paragraph) => paragraph.start)).toEqual([0, 10])
  })

  it('knows the end of sentences of other scripts', () => {
    const long = 'စကား '.repeat(120)
    for (const mark of ['။', '।', '؟', '۔', '。', '։', '።']) {
      const paragraphs = toParagraphs([cue(0, `${long}${mark}`), cue(2, `ဒုတိယ${mark}`)])
      expect(paragraphs.map((paragraph) => paragraph.cues.length)).toEqual([1, 1])
    }
  })

  it('ends a paragraph which is too long, when sentences never seem to end', () => {
    // subtitles in Thai, or in Japanese as TED has them: no mark to go by
    const cues = Array.from({ length: 100 }, (_, index) => cue(index * 2, 'あ'.repeat(50)))
    const paragraphs = toParagraphs(cues)
    expect(paragraphs).toHaveLength(5)
    expect(paragraphs.every((paragraph) => paragraph.cues.length === 20)).toBe(true)
  })

  it('ends a long paragraph with its sentence, not in the middle of it', () => {
    const long = 'word '.repeat(60).trim()
    const paragraphs = toParagraphs([
      cue(0, `${long},`),
      cue(2, `${long} and`),
      cue(4, 'the end of the sentence.'),
      cue(6, 'Another one.')
    ])
    expect(paragraphs.map((paragraph) => paragraph.cues.length)).toEqual([3, 1])
  })

  it('knows the end of a sentence in other scripts and inside quotes', () => {
    const long = '字'.repeat(600)
    expect(toParagraphs([cue(0, `${long}。`), cue(2, '下一段')])).toHaveLength(2)
    expect(toParagraphs([cue(0, `${'a'.repeat(600)}."`), cue(2, 'Next')])).toHaveLength(2)
  })

  it('gives nothing for nothing', () => {
    expect(toParagraphs([])).toEqual([])
  })
})
