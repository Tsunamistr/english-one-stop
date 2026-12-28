<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, BookOpen, BookOpenCheck, Check, RefreshCw, X } from 'lucide-vue-next'
import PronunciationButtons from '../components/PronunciationButtons.vue'
import { get, post } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { loadSpeechStatus, speak, stop, voiceStatus } from '../services/pronunciation'
import { playKnownChime, unlockFeedbackSound } from '../services/feedbackSound'
import { formatPhonetic } from '../services/phonetic'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()
const route = useRoute()
const router = useRouter()

const overview = ref<any>({ books: [], review_due: 0, today: { known: 0, added: 0 }, total_words: 0 })
const bookKey = ref('kaoyan')
const items = ref<any[]>([])
const index = ref(0)
const phase = ref<'question' | 'revealed'>('question')
const confirmingKnown = ref(false)
const lastResult = ref<any>(null)
const finished = ref(false)
const loading = ref(true)
const sessionLoading = ref(false)
const saving = ref(false)
const error = ref('')
const actionError = ref('')
const totalRemaining = ref(0)
const sessionSummary = ref({ known: 0, added: 0 })
let disposed = false
let sessionToken = 0
// How long the meaning stays on screen after "Know it" before the next word.
const KNOWN_PREVIEW_MS = 500
// Shared with PronunciationButtons so the button mirrors auto-play state.
const STUDY_VOICE_OWNER = 'vocab-study-card'
let autoSpeakTimer: number | undefined
let lastAutoWord = ''

const books = computed(() => overview.value.books || [])
const currentBook = computed(() => books.value.find((book: any) => book.key === bookKey.value) || null)
const current = computed(() => items.value[index.value] || null)
const sessionLength = computed(() => items.value.length)
const progressLabel = computed(() => sessionLength.value ? `${Math.min(index.value + 1, sessionLength.value)} / ${sessionLength.value}` : '0 / 0')
const progressPercent = computed(() => sessionLength.value ? Math.round((index.value / sessionLength.value) * 100) : 0)
const reviewDue = computed(() => Number(overview.value.review_due || 0) + sessionSummary.value.added)
const revealedMeaning = computed(() => lastResult.value?.entry?.common_meaning || current.value?.summary || '')
const knownPreviewMeaning = computed(() => {
  const item = current.value
  if (!item) return ''
  if (item.summary) return item.summary
  return Array.isArray(item.meanings) && item.meanings.length
    ? item.meanings.join('；')
    : t('Marked as known', '已标记为认识')
})
const revealedMeanings = computed<string[]>(() => {
  if (lastResult.value?.entry?.common_meaning) return [lastResult.value.entry.common_meaning]
  return Array.isArray(current.value?.meanings) ? current.value.meanings : []
})

function bookLabel(book: any) { return uiLanguage.value === 'en' ? book.label_en : book.label_zh }
function tagLabel(tag: any) { return uiLanguage.value === 'en' ? tag.en : tag.zh }
function formLabel(form: any) { return uiLanguage.value === 'en' ? form.label_en : form.label_zh }

// Pronounce each word as it appears. Before the first click a browser may block
// audio; that attempt stays quiet and the next word (after an answer) plays.
watch(
  () => [
    current.value?.word || '',
    index.value,
    phase.value,
    loading.value,
    sessionLoading.value,
    finished.value,
    voiceStatus.loaded,
    voiceStatus.available,
  ] as const,
  ([word, , currentPhase, isLoading, isSessionLoading, isFinished, statusLoaded, statusAvailable]) => {
    if (disposed) return
    if (autoSpeakTimer !== undefined) {
      window.clearTimeout(autoSpeakTimer)
      autoSpeakTimer = undefined
    }
    const canSpeak = currentPhase === 'question' && !isLoading && !isSessionLoading && !isFinished
      && Boolean(word) && statusLoaded && statusAvailable
    if (!canSpeak) {
      lastAutoWord = ''
      if (currentPhase !== 'question' || isFinished || isLoading || isSessionLoading) void stop(STUDY_VOICE_OWNER)
      return
    }
    if (word === lastAutoWord) return
    lastAutoWord = word
    autoSpeakTimer = window.setTimeout(() => {
      autoSpeakTimer = undefined
      if (disposed) return
      // The accent list is advertised by the local speech backend (US).
      void speak(word, voiceStatus.accents[0] || 'us', STUDY_VOICE_OWNER, { quietPlaybackBlock: true })
    }, 140)
  },
)

