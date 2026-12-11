/**
 * ogv.js media component for Video.js 10: plays WebM in browsers which cannot.
 *
 * Ported from openzim/youtube (zimui/src/plugins/ogvjs-video.ts), GPL-3.0 like
 * this project. What differs here: subtitles. ogv.js draws on a canvas and knows
 * nothing about text tracks, so the `<track>` children of this element are handed
 * to a hidden native `<video>`, which loads and parses them, and the cues of the
 * showing track are drawn over the canvas by this element.
 *
 * Video.js 10 replaced the "techs" of Video.js 8 with media components: a custom
 * element exposing the subset of the HTMLMediaElement API used by the player.
 *
 * This module is heavy and only useful to few browsers: import it dynamically.
 */
import { MediaAttachMixin } from '@videojs/html'
import { OGVCompat, OGVLoader, OGVPlayer } from 'ogv'

// Workers and WebAssembly files of ogv.js, copied there by the build. Relative to
// index.html, the only document of the application: a ZIM is served from an
// arbitrary prefix.
const OGV_BASE = './assets/ogvjs'

const MEDIA_EVENTS = [
  'loadstart',
  'suspend',
  'abort',
  'error',
  'emptied',
  'stalled',
  'loadedmetadata',
  'loadeddata',
  'canplay',
  'canplaythrough',
  'playing',
  'waiting',
  'seeking',
  'seeked',
  'ended',
  'durationchange',
  'timeupdate',
  'progress',
  'play',
  'pause',
  'ratechange',
  'resize',
  'volumechange'
] as const

// How often the cues drawn over the video are checked against the time, in ms:
// ogv.js does not say how often it fires `timeupdate`
const CUES_INTERVAL = 200

/** Whether ogv.js can run in this browser. */
export const isOgvJSSupported = () => OGVCompat.supported('OGVPlayer')

const MediaAttachBase = MediaAttachMixin(HTMLElement) as new () => HTMLElement & {
  connectedCallback(): void
  disconnectedCallback(): void
}

class OgvJSVideoElement extends MediaAttachBase {
  static get observedAttributes() {
    return ['src', 'poster', 'loop', 'autoplay', 'preload', 'muted', 'playback-rate']
  }

  readonly #player: OGVPlayer
  // never plays anything: only there for the browser to load text tracks
  readonly #trackHost: HTMLVideoElement
  readonly #cues: HTMLElement
  readonly #trackObserver: MutationObserver
  #cuesTimer: ReturnType<typeof setInterval> | null = null
  #shownCues = ''
  #autoplay = false
  #hasStarted = false
  /** whether ogv.js took a request to play: it is asked once, not at every media event */
  #startRequested = false

