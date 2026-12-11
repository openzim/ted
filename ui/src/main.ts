import '@fontsource-variable/inter'
import './assets/main.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ResizeObserver from 'resize-observer-polyfill'

import App from './App.vue'
import router from './router'
import loadI18n from './plugins/i18n'
import loadVuetify from './plugins/vuetify'

if (typeof window.ResizeObserver === 'undefined') {
  window.ResizeObserver = ResizeObserver
}

loadI18n()
  .then((i18n) => {
    const app = createApp(App)
    app.use(createPinia())
    app.use(i18n)
    app.use(loadVuetify())
    app.use(router)
    app.mount('#app')
  })
  .catch((error) => {
    console.error('Failed to initialize application:', error)
    const root = document.getElementById('app')
    if (root) root.textContent = 'This content could not be loaded.'
  })
