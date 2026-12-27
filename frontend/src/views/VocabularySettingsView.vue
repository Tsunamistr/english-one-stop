<script setup lang="ts">
import { computed, reactive } from 'vue'
import { Eye } from 'lucide-vue-next'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import VocabularyMaintenance from '../components/VocabularyMaintenance.vue'
import {
  VOCAB_DISPLAY_OPTIONS,
  loadVocabDisplayConfig,
  saveVocabDisplayConfig,
  type VocabDisplayKey,
} from '../services/vocabularyDisplayConfig'
import { useUiLanguage } from '../services/uiLanguage'
import '../settings-hub.css'

type DisplayGroup = {
  title: string
  keys: VocabDisplayKey[]
  options: typeof VOCAB_DISPLAY_OPTIONS[number][]
}

const { t } = useUiLanguage()
const config = reactive<Record<VocabDisplayKey, boolean>>(loadVocabDisplayConfig())
const LABELS_EN: Record<VocabDisplayKey, string> = {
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
const groups = computed<DisplayGroup[]>(() => ([
  { title: t('Entry details', '词语信息'), keys: ['common_meaning', 'contextual', 'phonetic', 'part_of_speech', 'source_sentence'] },
  { title: t('Meaning & examples', '释义与例句'), keys: ['model_sentence', 'memory_hint'] },
  { title: t('Nuance & word forms', '辨析与词形变化'), keys: ['synonyms', 'antonyms', 'similar_forms', 'morphology'] },
  { title: t('Personal notes', '个人记录'), keys: ['note'] },
] as { title: string; keys: VocabDisplayKey[] }[]).map(group => ({
  ...group,
  options: group.keys.map(key => VOCAB_DISPLAY_OPTIONS.find(option => option.key === key)!),
})))

const enabledCount = computed(() => VOCAB_DISPLAY_OPTIONS.filter(option => config[option.key]).length)

function optionLabel(option: typeof VOCAB_DISPLAY_OPTIONS[number]) {
  return t(LABELS_EN[option.key] || option.label, option.label)
}

function groupEnabled(group: DisplayGroup) {
  return group.keys.filter(key => config[key]).length
}

function toggle(key: VocabDisplayKey) {
  config[key] = !config[key]
  saveVocabDisplayConfig({ ...config })
}

function setGroup(group: DisplayGroup, value: boolean) {
  group.keys.forEach(key => { config[key] = value })
  saveVocabDisplayConfig({ ...config })
}
</script>

<template>
  <div class="page settings-hub vocabulary-settings">
    <SettingsSubpageHeader
      :icon="Eye"
      :title="t('Vocabulary display', '单词本设置')"
      :subtitle="t('Choose which entry details appear in the vocabulary book. Changes are saved instantly.', '选择单词本中每个词条展示哪些内容，修改会立即生效。')"
    />

    <section v-for="group in groups" :key="group.title" class="settings-hub-group vocabulary-group">
      <div class="display-group-head">
        <div class="display-group-title">
          <h2 class="settings-hub-group-title">{{ group.title }}</h2>
          <span class="display-group-count">{{ groupEnabled(group) }} / {{ group.options.length }}</span>
        </div>
        <div class="display-group-actions">
          <button type="button" @click="setGroup(group, true)">{{ t('All on', '全部开启') }}</button>
          <button type="button" @click="setGroup(group, false)">{{ t('All off', '全部关闭') }}</button>
        </div>
      </div>
      <div class="display-options">
        <label v-for="option in group.options" :key="option.key" class="display-option">
          <span>{{ optionLabel(option) }}</span>
          <input type="checkbox" :checked="config[option.key]" :aria-label="optionLabel(option)" @change="toggle(option.key)">
        </label>
      </div>
    </section>

    <VocabularyMaintenance />

    <p class="settings-hub-brand">{{ t(`${enabledCount} of ${VOCAB_DISPLAY_OPTIONS.length} helpers on · saved on this device`, `${enabledCount} 个栏目已开启，设置保存在本机`) }}</p>
  </div>
</template>
