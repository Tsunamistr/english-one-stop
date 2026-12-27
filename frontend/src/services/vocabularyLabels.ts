import { t } from './uiLanguage'

const VOCAB_LABEL_EN: Record<string, string> = {
  common_meaning: 'Common meaning',
  contextual: 'Contextual meaning',
  phonetic: 'Phonetics',
  part_of_speech: 'Part of speech',
  source_sentence: 'Exam sentence',
  model_sentence: 'AI example sentence',
  memory_hint: 'Memory hint',
  synonyms: 'Synonyms',
  antonyms: 'Antonyms',
  similar_forms: 'Similar forms',
  morphology: 'Word forms',
  note: 'My notes',
}

const MORPH_EN: Record<string, string> = {
  '原形': 'Base form',
  '现在式': 'Present tense',
  '过去式': 'Past tense',
  '过去分词': 'Past participle',
  '现在分词': 'Present participle',
  '动名词': 'Gerund',
  '第三人称单数': 'Third-person singular',
  '复数': 'Plural',
  '单数': 'Singular',
  '比较级': 'Comparative',
  '最高级': 'Superlative',
  '不可数': 'Uncountable',
  '固定短语': 'Fixed phrase',
}

export function displayVocabLabel(key: string, fallback = '') {
  const chinese = fallback || key
  return t(VOCAB_LABEL_EN[key] || chinese, chinese)
}

export function displayMorphologyLabel(label: string) {
  const value = String(label || '')
  if (!value) return ''
  if (value === '词形待确认') return t('Form needs confirmation', '词形待确认')
  return t(MORPH_EN[value] || value, value)
}
