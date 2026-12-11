import { afterEach, describe, expect, it, vi } from 'vitest'
import { canPlayNatively } from './media'

describe('canPlayNatively', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('asks the browser', () => {
    const canPlayType = vi
      .spyOn(HTMLMediaElement.prototype, 'canPlayType')
      .mockImplementation((type) => (type === 'video/mp4' ? 'maybe' : ''))
    expect(canPlayNatively('video/mp4')).toBe(true)
    expect(canPlayNatively('video/webm')).toBe(false)
    expect(canPlayType).toHaveBeenCalledWith('video/webm')
  })

  it('cannot play what has no type', () => {
    expect(canPlayNatively('')).toBe(false)
  })
})