async function loadOverview() {
  const result: any = await get('/vocabulary/study/overview')
  if (disposed) return
  overview.value = { ...overview.value, ...result, books: result.books || [] }
  const available = books.value.map((book: any) => book.key)
  if (!available.includes(bookKey.value) && available.length) bookKey.value = available[0]
}

async function loadSession(book = bookKey.value) {
  const token = ++sessionToken
  sessionLoading.value = true
  error.value = ''
  actionError.value = ''
  try {
    const result: any = await get(`/vocabulary/study/session?book=${encodeURIComponent(book)}&limit=20`)
    if (disposed || token !== sessionToken) return
    items.value = result.items || []
    totalRemaining.value = Number(result.total_remaining || items.value.length)
    index.value = 0
    phase.value = 'question'
    lastResult.value = null
    finished.value = false
    confirmingKnown.value = false
    sessionSummary.value = { known: 0, added: 0 }
  } catch (cause) {
    if (!disposed && token === sessionToken) error.value = apiErrorText(cause, t('Could not load words for this wordbook.', '无法加载词书的单词。'))
  } finally {
    if (!disposed && token === sessionToken) sessionLoading.value = false
  }
}

async function initialize() {
  loading.value = true
  error.value = ''
  const requested = String(route.query.book || '').toLowerCase()
  let stored = ''
  try { stored = localStorage.getItem('vocab-study-book') || '' } catch { stored = '' }
  bookKey.value = requested || stored || 'kaoyan'
  try {
    await loadOverview()
    await loadSession(bookKey.value)
  } catch (cause) {
    if (!disposed) error.value = apiErrorText(cause, t('Could not load the wordbooks.', '无法加载词书。'))
  } finally {
    if (!disposed) loading.value = false
  }
}

function changeBook(event: Event) {
  const value = (event.target as HTMLSelectElement).value
  bookKey.value = value
  try { localStorage.setItem('vocab-study-book', value) } catch { /* optional */ }
  void router.replace({ path: '/vocabulary/study', query: { book: value } })
  void loadSession(value)
}

async function advance() {
  if (disposed) return
  actionError.value = ''
  confirmingKnown.value = false
  if (index.value + 1 < items.value.length) {
    index.value += 1
    phase.value = 'question'
    lastResult.value = null
  } else {
    finished.value = true
    phase.value = 'question'
    lastResult.value = null
    try { await loadOverview() } catch { /* keep the summary usable if the refresh fails */ }
  }
}

async function answer(result: 'known' | 'fuzzy' | 'unknown') {
  const item = current.value
  if (!item || saving.value || phase.value !== 'question' || finished.value) return
  // Prime audio while the click/keypress is still the active user gesture.
  unlockFeedbackSound()
  saving.value = true
  actionError.value = ''
  try {
    const response: any = await post('/vocabulary/study/rate', { word: item.word, book: bookKey.value, result })
    if (disposed) return
    if (response.book) {
      overview.value = {
        ...overview.value,
        books: books.value.map((book: any) => book.key === response.book.key ? response.book : book),
      }
    }
    if (result === 'known') {
      sessionSummary.value.known += 1
      playKnownChime()
      // Flash the meaning in place of the prompt for half a second so a word
      // that was only half-remembered doesn't slip past as "known".
      confirmingKnown.value = true
      await new Promise<void>(resolve => { window.setTimeout(resolve, KNOWN_PREVIEW_MS) })
      if (disposed) return
      await advance()
    } else {
      sessionSummary.value.added += 1
      lastResult.value = response
      phase.value = 'revealed'
    }
  } catch (cause) {
    if (!disposed) actionError.value = apiErrorText(cause, t('Could not save this answer. Try again.', '无法记录本次作答，请重试。'))
  } finally {
    if (!disposed) saving.value = false
  }
}

