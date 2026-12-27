<script setup lang="ts">
import { morphologyLabel } from '../vocabulary-context'
import { useUiLanguage } from '../services/uiLanguage'
import { displayMorphologyLabel } from '../services/vocabularyLabels'
const { t } = useUiLanguage()
defineProps<{ entry: any; showMorphology: boolean; showSentence: boolean; completeMorphology?: boolean }>()
</script>
<template>
  <section v-if="showMorphology && (entry.morphology?.currentForm || (completeMorphology && (entry.morphology?.forms?.length || entry.morphology?.note)))" class="detail-section morphology-section">
    <label>{{ t('Word forms', '单词词形') }}</label>
    <p v-if="!completeMorphology || (entry.morphology.currentForm && entry.morphology.currentForm !== '词形待确认')">{{ entry.term }} → {{ entry.morphology.lemma || entry.lemma || entry.term }} · {{ displayMorphologyLabel(morphologyLabel(entry.morphology.currentForm)) }}</p>
    <p v-if="entry.morphology.ambiguous || (completeMorphology && entry.morphology.note)">{{ entry.morphology.ambiguous ? t('Multiple forms are possible: ', '可能有多种形态：') : '' }}{{ entry.morphology.note }}</p>
    <ul v-if="entry.morphology.forms?.length"><li v-for="(form, index) in entry.morphology.forms" :key="index">{{ displayMorphologyLabel(morphologyLabel(form.label)) }}{{ t(': ', '：') }}{{ form.word }}</li></ul>
  </section>
  <section v-if="showSentence && entry.generated_example?.sentence" class="detail-section model-example">
    <label>{{ t('AI example sentence', 'AI 生成例句') }}</label><blockquote>{{ entry.generated_example.sentence }}</blockquote><p>{{ entry.generated_example.translation }}</p>
  </section>
</template>
<style scoped>
p, blockquote, li { overflow-wrap: anywhere; }
blockquote { margin: .5em 0; }
ul { padding-left: 1.4em; }
</style>

