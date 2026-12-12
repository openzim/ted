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
    background: '#F6F6F6',
    surface: '#FFFFFF',
    'on-background': '#121212',
    'on-surface': '#121212',
    // secondary text: 6.4:1 against the background
    muted: '#5B5B5B',
    // stands for a picture which is loading or missing
    placeholder: '#E2E2E2'
  }
}

// The same scale turned over, for readers whose system asks for dark pages
const dark: ThemeDefinition = {
  dark: true,
  colors: {
    primary: TED_RED,
    secondary: '#F1F1F1',
    background: '#121212',
    surface: '#1E1E1E',
    'on-background': '#F1F1F1',
    'on-surface': '#F1F1F1',
    // secondary text: 8.2:1 against the background
    muted: '#ABABAB',
    placeholder: '#2C2C2C'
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
      // light or dark as the system of the reader says, and follows it when it
      // changes: no setting of our own
      defaultTheme: 'system',
      themes: { light, dark }
    }
  })
}