function retrySession() { void loadSession(bookKey.value) }

function goReview() {
  void router.push({ path: '/vocabulary', query: { review: 'scheduled' } })
}

function leave() {
  void router.push({ path: '/vocabulary' })
}

function keys(event: KeyboardEvent) {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
  const target = event.target as HTMLElement | null
  if (target?.closest('input, textarea, select, [contenteditable]:not([contenteditable="false"])')) return
  if (loading.value || sessionLoading.value || finished.value) return
  if (phase.value === 'revealed') {
    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); if (!saving.value) void advance() }
    return
  }
  if (saving.value) return
  if (event.key === '1') { event.preventDefault(); void answer('unknown') }
  else if (event.key === '2') { event.preventDefault(); void answer('fuzzy') }
  else if (event.key === '3') { event.preventDefault(); void answer('known') }
  else if (event.key === 'Escape') leave()
}

onMounted(() => {
  window.addEventListener('keydown', keys)
  void loadSpeechStatus()
  void initialize()
})
onBeforeUnmount(() => {
  disposed = true
  if (autoSpeakTimer !== undefined) {
    window.clearTimeout(autoSpeakTimer)
    autoSpeakTimer = undefined
  }
  window.removeEventListener('keydown', keys)
  void stop(STUDY_VOICE_OWNER)
})
</script>

