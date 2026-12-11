import { describe, expect, it } from 'vitest'
import { formatDuration, formatMonth } from './format'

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
