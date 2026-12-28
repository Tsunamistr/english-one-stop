<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Check, LoaderCircle, Plus, Search, Sparkles } from 'lucide-vue-next'
import PronunciationButtons from './PronunciationButtons.vue'
import { get, post } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { formatPhonetic } from '../services/phonetic'
import { loadSpeechStatus, voiceStatus } from '../services/pronunciation'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()
const emit = defineEmits<{ (event: 'changed'): void; (event: 'open', id: number): void }>()

const query = ref('')
const result = ref<any>(null)
const loading = ref(false)
const adding = ref('')
const error = ref('')
const notice = ref('')
const samples = ['abandon', 'significant', 'acquire', 'assess']
let debounceTimer: ReturnType<typeof setTimeout> | undefined
let lookupToken = 0
let disposed = false
let noticeTimer: ReturnType<typeof setTimeout> | undefined

function showNotice(message: string) {
  notice.value = message
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = '' }, 2800)
}

async function lookup(word: string) {
  const token = ++lookupToken
  loading.value = true
  error.value = ''
  notice.value = ''
  try {
    const response: any = await get(`/dictionary/lookup?q=${encodeURIComponent(word)}`)
    if (disposed || token !== lookupToken) return
    result.value = response
  } catch (cause) {
    if (disposed || token !== lookupToken) return
    result.value = null
    error.value = apiErrorText(cause, t('Could not look up this word.', '无法查询这个单词。'))
  } finally {
    if (!disposed && token === lookupToken) loading.value = false
  }
}

watch(query, value => {
  if (debounceTimer) clearTimeout(debounceTimer)
  const word = value.trim()
  error.value = ''
  notice.value = ''
  if (!word) {
    lookupToken++
    result.value = null
    loading.value = false
    return
  }
  loading.value = true
  debounceTimer = setTimeout(() => { void lookup(word) }, 260)
})

function chooseSample(word: string) { query.value = word }
function chooseSuggestion(word: string) { query.value = word }

async function addFromDictionary() {
  const entry = result.value?.entry
  if (!entry || adding.value) return
  adding.value = 'dictionary'
  error.value = ''
  try {
    const response: any = await post('/vocabulary/from-dictionary', {
      term: result.value?.resolved_from || entry.word,
      source_kind: 'dictionary',
    })
    if (disposed) return
    if (result.value) {
      result.value.existing = {
        id: response.entry_id,
        term: entry.word,
        study_status: response.study_status || 'learning',
        translation_status: response.translation_status || 'ready',
        next_review_at: response.next_review_at || null,
        phonetic: response.phonetic || '',
        common_meaning: response.common_meaning || '',
      }
    }
    emit('changed')
    showNotice(response.is_new ? t('Added to vocabulary. It is ready for review.', '已加入单词本，可进入复习。') : t('Already in your vocabulary — encounter count updated.', '已在单词本中，已更新遇见次数。'))
  } catch (cause) {
    error.value = apiErrorText(cause, t('Could not add this word to the vocabulary.', '无法加入单词本。'))
  } finally {
    if (!disposed) adding.value = ''
  }
}

async function addWithAi() {
  const word = query.value.trim()
  if (!word || adding.value) return
  adding.value = 'ai'
  error.value = ''
  try {
    const response: any = await post('/vocabulary', { term: word, source_kind: 'unknown' })
    if (disposed) return
    emit('changed')
    showNotice(response.translation_status === 'ready'
      ? t('Added to vocabulary.', '已加入单词本。')
      : t('Added to vocabulary. AI will fill in the meaning in the background.', '已加入单词本，AI 会在后台补全释义。'))
  } catch (cause) {
    error.value = apiErrorText(cause, t('Could not add this word to the vocabulary.', '无法加入单词本。'))
  } finally {
    if (!disposed) adding.value = ''
  }
}

function label(item: { en: string; zh: string }) { return uiLanguage.value === 'en' ? item.en : item.zh }

onMounted(() => { void loadSpeechStatus() })
onBeforeUnmount(() => {
  disposed = true
  if (debounceTimer) clearTimeout(debounceTimer)
  if (noticeTimer) clearTimeout(noticeTimer)
})
</script>