<template>
  <div class="page vocab-study-page">
    <header class="vocab-study-top">
      <button class="button ghost compact vocab-study-back" type="button" @click="leave"><ArrowLeft :size="17" />{{ t('Vocabulary', '单词本') }}</button>
      <div class="vocab-study-title">
        <BookOpenCheck :size="18" aria-hidden="true" />
        <h1>{{ t('Word study', '背单词') }}</h1>
      </div>
      <label class="vocab-study-book">
        <span class="sr-only">{{ t('Wordbook', '词书') }}</span>
        <select :value="bookKey" :disabled="loading || sessionLoading || saving" @change="changeBook">
          <option v-for="book in books" :key="book.key" :value="book.key">{{ bookLabel(book) }} · {{ book.remaining }}</option>
        </select>
      </label>
      <span v-if="!finished && !loading && sessionLength" class="vocab-study-progress" aria-live="polite">{{ progressLabel }}</span>
    </header>

    <div v-if="error && !loading" class="card vocab-study-state" role="alert">
      <p>{{ error }}</p>
      <div class="vocab-study-state-actions">
        <button class="button" type="button" @click="initialize"><RefreshCw :size="16" />{{ t('Retry', '重试') }}</button>
        <button class="button ghost" type="button" @click="leave">{{ t('Back to vocabulary', '返回单词本') }}</button>
      </div>
    </div>

    <div v-else-if="loading" class="card vocab-study-card vocab-study-skeleton" aria-busy="true">
      <p>{{ t('Preparing your wordbook…', '正在准备词书…') }}</p>
    </div>

    <div v-else-if="finished" class="card vocab-study-state vocab-study-done" role="status">
      <span class="vocab-study-done-icon" aria-hidden="true"><Check :size="26" /></span>
      <h2>{{ t('Round complete', '本轮背单词完成') }}</h2>
      <p v-if="sessionSummary.added">
        {{ t(`You knew ${sessionSummary.known} word${sessionSummary.known === 1 ? '' : 's'} and added ${sessionSummary.added} to your vocabulary. They are now in the same review queue as words saved during practice.`, `认识 ${sessionSummary.known} 个，加入单词本 ${sessionSummary.added} 个。它们和做题时收藏的生词一起进入复习队列。`) }}
      </p>
      <p v-else>
        {{ t(`You knew all ${sessionSummary.known} word${sessionSummary.known === 1 ? '' : 's'} in this round. Nothing was added.`, `本轮 ${sessionSummary.known} 个单词都认识，没有新增单词。`) }}
      </p>
      <dl class="vocab-study-done-stats">
        <div><dt>{{ t('Known', '认识') }}</dt><dd>{{ sessionSummary.known }}</dd></div>
        <div><dt>{{ t('Added', '加入单词本') }}</dt><dd>{{ sessionSummary.added }}</dd></div>
        <div><dt>{{ t('Due to review', '待复习') }}</dt><dd>{{ reviewDue }}</dd></div>
        <div><dt>{{ t('Left in book', '词书剩余') }}</dt><dd>{{ currentBook?.remaining ?? totalRemaining }}</dd></div>
      </dl>
      <div class="vocab-study-state-actions">
        <button class="button" type="button" :disabled="sessionLoading || !currentBook?.remaining" @click="retrySession">
          <BookOpenCheck :size="16" />{{ currentBook?.remaining ? t('Study 20 more', '再背一组') : t('Wordbook finished', '词书已背完') }}
        </button>
        <button class="button secondary" type="button" @click="goReview"><BookOpen :size="16" />{{ t(`Review due · ${reviewDue}`, `复习到期 · ${reviewDue}`) }}</button>
        <button class="button ghost" type="button" @click="leave">{{ t('Back to vocabulary', '返回单词本') }}</button>
      </div>
    </div>

    <div v-else-if="!sessionLoading && !current" class="card vocab-study-state" role="status">
      <span class="vocab-study-done-icon" aria-hidden="true"><Check :size="26" /></span>
      <h2>{{ t('This wordbook is complete', '这本词书已经背完') }}</h2>
      <p>{{ t('Every word is either marked as known or already in your vocabulary. Switch to another wordbook or review your due words.', '这本词书的单词都已认识或已加入单词本。可以换一本词书，或去复习到期单词。') }}</p>
      <div class="vocab-study-state-actions">
        <button class="button" type="button" @click="goReview"><BookOpen :size="16" />{{ t(`Review due · ${reviewDue}`, `复习到期 · ${reviewDue}`) }}</button>
        <button class="button ghost" type="button" @click="leave">{{ t('Back to vocabulary', '返回单词本') }}</button>
      </div>
    </div>

    <template v-else>
      <div class="vocab-study-progressbar" role="progressbar" :aria-valuenow="progressPercent" aria-valuemin="0" aria-valuemax="100" :aria-label="t('Round progress', '本轮进度')">
        <span :style="{ width: `${progressPercent}%` }"></span>
      </div>
      <section class="card vocab-study-card" :aria-busy="sessionLoading || saving">
        <div v-if="sessionLoading && !current" class="vocab-study-skeleton"><p>{{ t('Loading words…', '正在加载单词…') }}</p></div>
        <template v-else-if="current">
          <div class="vocab-study-word">
            <h2>{{ phase === 'revealed' ? (lastResult?.word || current.word) : current.word }}</h2>
            <div class="vocab-study-phonetic">
              <span v-if="current.phonetic">{{ formatPhonetic(current.phonetic) }}</span>
              <PronunciationButtons v-if="voiceStatus.loaded && voiceStatus.available" :text="current.word" :owner-id="STUDY_VOICE_OWNER" :disabled="saving" />
            </div>
          </div>

          <div v-if="phase === 'question'" class="vocab-study-ask">
            <!-- Empty slot keeps the buttons from jumping; a known word briefly
                 shows its meaning here before moving on. -->
            <div class="vocab-study-prompt-slot">
              <p v-if="confirmingKnown" class="vocab-study-known-preview" role="status" aria-live="polite">
                <Check :size="16" aria-hidden="true" /><span>{{ knownPreviewMeaning }}</span>
              </p>
            </div>
            <div class="vocab-study-actions">
              <button class="button secondary vocab-answer-unknown" type="button" :disabled="saving" @click="answer('unknown')"><X :size="16" />{{ t('Don’t know', '不认识') }}<kbd>1</kbd></button>
              <button class="button secondary vocab-answer-fuzzy" type="button" :disabled="saving" @click="answer('fuzzy')">{{ t('Not sure', '模糊') }}<kbd>2</kbd></button>
              <button class="button vocab-answer-known" type="button" :disabled="saving" @click="answer('known')"><Check :size="16" />{{ t('Know it', '认识') }}<kbd>3</kbd></button>
            </div>
            <p class="vocab-study-hint">{{ t('“Don’t know” and “Not sure” add the word to your vocabulary and schedule it for review.', '选“不认识”或“模糊”会把单词加入单词本，并安排复习。') }}</p>
            <p v-if="actionError" class="vocab-study-error" role="alert">{{ actionError }}</p>
          </div>

          <div v-else class="vocab-study-reveal" role="status" aria-live="polite">
            <div class="vocab-study-reveal-head">
              <span class="vocab-study-added"><Check :size="14" />{{ lastResult?.is_new === false ? t('Added to review', '已加入复习') : t('Added to vocabulary', '已加入单词本') }}</span>
              <span v-if="lastResult?.result === 'fuzzy'" class="vocab-study-tag subtle">{{ t('Marked as “Not sure”', '已记为“模糊”') }}</span>
            </div>
            <dl v-if="revealedMeaning || current.pos_summary" class="vocab-study-meaning">
              <dt>{{ t('Meaning', '释义') }}<span v-if="current.pos_summary && !lastResult?.entry?.part_of_speech">{{ current.pos_summary }}</span><span v-else-if="lastResult?.entry?.part_of_speech">{{ lastResult.entry.part_of_speech }}</span></dt>
              <dd>
              <template v-if="revealedMeanings.length > 1">
                <p v-for="(line, i) in revealedMeanings" :key="i">{{ line }}</p>
              </template>
              <p v-else>{{ revealedMeaning }}</p>
              </dd>
            </dl>
            <div v-if="current.tag_labels?.length || current.collins || current.oxford" class="vocab-study-tags">
              <span v-for="tag in current.tag_labels" :key="tag.code" class="vocab-study-tag">{{ tagLabel(tag) }}</span>
              <span v-if="current.oxford" class="vocab-study-tag subtle">Oxford 3000</span>
              <span v-if="current.collins" class="vocab-study-tag subtle">{{ t(`Collins ${current.collins}★`, `柯林斯 ${current.collins} 星`) }}</span>
            </div>
            <details v-if="current.exchange?.length" class="vocab-study-forms">
              <summary>{{ t('Word forms', '词形变化') }}</summary>
              <ul><li v-for="form in current.exchange" :key="form.code + form.form"><span>{{ formLabel(form) }}</span><strong>{{ form.form }}</strong></li></ul>
            </details>
            <div class="vocab-study-next">
              <button class="button" type="button" :disabled="saving" @click="advance">{{ t('Next word', '下一个') }}<ArrowRight :size="16" /></button>
              <span>{{ t('or press Enter', '或按 Enter') }}</span>
            </div>
          </div>
        </template>
      </section>
      <footer v-if="currentBook" class="vocab-study-foot">
        <span>{{ t(`Left in this book: ${currentBook.remaining}`, `词书剩余：${currentBook.remaining}`) }}</span>
        <span v-if="currentBook.today_known || currentBook.today_added">{{ t(`Today · ${currentBook.today_known} known · ${currentBook.today_added} added`, `今天 · 已认识 ${currentBook.today_known} · 加入单词本 ${currentBook.today_added}`) }}</span>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.vocab-study-page { display: flex; flex-direction: column; gap: 16px; max-width: 900px; margin: 0 auto; padding-top: 22px; }
