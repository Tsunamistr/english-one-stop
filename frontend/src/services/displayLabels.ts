// Display-only labels for bundled Chinese question-bank metadata.
// Stored titles, subjects and bank names stay untouched, so imports, matching
// and existing data continue to work. In Chinese UI mode the original value is
// returned unchanged; in English mode default names are shown in English.
import { uiLanguage } from './uiLanguage'

const EXACT_BANK_NAMES: Array<[RegExp, string]> = [
  [/^考研英语（一）$|^考研英语一$/g, 'Postgraduate English I'],
  [/^考研英语（二）$|^考研英语二$/g, 'Postgraduate English II'],
  [/^考研英语$/g, 'Postgraduate English'],
]

const PAPER_RULES: Array<[RegExp, string]> = [
  [/^(\d{4})\s*年\s*考研英语（一）\s*真题$/g, '$1 Postgraduate English I'],
  [/^(\d{4})\s*年\s*考研英语（二）\s*真题$/g, '$1 Postgraduate English II'],
  [/^(\d{4})\s*年\s*英语（一）\s*真题$/g, '$1 Postgraduate English I'],
  [/^(\d{4})\s*年\s*英语（二）\s*真题$/g, '$1 Postgraduate English II'],
  [/^(\d{4})\s*年\s*考研英语一\s*真题?$/g, '$1 Postgraduate English I'],
  [/^(\d{4})\s*年\s*考研英语二\s*真题?$/g, '$1 Postgraduate English II'],
  [/^(\d{4})\s*年\s*考研英语一\s*$/g, '$1 Postgraduate English I'],
  [/^(\d{4})\s*年\s*考研英语二\s*$/g, '$1 Postgraduate English II'],
  [/^(\d{4})\s*年\s*英语一\s*真题?$/g, '$1 Postgraduate English I'],
  [/^(\d{4})\s*年\s*英语二\s*真题?$/g, '$1 Postgraduate English II'],
  [/^(\d{4})\s*年\s*考研英语一\s*(.+)$/g, '$1 Postgraduate English I · $2'],
  [/^(\d{4})\s*年\s*考研英语二\s*(.+)$/g, '$1 Postgraduate English II · $2'],
  [/^(\d{8})[（(]整卷[）)]$/g, 'Paper $1'],
]

const SUBJECT_RULES: Array<[RegExp, string]> = [
  [/^英语（一）$/g, 'English I'],
  [/^英语（二）$/g, 'English II'],
  [/^英语一$/g, 'English I'],
  [/^英语二$/g, 'English II'],
]

function applyRules(value: string, rules: Array<[RegExp, string]>): string {
  const input = (value || '').trim()
  if (!input) return input
  for (const [pattern, replacement] of rules) {
    pattern.lastIndex = 0
    if (pattern.test(input)) {
      pattern.lastIndex = 0
      return input.replace(pattern, replacement).trim()
    }
  }
  return input
}

export function displayBankName(name?: string | null): string {
  const input = String(name || '').trim()
  if (!input) return ''
  if (uiLanguage.value === 'zh') return input
  for (const [pattern, replacement] of EXACT_BANK_NAMES) {
    pattern.lastIndex = 0
    if (pattern.test(input)) {
      pattern.lastIndex = 0
      return input.replace(pattern, replacement)
    }
  }
  return input
}

export function displayPaperTitle(title?: string | null): string {
  const input = String(title || '').trim()
  if (!input) return ''
  if (uiLanguage.value === 'zh') return input
  const exact = applyRules(input, PAPER_RULES)
  if (exact !== input) return exact
  // Also handle a leading year followed by a longer custom title.
  return input
    .replace(/^(\d{4})\s*年\s*考研英语（一）\s*/g, '$1 Postgraduate English I · ')
    .replace(/^(\d{4})\s*年\s*考研英语（二）\s*/g, '$1 Postgraduate English II · ')
}

export function displaySubject(subject?: string | null): string {
  const input = String(subject || '')
  if (uiLanguage.value === 'zh') return input
  return applyRules(input, SUBJECT_RULES)
}

export function displayKindLabel(label?: string | null, kind?: string | null): string {
  const typed = String(kind || '').toLowerCase()
  const input = String(label || '').trim()
  if (uiLanguage.value === 'zh') {
    if (input === '翻译' || input === '作文') return input
    if (typed === 'translation') return '翻译'
    if (typed === 'writing') return '作文'
    return input
  }
  if (typed === 'translation') return 'Translation'
  if (typed === 'writing') return 'Writing'
  if (input === '翻译') return 'Translation'
  if (input === '作文') return 'Writing'
  return input
}

export function displaySubjectiveTitle(title?: string | null): string {
  const input = String(title || '').trim()
  if (!input) return ''
  if (uiLanguage.value === 'zh') return input
  return input.replace(
    /^(\d{4})\s*年?\s*英语（?([一二])）?\s*(翻译|小作文|大作文)$/,
    (_match, year: string, numeral: string, kind: string) => {
      const paper = numeral === '一' ? 'English I' : 'English II'
      const type = kind === '翻译' ? 'Translation' : kind === '小作文' ? 'Writing A' : 'Writing B'
      return `${year} ${paper} · ${type}`
    },
  )
}

export function displayProfileName(name?: string | null): string {
  const input = String(name || '').trim()
  if (!input) return ''
  if (uiLanguage.value === 'zh') return input
  if (input === '本地模型') return 'Local model'
  return input.replace(/（/g, ' · ').replace(/）/g, '').replace(/\s+·\s+/g, ' · ')
}
