/** Duration as shown on a video, e.g. 4:03 or 1:08:28 */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = String(total % 60).padStart(2, '0')
  if (hours) return `${hours}:${String(minutes).padStart(2, '0')}:${secs}`
  return `${minutes}:${secs}`
}

/** Month and year of an ISO date in the reader's language, e.g. "May 2020" */
export function formatMonth(isoDate: string, locale: string): string {
  if (!isoDate) return ''
  const date = new Date(`${isoDate}T00:00:00Z`)
  if (Number.isNaN(date.getTime())) return ''
  try {
    return new Intl.DateTimeFormat(locale, {
      month: 'long',
      year: 'numeric',
      timeZone: 'UTC'
    }).format(date)
  } catch {
    // the reader's language is not one the browser can format dates in
    return isoDate.slice(0, 7)
  }
}

/** A large number the short way of the reader's language, e.g. 81M or 1.2K */
export function formatCompact(value: number, locale: string): string {
  try {
    return new Intl.NumberFormat(locale, {
      notation: 'compact',
      maximumFractionDigits: 1
    }).format(value)
  } catch {
    // the reader's language is not one the browser can format numbers in
    return String(value)
  }
}

/** Position in a video, e.g. 4:03, as a duration but rounded down */
export function formatPosition(seconds: number): string {
  return formatDuration(Math.floor(Math.max(0, seconds)))
}