.vocab-study-top { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 14px; }
.vocab-study-title { display: inline-flex; align-items: center; gap: 8px; color: var(--ink); }
.vocab-study-title svg { color: var(--primary); }
.vocab-study-title h1 { margin: 0; font-family: var(--font-display); font-size: 1.2rem; font-weight: 650; letter-spacing: -.015em; line-height: 1.3; }
.vocab-study-book { margin-left: auto; }
.vocab-study-book select { min-height: 38px; max-width: 260px; padding: 6px 32px 6px 11px; border: 1px solid var(--line-strong); border-radius: 10px; background: var(--surface); color: var(--ink); font: inherit; font-size: .82rem; font-weight: 550; cursor: pointer; appearance: none; background-image: linear-gradient(45deg, transparent 50%, var(--muted) 50%), linear-gradient(135deg, var(--muted) 50%, transparent 50%); background-position: calc(100% - 16px) 16px, calc(100% - 11px) 16px; background-size: 5px 5px, 5px 5px; background-repeat: no-repeat; }
.vocab-study-book select:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.vocab-study-progress { min-width: 52px; text-align: right; color: var(--muted); font-size: .82rem; font-weight: 600; font-variant-numeric: tabular-nums; }
.vocab-study-progressbar { height: 4px; border-radius: 999px; background: color-mix(in srgb, var(--primary) 12%, var(--line)); overflow: hidden; }
.vocab-study-progressbar span { display: block; height: 100%; border-radius: inherit; background: var(--primary); transition: width .25s ease; }
.vocab-study-card { display: flex; flex-direction: column; gap: 18px; min-height: 380px; padding: 34px 32px 28px; border-radius: var(--radius-lg); justify-content: center; }
.vocab-study-skeleton { align-items: center; color: var(--muted); font-size: .9rem; }
.vocab-study-word { display: grid; justify-items: center; gap: 8px; text-align: center; }
.vocab-study-word h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: clamp(2.4rem, 5vw, 3.5rem); font-weight: 650; line-height: 1.08; letter-spacing: -.025em; overflow-wrap: anywhere; }
.vocab-study-phonetic { display: inline-flex; align-items: center; flex-wrap: wrap; justify-content: center; gap: 8px; color: var(--muted); font-family: var(--font-reading); font-size: 1.05rem; }
.vocab-study-ask { display: grid; justify-items: center; gap: 10px; text-align: center; }
.vocab-study-prompt-slot { display: grid; place-items: center; min-height: 30px; margin-top: 6px; }
/* Full-opacity ink on purpose: the meaning is only up for half a second, so a
   fade-in made it look washed out. Light mode gets the soft marker tint for
   contrast; dark mode already has plenty and keeps a clean transparent line. */
