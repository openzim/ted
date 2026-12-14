/**
 * Text tracks of an element, made from its <track> children: jsdom does not
 * implement them
 */
export class FakeTextTracks extends EventTarget {
  readonly tracks: { kind: string; language: string; label: string; mode: string }[]

  constructor(element: Element) {
    super()
    this.tracks = Array.from(element.querySelectorAll('track')).map((track) => ({
      kind: track.getAttribute('kind') ?? '',
      language: track.getAttribute('srclang') ?? '',
      label: track.getAttribute('label') ?? '',
      mode: 'disabled'
    }))
  }

  [Symbol.iterator]() {
    return this.tracks[Symbol.iterator]()
  }

  /** What is showing, by language code */
  get showing(): string[] {
    return this.tracks.filter((track) => track.mode === 'showing').map((track) => track.language)
  }

  /** As the controls of the player do */
  show(code: string | null) {
    for (const track of this.tracks) track.mode = track.language === code ? 'showing' : 'disabled'
    this.dispatchEvent(new Event('change'))
  }
}

const fakeTracks = new WeakMap<Element, FakeTextTracks>()

/** Give media elements, and what stands for them, text tracks which can be told to change */
export function installFakeTextTracks() {
  // jsdom has a stub on media elements, which shadows what other elements get
  for (const prototype of [HTMLElement.prototype, HTMLMediaElement.prototype]) {
    Object.defineProperty(prototype, 'textTracks', {
      configurable: true,
      get(this: HTMLElement) {
        if (!fakeTracks.has(this)) fakeTracks.set(this, new FakeTextTracks(this))
        return fakeTracks.get(this)
      }
    })
  }
}

export function tracksOf(element: Element): FakeTextTracks {
  return (element as unknown as { textTracks: FakeTextTracks }).textTracks
}
