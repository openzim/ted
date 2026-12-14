import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'
import legacy from '@vitejs/plugin-legacy'
import { viteStaticCopy } from 'vite-plugin-static-copy'

// What ogv.js needs at runtime to play WebM (VP8 or VP9, Vorbis or Opus) where the
// browser cannot: its workers, demuxer and decoders, single-threaded as used here.
// The rest of its distribution (Ogg, Theora, AV1, multithreaded and SIMD builds)
// is left out of the ZIM.
const OGV_FILES = [
  'ogv-worker-audio.js',
  'ogv-worker-video.js',
  'ogv-demuxer-webm-wasm.{js,wasm}',
  'ogv-decoder-audio-{opus,vorbis}-wasm.{js,wasm}',
  'ogv-decoder-video-{vp8,vp9}-wasm.{js,wasm}',
  'COPYING',
  '{COPYING,LICENSE,PATENTS}-{nestegg,opus,vorbis,ogg,vpx}.txt'
]

// https://vitejs.dev/config/
export default defineConfig({
  // everything is addressed relatively: a ZIM is served from an arbitrary prefix
  base: './',
  plugins: [
    vue({
      template: {
        compilerOptions: {
          // Video.js 10 and the ogv.js fallback are native custom elements
          isCustomElement: (tag) => ['video-player', 'video-skin', 'ogvjs-video'].includes(tag)
        }
      }
    }),
    vuetify({ autoImport: true }),
    legacy({
      targets: ['fully supports es6'],
      modernPolyfills: true
    }),
    viteStaticCopy({
      targets: OGV_FILES.map((file) => ({
        src: `node_modules/ogv/dist/${file}`,
        dest: 'assets/ogvjs',
        rename: { stripBase: true }
      }))
    })
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  build: {
    outDir: '../scraper/src/ted2zim/zimui',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1000
  },
  server: {
    port: 5173
  },
  preview: {
    port: 5173
  }
})
