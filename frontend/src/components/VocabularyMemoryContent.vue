<script setup lang="ts">
import { computed, ref, watch, nextTick } from 'vue'
import VocabularyEnrichment from './VocabularyEnrichment.vue'
import { hasStudyField } from '../services/dailyStudyContent'
import type { VocabDisplayConfig } from '../services/vocabularyDisplayConfig'
import { useUiLanguage } from '../services/uiLanguage'
import { displayVocabLabel } from '../services/vocabularyLabels'
import { formatPhonetic } from '../services/phonetic'
const { t } = useUiLanguage()
const props = withDefaults(defineProps<{ entry: any; config: VocabDisplayConfig; expanded?: boolean; expansionToken?: number; staticContent?: boolean }>(), { expanded: true, staticContent: false })
const root = ref<HTMLElement>()
watch(() => [props.entry.id, props.expansionToken, props.expanded], async () => {
  await nextTick()
  root.value?.querySelectorAll('details').forEach(detail => { detail.open = props.expanded })
})
const groups = computed(() => [
  { key: 'source_sentence', label: displayVocabLabel('source_sentence', '真题原句'), text: props.entry.latest_sentence, source: true },
  { key: 'model_sentence', label: displayVocabLabel('model_sentence', '模型例句'), text: props.entry.generated_example?.sentence, translation: props.entry.generated_example?.translation },
  { key: 'morphology', label: displayVocabLabel('morphology', '词形变化'), text: props.entry.morphology?.currentForm },
  { key: 'synonyms', label: displayVocabLabel('synonyms', '同义词辨析'), list: props.entry.synonyms },
  { key: 'antonyms', label: displayVocabLabel('antonyms', '反义词辨析'), list: props.entry.antonyms },
  { key: 'similar_forms', label: displayVocabLabel('similar_forms', '形近词辨析'), list: [...(props.entry.local_similar || []).map((item: any) => ({ ...item, local: true })), ...(props.entry.similar_forms || [])] },
  { key: 'memory_hint', label: displayVocabLabel('memory_hint', '记忆提示'), text: props.entry.memory_hint },
  { key: 'note', label: displayVocabLabel('note', '我的笔记'), text: props.entry.note },
  ].filter(group => (props.config[group.key as keyof VocabDisplayConfig]) && (props.staticContent ? hasStudyField(props.entry, group.key as keyof VocabDisplayConfig) : group.text || group.list?.length)))
</script>
<template>
  <div ref="root" class="vocab-memory-content">
    <section v-if="config.common_meaning || config.part_of_speech || config.phonetic" class="review-meaning-block detail-section">
      <div class="review-meaning-heading"><small v-if="config.common_meaning">{{ t('Common meaning', '常用释义') }}</small><span v-if="config.part_of_speech && entry.part_of_speech" class="review-part-of-speech">{{ entry.part_of_speech }}</span><span v-if="config.phonetic && entry.phonetic" class="review-phonetic">{{ formatPhonetic(entry.phonetic) }}</span></div>
      <strong v-if="config.common_meaning">{{ entry.common_meaning || entry.contextual_meaning || t('Meaning pending', '释义待补充') }}</strong>
    </section>
    <section v-if="config.contextual && entry.contextual_meaning" class="memory-layer memory-layer-static contextual-meaning"><h4>{{ t('Contextual meaning', '语境释义') }}</h4><p>{{ entry.contextual_meaning }}</p></section>
    <template v-for="group in groups" :key="group.key">
    <component :is="props.staticContent ? 'section' : 'details'" v-if="!group.source" class="memory-layer" :open="props.staticContent ? undefined : props.expanded">
      <component :is="props.staticContent ? 'h4' : 'summary'">{{ group.label }}</component>
      <VocabularyEnrichment v-if="group.key === 'morphology'" :entry="entry" :show-morphology="true" :show-sentence="false" :complete-morphology="props.staticContent" />
      <ul v-else-if="group.list" class="discrimination-list"><li v-for="(item, index) in group.list" :key="index"><strong>{{ item.word }}</strong><span>{{ item.note }}<em v-if="item.local" class="source-tag">{{ t('Local', '本地') }}</em></span></li></ul>
      <template v-else><p>{{ group.text }}</p><p v-if="group.translation">{{ group.translation }}</p></template>
    </component>
    <section v-else class="memory-layer memory-layer-static">
      <h4>{{ group.label }}</h4>
      <p>{{ group.text }}</p><small v-if="entry.occurrences?.length">{{ entry.occurrences[0].year || t('Unknown year', '未知年份') }} · {{ entry.occurrences[0].unit_title || entry.occurrences[0].unit_type || '' }}</small>
    </section>
    </template>
  </div>
</template>
<style scoped>
.vocab-memory-content { min-width:0; }
.review-meaning-heading { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 8px; margin-bottom: 7px; }
.review-meaning-heading small { color: var(--muted); font-family: var(--font-ui); font-size: .68rem; font-weight: 600; letter-spacing: .07em; line-height: 1.5; text-transform: uppercase; }
.review-part-of-speech { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 4px; background: var(--primary-soft); color: var(--ink); font-family: var(--font-ui); font-size: .72rem; font-weight: 600; line-height: 1.45; }
.review-phonetic { color: var(--muted); font-family: var(--font-reading); font-size: .86rem; line-height: 1.4; }
.review-meaning-block strong { display:block; color: var(--ink); font-family: var(--font-ui); font-size: 1rem; font-weight: 650; line-height: 1.6; overflow-wrap:anywhere; }
.memory-layer { border-top:1px solid var(--line); padding:8px 0; }
.memory-layer summary { cursor:pointer; min-height:36px; align-content:center; font-weight:600; }
.memory-layer p,.memory-layer li,.review-meaning-block { overflow-wrap:anywhere; }
</style>
