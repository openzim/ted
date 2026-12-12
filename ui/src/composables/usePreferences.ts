import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { findLocale, readerLanguages } from '@/plugins/i18n'
import { ALL, AUTO, OFF, useMainStore } from '@/stores/main'

/**
 * What the preferences of the reader mean in this ZIM, for this interface.
 */
export function usePreferences() {
  const store = useMainStore()
  const { locale } = useI18n()

  /** Languages of the reader, read again when they change the one of the interface */
  const wantedLanguages = computed(() => {
    void locale.value
    return readerLanguages()
  })

  /**
   * Language talks are listed and read in, null for all talks under their
   * default title. By default, the language of the reader when the ZIM has
   * talks in it.
   */
  const talkLanguage = computed<string | null>(() => {
    const wanted = store.settings.talkLanguage
    if (wanted === ALL) return null
    if (wanted !== AUTO && store.languageCodes.includes(wanted)) return wanted
    return findLocale(wantedLanguages.value, store.languageCodes)
  })

  /**
   * Language of the subtitles to show for a talk, null for none.
   *
   * audioLanguage: language spoken in the talk
   * available: codes of the subtitles the talk has
   * readLanguage: language the talk is read in
   */
  function subtitleFor(
    audioLanguage: string,
    available: readonly string[],
    readLanguage: string | null
  ): string | null {
    const wanted = store.settings.subtitles
    if (wanted === OFF) return null
    // a language this ZIM does not have at all was chosen in another ZIM
    if (wanted !== AUTO && store.languageCodes.includes(wanted)) {
      return available.includes(wanted) ? wanted : null
    }
    // automatic: subtitles are for who does not read the language spoken
    const language = readLanguage ?? findLocale(wantedLanguages.value, available)
    if (!language || language === audioLanguage) return null
    return available.includes(language) ? language : null
  }

  return { talkLanguage, subtitleFor, wantedLanguages }
}