<template>
  <section class="vocab-dict-panel card" aria-labelledby="vocab-dict-title">
    <header class="vocab-panel-head">
      <span class="vocab-panel-icon" aria-hidden="true"><Search :size="19" /></span>
      <div>
        <h2 id="vocab-dict-title">{{ t('Offline dictionary', '离线词典') }}</h2>
        <p>{{ t('Look up words, phonetics, exam tags and word forms without a network connection.', '不联网也能查释义、音标、考纲标签和词形变化。') }}</p>
      </div>
    </header>
    <div class="vocab-dict-search" :class="{ loading }">
      <Search :size="16" aria-hidden="true" />
      <input
        v-model="query" type="search" autocomplete="off" autocapitalize="off" spellcheck="false"
        :placeholder="t('Search a word…', '输入英文单词…')"
        :aria-label="t('Search the offline dictionary', '查询离线词典')"
        @keydown.esc="query = ''"
      >
      <LoaderCircle v-if="loading" class="vocab-dict-spinner" :size="16" aria-hidden="true" />
    </div>
    <p v-if="notice" class="vocab-dict-notice" role="status">{{ notice }}</p>
    <p v-if="error" class="vocab-panel-error" role="alert">{{ error }}</p>

    <div v-if="!query.trim()" class="vocab-dict-samples">
      <span>{{ t('Try:', '试试：') }}</span>
      <button v-for="word in samples" :key="word" type="button" @click="chooseSample(word)">{{ word }}</button>
    </div>
    <article v-else-if="result && result.found && result.entry" class="vocab-dict-entry">
      <div class="vocab-dict-entry-head">
        <div class="vocab-dict-wordline">
          <strong class="vocab-dict-word">{{ result.entry.word }}</strong>
          <span v-if="result.entry.phonetic" class="vocab-dict-phonetic">{{ formatPhonetic(result.entry.phonetic) }}</span>
          <PronunciationButtons v-if="voiceStatus.loaded && voiceStatus.available" :text="result.entry.word" owner-id="vocabulary-dictionary" />
        </div>
        <div class="vocab-dict-actions">
          <button
            v-if="!result.existing" class="button compact vocab-dict-add" type="button"
            :disabled="Boolean(adding)" @click="addFromDictionary"
          ><LoaderCircle v-if="adding === 'dictionary'" class="vocab-dict-spinner" :size="14" /><Plus v-else :size="14" />{{ t('Add to vocabulary', '加入单词本') }}</button>
          <template v-else>
            <span class="vocab-dict-existing"><Check :size="13" />{{ t('In wordbook', '已在单词本') }}</span>
            <button class="button ghost compact" type="button" @click="emit('open', result.existing.id)">{{ t('Open', '查看') }} →</button>
          </template>
        </div>
      </div>
      <p v-if="result.resolved_from && result.match !== 'exact'" class="vocab-dict-resolved">
        {{ t(`${result.resolved_from} → ${result.entry.word}`, `${result.resolved_from} → 原形 ${result.entry.word}`) }}
      </p>
      <div v-if="result.entry.tag_labels?.length || result.entry.collins || result.entry.oxford" class="vocab-dict-tags">
        <span v-for="tag in result.entry.tag_labels" :key="tag.code" class="vocab-dict-tag">{{ label(tag) }}</span>
        <span v-if="result.entry.oxford" class="vocab-dict-tag subtle">Oxford 3000</span>
        <span v-if="result.entry.collins" class="vocab-dict-tag subtle">{{ t(`Collins ${result.entry.collins}★`, `柯林斯 ${result.entry.collins} 星`) }}</span>
      </div>
      <p v-if="result.entry.summary" class="vocab-dict-summary">{{ result.entry.summary }}</p>
      <p v-else-if="result.entry.meanings?.length" class="vocab-dict-summary">{{ result.entry.meanings.join('；') }}</p>
      <details v-if="result.entry.exchange?.length" class="vocab-dict-forms">
        <summary>{{ t('Word forms', '词形变化') }}</summary>
        <ul>
          <li v-for="form in result.entry.exchange" :key="form.code + form.form"><span>{{ uiLanguage === 'en' ? form.label_en : form.label_zh }}</span><strong>{{ form.form }}</strong></li>
        </ul>
      </details>
    </article>
    <div v-else-if="result && !result.found && !loading" class="vocab-dict-missing">
      <p>{{ t('Not in the offline dictionary yet.', '离线词典暂未收录这个词。') }}</p>
      <div v-if="result.suggestions?.length" class="vocab-dict-suggestions">
        <span>{{ t('Did you mean', '你可能想查') }}</span>
        <button v-for="item in result.suggestions" :key="item.word" type="button" @click="chooseSuggestion(item.word)">{{ item.word }}</button>
      </div>
      <button class="button secondary compact" type="button" :disabled="Boolean(adding)" @click="addWithAi">
        <LoaderCircle v-if="adding === 'ai'" class="vocab-dict-spinner" :size="14" /><Sparkles v-else :size="14" />{{ t('Add with AI translation', '用 AI 翻译并加入单词本') }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.vocab-dict-panel { display: flex; flex-direction: column; gap: 11px; min-width: 0; padding: 16px 18px; }
.vocab-panel-head { display: grid; grid-template-columns: 36px minmax(0, 1fr); gap: 11px; align-items: start; }
.vocab-panel-icon { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 10px; background: var(--primary-soft); color: var(--primary); }
.vocab-panel-head h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.02rem; font-weight: 650; line-height: 1.35; letter-spacing: -.01em; }
.vocab-panel-head p { margin: 3px 0 0; max-width: 46ch; color: var(--muted); font-size: .8rem; line-height: 1.55; text-wrap: pretty; }
.vocab-dict-search { display: flex; align-items: center; gap: 9px; min-height: 42px; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: 11px; background: var(--surface); color: var(--muted); transition: border-color .16s ease, box-shadow .16s ease; }
.vocab-dict-search:focus-within { border-color: var(--primary); box-shadow: 0 0 0 3px var(--focus); color: var(--primary); }
.vocab-dict-search input { flex: 1; min-width: 0; height: 40px; border: 0; outline: 0; background: transparent; color: var(--ink); font: inherit; font-size: .9rem; }
.vocab-dict-search input::placeholder { color: var(--muted); }
.vocab-dict-search input::-webkit-search-cancel-button { cursor: pointer; }
.vocab-dict-spinner { animation: vocab-dict-spin .9s linear infinite; flex: none; }
@keyframes vocab-dict-spin { to { transform: rotate(360deg); } }
.vocab-dict-samples { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; color: var(--muted); font-size: .76rem; }
.vocab-dict-samples button, .vocab-dict-suggestions button { border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px; background: var(--bg-soft); color: var(--ink-soft); font: inherit; font-size: .76rem; font-weight: 550; cursor: pointer; transition: border-color .16s ease, color .16s ease, background-color .16s ease; }
.vocab-dict-samples button:hover, .vocab-dict-suggestions button:hover { border-color: color-mix(in srgb, var(--primary) 36%, var(--line)); background: var(--primary-faint); color: var(--primary); }
.vocab-dict-notice { margin: 0; padding: 7px 10px; border-radius: 9px; background: var(--primary-faint); color: var(--primary); font-size: .78rem; line-height: 1.5; }
.vocab-panel-error { margin: 0; color: var(--danger); font-size: .8rem; line-height: 1.5; }
.vocab-dict-entry { display: grid; gap: 8px; padding: 12px 13px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); min-width: 0; }
.vocab-dict-entry-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; }
.vocab-dict-wordline { display: flex; flex-wrap: wrap; align-items: baseline; gap: 5px 10px; min-width: 0; }
.vocab-dict-word { color: var(--ink); font-family: var(--font-display); font-size: 1.35rem; font-weight: 650; line-height: 1.25; letter-spacing: -.015em; }
.vocab-dict-phonetic { color: var(--muted); font-family: var(--font-reading); font-size: .88rem; }
.vocab-dict-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.vocab-dict-add { gap: 6px; }
.vocab-dict-existing { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 999px; background: var(--primary-soft); color: var(--primary); font-size: .76rem; font-weight: 600; line-height: 1.4; white-space: nowrap; }
.vocab-dict-resolved { margin: 0; color: var(--muted); font-size: .75rem; line-height: 1.45; }
.vocab-dict-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.vocab-dict-tag { padding: 2px 8px; border-radius: 999px; background: var(--primary-soft); color: var(--primary); font-size: .69rem; font-weight: 600; line-height: 1.5; white-space: nowrap; }
.vocab-dict-tag.subtle { border: 1px solid var(--line); background: var(--bg-soft); color: var(--muted); font-weight: 550; }
.vocab-dict-summary { margin: 0; color: var(--ink-soft); font-size: .85rem; line-height: 1.65; overflow-wrap: anywhere; text-wrap: pretty; }
.vocab-dict-forms { border-top: 1px solid var(--line); padding-top: 7px; }
.vocab-dict-forms summary { color: var(--muted); font-size: .75rem; font-weight: 600; line-height: 1.5; cursor: pointer; }
.vocab-dict-forms ul { display: flex; flex-wrap: wrap; gap: 5px 12px; margin: 7px 0 0; padding: 0; list-style: none; }
.vocab-dict-forms li { display: inline-flex; align-items: baseline; gap: 5px; font-size: .76rem; line-height: 1.5; }
.vocab-dict-forms li span { color: var(--muted); }
.vocab-dict-forms li strong { color: var(--ink); font-weight: 600; }
.vocab-dict-missing { display: grid; justify-items: start; gap: 8px; padding: 11px 13px; border: 1px dashed var(--line-strong); border-radius: 12px; background: var(--bg-soft); }
.vocab-dict-missing p { margin: 0; color: var(--muted); font-size: .82rem; line-height: 1.5; }
.vocab-dict-suggestions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; color: var(--muted); font-size: .76rem; }
@media (prefers-reduced-motion: reduce) { .vocab-dict-spinner { animation: none; } }
</style>
