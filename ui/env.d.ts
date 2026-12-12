/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, unknown>
  export default component
}

// The ogv.js distribution ships without type declarations.
// Ported from openzim/youtube (zimui/src/types/ogv.d.ts), GPL-3.0 like this project.
declare module 'ogv' {
  export interface OGVTimeRanges {
    readonly length: number
    start(index: number): number
    end(index: number): number
  }

  export class OGVPlayer {
    src: string
    poster: string
    loop: boolean
    autoplay: boolean
    preload: string
    controls: boolean
    currentTime: number
    duration: number
    playbackRate: number
    volume: number
    muted: boolean
    defaultMuted: boolean
    /** Stops playback and frees the decoders; playing again starts over */
    stop(): void
    readonly paused: boolean
    readonly ended: boolean
    readonly seeking: boolean
    readonly readyState: number
    readonly networkState: number
    readonly error: unknown
    readonly currentSrc: string
    readonly videoWidth: number
    readonly videoHeight: number
    readonly played: OGVTimeRanges
    readonly buffered: OGVTimeRanges
    readonly seekable: OGVTimeRanges
    play(): Promise<void> | void
    pause(): void
    load(): void
    canPlayType?(type: string): string
    addEventListener(
      type: string,
      listener: EventListenerOrEventListenerObject,
      options?: AddEventListenerOptions
    ): void
    removeEventListener(type: string, listener: EventListenerOrEventListenerObject): void
  }

  export const OGVCompat: {
    supported(name: string): boolean
  }

  export const OGVLoader: {
    base: string
  }
}