.vocab-study-known-preview { display: inline-flex; align-items: flex-start; justify-content: center; gap: 7px; max-width: 64ch; margin: 0; padding: 1px 12px; border-radius: 5px; background: var(--primary-soft); color: var(--ink); font-size: 1rem; font-weight: 600; line-height: 1.45; letter-spacing: 0; text-wrap: pretty; }
:global(html.dark .vocab-study-known-preview) { background: transparent; }
.vocab-study-known-preview svg { flex: none; margin-top: .22em; color: var(--primary); stroke-width: 2.4; }
.vocab-study-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; width: 100%; margin-top: 4px; }
.vocab-study-actions .button { flex: 1 1 150px; max-width: 220px; min-height: 48px; justify-content: center; gap: 7px; border-radius: 12px; font-size: .9rem; font-weight: 600; }
.vocab-study-actions kbd { display: inline-grid; place-items: center; min-width: 18px; height: 18px; margin-left: 3px; padding: 0 4px; border: 1px solid color-mix(in srgb, currentColor 22%, transparent); border-radius: 4px; font: inherit; font-size: .64rem; font-weight: 600; line-height: 1; opacity: .6; }
.vocab-answer-unknown { color: var(--ink-soft); }
.vocab-answer-fuzzy { color: var(--ink-soft); }
.vocab-study-hint { margin: 2px 0 0; max-width: 48ch; color: var(--muted); font-size: .78rem; line-height: 1.55; text-wrap: pretty; }
.vocab-study-error { margin: 0; color: var(--danger); font-size: .82rem; line-height: 1.5; }
.vocab-study-reveal { display: grid; gap: 13px; padding: 16px 18px; border: 1px solid color-mix(in srgb, var(--primary) 22%, var(--line)); border-radius: 13px; background: var(--primary-faint); }
.vocab-study-reveal-head { display: flex; flex-wrap: wrap; align-items: center; gap: 7px 10px; }
.vocab-study-added { display: inline-flex; align-items: center; gap: 5px; color: var(--primary); font-size: .8rem; font-weight: 650; line-height: 1.4; }
.vocab-study-meaning { display: grid; gap: 3px; margin: 0; }
.vocab-study-meaning dt { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px; color: var(--muted); font-size: .72rem; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; }
.vocab-study-meaning dt span { color: var(--primary); font-size: .76rem; font-weight: 600; letter-spacing: 0; text-transform: none; }
.vocab-study-meaning dd { margin: 0; color: var(--ink); font-size: 1.05rem; font-weight: 550; line-height: 1.6; }
.vocab-study-meaning dd p { margin: 0; }
.vocab-study-meaning dd p + p { margin-top: 2px; color: var(--ink-soft); font-size: .92rem; font-weight: 450; }
.vocab-study-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.vocab-study-tag { padding: 2px 9px; border-radius: 999px; background: var(--surface); color: var(--primary); font-size: .7rem; font-weight: 600; line-height: 1.5; white-space: nowrap; }
.vocab-study-tag.subtle { border: 1px solid var(--line); background: transparent; color: var(--muted); font-weight: 550; }
.vocab-study-forms { border-top: 1px solid color-mix(in srgb, var(--primary) 14%, var(--line)); padding-top: 8px; }
.vocab-study-forms summary { color: var(--ink-soft); font-size: .78rem; font-weight: 600; cursor: pointer; }
.vocab-study-forms ul { display: flex; flex-wrap: wrap; gap: 6px 14px; margin: 8px 0 0; padding: 0; list-style: none; }
.vocab-study-forms li { display: inline-flex; align-items: baseline; gap: 5px; font-size: .8rem; line-height: 1.5; }
.vocab-study-forms li span { color: var(--muted); }
.vocab-study-forms li strong { color: var(--ink); font-weight: 600; }
.vocab-study-next { display: flex; align-items: center; gap: 10px; padding-top: 12px; border-top: 1px solid color-mix(in srgb, var(--primary) 14%, var(--line)); }
.vocab-study-next .button { min-height: 42px; padding: 8px 18px; gap: 7px; border-radius: 11px; font-size: .86rem; }
.vocab-study-next > span { color: var(--muted); font-size: .75rem; }
.vocab-study-foot { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 16px; padding: 0 4px; color: var(--muted); font-size: .76rem; line-height: 1.5; }
.vocab-study-state { display: grid; justify-items: center; gap: 12px; padding: 40px 28px; text-align: center; }
.vocab-study-state h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.45rem; font-weight: 650; letter-spacing: -.015em; }
.vocab-study-state p { margin: 0; max-width: 52ch; color: var(--muted); font-size: .9rem; line-height: 1.7; text-wrap: pretty; }
/* A solid marker-yellow stamp with an ink check: the translucent soft accent
   read as olive grey on the dark surface, off the Ink & Marker palette. */
