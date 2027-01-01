import { ref } from 'vue'
import { readLocal, writeLocal } from './storageKeys'

export type UiLanguage = 'en' | 'zh'

const STORAGE_KEY = 'ui-language'

function initialLanguage(): UiLanguage {
  try {
    const stored = readLocal(STORAGE_KEY)
    if (stored === 'zh' || stored === 'en') return stored
  } catch {
    // localStorage is unavailable in non-browser contexts.
  }
  return 'en'
}

export const uiLanguage = ref<UiLanguage>(initialLanguage())

export function setUiLanguage(language: UiLanguage) {
  uiLanguage.value = language === 'zh' ? 'zh' : 'en'
  try {
    writeLocal(STORAGE_KEY, uiLanguage.value)
  } catch {
    // Preference still applies for this page view when storage is blocked.
  }
}

/** Translate a short UI string in the current interface language. */
export function t(english: string, chinese: string): string {
  return uiLanguage.value === 'zh' ? chinese : english
}

export function useUiLanguage() {
  return { uiLanguage, setUiLanguage, t }
}
