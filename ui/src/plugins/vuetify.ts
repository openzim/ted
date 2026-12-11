// Core styles only: Vuetify's utility classes (ma-2, d-flex…) weigh a megabyte
// once compiled for old browsers, and we use a dozen of them, see main.css
import 'vuetify/styles/core'
import { createVuetify, type ThemeDefinition } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'
import { createVueI18nAdapter } from 'vuetify/locale/adapters/vue-i18n'
import { useI18n } from 'vue-i18n'
import { availableLocales, i18n, isRtl } from '@/plugins/i18n'

// TED's brand red, on a neutral black and white scale
export const TED_RED = '#EB0028'

const light: ThemeDefinition = {
  dark: false,
  colors: {
    primary: TED_RED,
    secondary: '#121212',
    background: '#FFFFFF',
    surface: '#FFFFFF',
    'surface-variant': '#F6F6F6',
    'on-surface-variant': '#121212'
  }
}

export default function loadVuetify() {
  return createVuetify({
    icons: {
      defaultSet: 'mdi',
      aliases,
      sets: { mdi }
    },
    locale: {
      adapter: createVueI18nAdapter({ i18n, useI18n }),
      rtl: Object.fromEntries(availableLocales.map((code) => [code, isRtl(code)]))
    },
    theme: {
      defaultTheme: 'light',
      themes: { light }
    }
  })
}