.vocab-study-done-icon { display: grid; place-items: center; width: 56px; height: 56px; border-radius: 50%; background: var(--marker); color: #18203a; box-shadow: 2px 2px 0 color-mix(in srgb, #0f141c 34%, transparent); }
.vocab-study-done-icon svg { stroke-width: 2.4; }
.vocab-study-done-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); width: min(100%, 520px); margin: 6px 0 2px; border: 1px solid var(--line); border-radius: 12px; background: var(--bg-soft); overflow: hidden; }
.vocab-study-done-stats > div { display: grid; gap: 1px; padding: 10px 12px; border-right: 1px solid var(--line); }
.vocab-study-done-stats > div:last-child { border-right: 0; }
.vocab-study-done-stats dt { color: var(--muted); font-size: .7rem; font-weight: 550; line-height: 1.35; }
.vocab-study-done-stats dd { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.25rem; font-weight: 650; font-variant-numeric: tabular-nums; }
.vocab-study-state-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 4px; }
.vocab-study-state-actions .button { min-height: 40px; padding: 8px 14px; gap: 7px; font-size: .84rem; }
@media (max-width: 760px) {
  .vocab-study-card { padding: 26px 18px 22px; min-height: 330px; }
  .vocab-study-done-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .vocab-study-done-stats > div:nth-child(2) { border-right: 0; }
  .vocab-study-done-stats > div:nth-child(-n + 2) { border-bottom: 1px solid var(--line); }
}
@media (prefers-reduced-motion: reduce) {
  .vocab-study-progressbar span { transition: none; }
}
</style>
