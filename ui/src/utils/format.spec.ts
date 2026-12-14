import { describe, expect, it } from 'vitest'
import { formatCompact, formatDuration, formatMonth, formatPosition } from './format'

describe('formatDuration', () => {
  it.each([
    [0, '0:00'],
    [7, '0:07'],
    [243, '4:03'],
    [600, '10:00'],
    [4108, '1:08:28'],
    [3600, '1:00:00'],
    [59.6, '1:00'],
    [-5, '0:00']
  ])('formats %d seconds as %s', (seconds, expected) => {
    expect(formatDuration(seconds)).toBe(expected)
  })
})

describe('formatMonth', () => {
  it('gives the month and year in the wanted language', () => {
    expect(formatMonth('2020-05-04', 'en')).toBe('May 2020')
    expect(formatMonth('2020-05-04', 'fr')).toBe('mai 2020')
  })

  it('does not shift to the previous month west of Greenwich', () => {
    expect(formatMonth('2020-05-01', 'en')).toBe('May 2020')
  })

  it('gives nothing for a missing or broken date', () => {
    expect(formatMonth('', 'en')).toBe('')
    expect(formatMonth('not-a-date', 'en')).toBe('')
  })

  it('falls back on digits for a language the browser does not know', () => {
    expect(formatMonth('2020-05-04', 'not a locale')).toBe('2020-05')
  })
})

describe('formatCompact', () => {
  it('shortens large numbers the way of the language', () => {
    expect(formatCompact(80882345, 'en')).toBe('80.9M')
    expect(formatCompact(1234, 'en')).toBe('1.2K')
    expect(formatCompact(999, 'en')).toBe('999')
    expect(formatCompact(1234, 'fr')).toMatch(/^1,2\sk$/)
  })

  it('falls back on plain digits for a language the browser does not know', () => {
    expect(formatCompact(1234, 'not a locale')).toBe('1234')
  })
})

describe('formatPosition', () => {
  it('rounds down: a sentence starting at 59.9s starts before the minute', () => {
    expect(formatPosition(59.9)).toBe('0:59')
    expect(formatPosition(60)).toBe('1:00')
    expect(formatPosition(-1)).toBe('0:00')
  })
})
