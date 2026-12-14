/**
 * Lets the router wait for a list of talks to be on screen.
 *
 * A reader coming back to a list finds it scrolled where they left it. Lists
 * are read from the ZIM page by page: the place to scroll to only exists once
 * the talks which were shown are shown again, which is later than when the
 * router wants to scroll.
 */

let pending: Promise<void> | null = null
let settle: (() => void) | null = null

/**
 * A list starts reading its talks, or will as soon as the page knows which
 * list it is: the page of a speaker says so before its list is there.
 */
export function listStarts() {
  // told twice for one list, by its page then by itself: one wait
  if (pending) return
  pending = new Promise((resolve) => {
    settle = resolve
  })
}

/** The list has shown what it had to, or gave up */
export function listShown() {
  settle?.()
  settle = null
  pending = null
}

/** Resolves when the list being read, if any, is on screen; not later than the limit */
export function whenListShown(limit = 5000): Promise<void> {
  if (!pending) return Promise.resolve()
  return Promise.race([pending, new Promise<void>((resolve) => setTimeout(resolve, limit))])
}