  constructor() {
    super()
    OGVLoader.base = OGV_BASE
    this.#player = new OGVPlayer()
    const shadow = this.attachShadow({ mode: 'open' })
    const style = document.createElement('style')
    style.textContent = `
      :host { display: block; position: relative; width: 100%; height: 100%; }
      :host > * { width: 100%; height: 100%; }
      canvas { width: 100% !important; height: 100% !important; object-fit: contain; }
      video { display: none; }
      .cues {
        position: absolute;
        inset: auto 0 12%;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 2px;
        box-sizing: border-box;
        height: auto;
        padding: 0 4%;
        pointer-events: none;
        text-align: center;
        font-size: clamp(14px, 2.6cqw, 40px);
        line-height: 1.35;
        color: #fff;
      }
      .cues > span {
        padding: 0 0.3em;
        background: rgba(0, 0, 0, 0.8);
        white-space: pre-line;
      }
      :host { container-type: inline-size; }
    `
    this.#trackHost = document.createElement('video')
    this.#trackHost.preload = 'none'
    this.#cues = document.createElement('div')
    this.#cues.className = 'cues'
    this.#cues.setAttribute('part', 'cues')
    shadow.append(style, this.#player as unknown as Node, this.#trackHost, this.#cues)
    this.#trackObserver = new MutationObserver(() => this.#syncTracks())
    for (const type of MEDIA_EVENTS) {
      this.#player.addEventListener(type, () => {
        this.dispatchEvent(new Event(type, { bubbles: true, composed: true }))
      })
    }
    // ogv.js stubs out `<video>`'s autoplay handling (its `autoplay` property is
    // a no-op that always reads `false`), so start playback ourselves as soon
    // as the media can play.
    for (const type of ['loadeddata', 'canplay'] as const) {
      this.#player.addEventListener(type, () => this.#startPlayback())
    }
    this.#player.addEventListener('playing', () => {
      this.#hasStarted = true
    })
    for (const type of ['timeupdate', 'seeked'] as const) {
      this.#player.addEventListener(type, () => this.#drawCues())
    }
    this.#trackHost.textTracks.addEventListener('change', () => this.#drawCues())
  }

  #startPlayback() {
    // Only start playback once: later media events must not resume a video the
    // user has paused.
    if (!this.#autoplay || this.#hasStarted || this.#startRequested) return
    try {
      const request = this.#player.play()
      this.#startRequested = true
      void Promise.resolve(request).catch(() => {
        // Autoplay policies can reject before a user gesture; the play button
        // stays available in that case.
      })
    } catch {
      // ogv.js throws while the media is still loading; a media event retries.
    }
  }

  /** Give the hidden video a copy of the `<track>` children of this element */
  #syncTracks() {
    this.#trackHost.replaceChildren(
      ...Array.from(this.children)
        .filter((child) => child instanceof HTMLTrackElement)
        .map((track) => track.cloneNode(true))
    )
    this.#drawCues()
  }

  /** Draw the cues of the showing track which are current, if any */
  #drawCues() {
    const time = this.currentTime
    const current: VTTCue[] = []
    for (const track of Array.from(this.#trackHost.textTracks)) {
      if (track.mode !== 'showing' || !['subtitles', 'captions'].includes(track.kind)) continue
      // the browser only knows the time of the hidden video, which never moves:
      // `activeCues` is of no use
      for (const cue of Array.from(track.cues ?? [])) {
        if (cue.startTime <= time && time < cue.endTime) current.push(cue as VTTCue)
      }
    }
    const signature = current.map((cue) => `${cue.startTime}:${cue.text}`).join('\n')
    if (signature === this.#shownCues) return
    this.#shownCues = signature
    this.#cues.replaceChildren(
      ...current.map((cue) => {
        const line = document.createElement('span')
        // lets a right-to-left language read right-to-left whatever the page
        line.dir = 'auto'
        if (typeof cue.getCueAsHTML === 'function') line.append(cue.getCueAsHTML())
        else line.textContent = cue.text
        return line
      })
    )
  }

  connectedCallback() {
    super.connectedCallback()
    // Attribute-backed values are applied by `attributeChangedCallback`. Do not
    // re-read them here: the element is usually configured through properties
    // (Vue binds `src`, `loop`, `autoplay`, ... as properties), and re-applying
    // the absent attributes would reset those values to their defaults.
    this.#syncTracks()
    this.#trackObserver.observe(this, { childList: true })
    this.#cuesTimer = setInterval(() => this.#drawCues(), CUES_INTERVAL)
    this.#startPlayback()
  }

  disconnectedCallback() {
    this.#player.pause()
    // ends the decoders: ogv.js keeps two workers and their WebAssembly memory
    // alive otherwise, for every talk watched
    this.#player.stop()
    this.#hasStarted = false
    this.#startRequested = false
    this.#trackObserver.disconnect()
    if (this.#cuesTimer) clearInterval(this.#cuesTimer)
    this.#cuesTimer = null
    super.disconnectedCallback()
  }

  attributeChangedCallback(name: string, _oldValue: string | null, newValue: string | null) {
    switch (name) {
      case 'src':
        this.src = newValue ?? ''
        break
      case 'poster':
        this.poster = newValue ?? ''
        break
      case 'preload':
        this.preload = newValue ?? ''
        break
      case 'loop':
        this.loop = newValue !== null
        break
      case 'autoplay':
        this.autoplay = newValue !== null
        break
      case 'muted':
        this.muted = newValue !== null
        break
      case 'playback-rate':
        this.playbackRate = Number(newValue) || 1
        break
    }
  }

  get adapter() {
    return this.#player
  }

  /** Text tracks made from the `<track>` children of this element */
  get textTracks() {
    return this.#trackHost.textTracks
  }

  get src() {
    return this.#player.src
  }

  set src(value: string) {
    this.#player.src = value
    this.#startPlayback()
  }

  get currentSrc() {
    return this.#player.currentSrc
  }

  get poster() {
    return this.#player.poster
  }

  set poster(value: string) {
    this.#player.poster = value
  }

  get preload() {
    return this.#player.preload
  }

  set preload(value: string) {
    this.#player.preload = value
  }

  get loop() {
    return this.#player.loop
  }

  set loop(value: boolean) {
    this.#player.loop = value
  }

  get autoplay() {
    return this.#autoplay
  }

  set autoplay(value: boolean) {
    this.#autoplay = value
    this.#startPlayback()
  }

  get controls() {
    return this.#player.controls
  }

  set controls(value: boolean) {
    this.#player.controls = value
  }

  get currentTime() {
    return this.#player.currentTime
  }

  set currentTime(value: number) {
    try {
      this.#player.currentTime = value
    } catch {
      // ogv.js throws while the media is still loading; keep the last position.
    }
  }

  get duration() {
    return Number.isFinite(this.#player.duration) ? this.#player.duration : 0
  }

  get seeking() {
    return this.#player.seeking
  }

  get paused() {
    return this.#player.paused
  }

  get ended() {
    return this.#player.ended
  }

  get volume() {
    return this.#player.volume
  }

  set volume(value: number) {
    this.#player.volume = value
  }

  get muted() {
    return this.#player.muted
  }

  set muted(value: boolean) {
    this.#player.muted = value
  }

  get defaultMuted() {
    return this.#player.defaultMuted
  }

  get playbackRate() {
    return this.#player.playbackRate || 1
  }

  set playbackRate(value: number) {
    this.#player.playbackRate = value
  }

  get played() {
    return this.#player.played
  }

  get buffered() {
    return this.#player.buffered
  }

  get seekable() {
    return this.#player.seekable
  }

  get readyState() {
    return this.#player.readyState
  }

  get networkState() {
    return this.#player.networkState
  }

  get error() {
    return this.#player.error
  }

  get videoWidth() {
    return this.#player.videoWidth
  }

  get videoHeight() {
    return this.#player.videoHeight
  }

  play() {
    return Promise.resolve(this.#player.play())
  }

  pause() {
    this.#player.pause()
  }

  load() {
    this.#player.load()
  }

  canPlayType(type: string) {
    const result = this.#player.canPlayType?.(type)
    if (result) return result
    return isOgvJSSupported() ? 'maybe' : ''
  }
}

if (!customElements.get('ogvjs-video')) {
  customElements.define('ogvjs-video', OgvJSVideoElement)
}

declare global {
  interface HTMLElementTagNameMap {
    'ogvjs-video': OgvJSVideoElement
  }
}

export { OgvJSVideoElement }
