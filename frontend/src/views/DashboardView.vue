<script setup lang="ts">
import { TextCursorInput, ListOrdered, Headphones, ArrowRight, BookOpen, Star } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { get, post } from '../api'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import StudyTodos from '../components/StudyTodos.vue'
import '../dashboard-glass.css'

const router = useRouter()
const data = ref<any>(null)
const error = ref('')
const monthNames = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
const weekdayNames = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const now = ref(new Date())
const today = computed(() => {
  const value = now.value
  return {
    day: String(value.getDate()).padStart(2, '0'),
    month: monthNames[value.getMonth()],
    weekday: weekdayNames[value.getDay()],
    iso: `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`,
  }
})
let clockTimer: number | null = null
function refreshToday() {
  const next = new Date()
  const previous = now.value
  if (next.getFullYear() !== previous.getFullYear() || next.getMonth() !== previous.getMonth() || next.getDate() !== previous.getDate()) {
    now.value = next
  }
}
const studyTodos = computed(() => {
  if (!data.value) return null
  const session = data.value.resume_session
  return {
    profile_id: Number(data.value.profile_id || 0),
    resume_session: session ? { id: Number(session.id), mode: String(session.mode || ''), title: session.title } : null,
    review_count: Number(data.value.review_count || 0),
    frequent_count: Number(data.value.frequent_count || 0),
  }
})
const vocabulary = ref<any[]>([])
const tickerPaused = ref(false)
const vocabularyPage = ref(0)
const wordsPerPage = 4
let vocabularyTimer: number | null = null
let homeDisposed = false
const vocabularyPages = computed(() => {
  const pages: any[][] = []
  for (let index = 0; index < vocabulary.value.length; index += wordsPerPage) {
    pages.push(vocabulary.value.slice(index, index + wordsPerPage))
  }
  return pages
})
const visibleWords = computed(() =>
  vocabularyPages.value[vocabularyPage.value] || vocabularyPages.value[0] || [],
)
function practiceCount(type: string) {
  if (type === 'listening') return Number(data.value?.paper_type_counts?.listening || 0)
  return Number(data.value?.unit_type_counts?.[type] || 0)
}
const hasListening = computed(() => practiceCount('listening') > 0)
const hasPracticeType = (type: string) => practiceCount(type) > 0
const hasAnyPractice = computed(() =>
  ['cloze', 'reading', 'part_b', 'listening'].some(hasPracticeType),
)
const suggestedType = computed(() =>
  ['reading', 'cloze', 'part_b', 'listening'].find(hasPracticeType) || null,
)
const suggestedPracticeLabel = computed(() => suggestedType.value === 'listening' ? 'Start a set' : 'Start a paper')
function startSuggestedPractice() {
  if (suggestedType.value) void randomPractice(suggestedType.value)
}
const practiceCountUnit = (type: string) => type === 'listening' ? 'sets ready' : 'questions'

function wordMeaning(word: any) {
  return word.common_meaning || word.contextual_meaning || 'Meaning coming soon'
}

function advanceVocabulary() {
  if (tickerPaused.value || vocabularyPages.value.length <= 1) return
  vocabularyPage.value = (vocabularyPage.value + 1) % vocabularyPages.value.length
}
function showVocabularyPage(index: number) {
  vocabularyPage.value = index
}
function startVocabularyRotation() {
  if (homeDisposed) return
  if (vocabularyTimer !== null) window.clearInterval(vocabularyTimer)
  // Reduced-motion users keep the first page and switch with the dots instead.
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  vocabularyTimer = window.setInterval(advanceVocabulary, 5000)
}

function wait(milliseconds: number) {
  return new Promise(resolve => window.setTimeout(resolve, milliseconds))
}

let homeLoad: Promise<void> | null = null
let homeReloadQueued = false

function loadHome(): Promise<void> {
  // 挂载与题库切换可能同时触发首页刷新：合并为一条在途请求，期间再次
  // 请求只排队一次补跑，加载完成后循环退出。
  homeReloadQueued = true
  homeLoad ||= (async () => {
    try {
      while (homeReloadQueued) {
        homeReloadQueued = false
        await refreshHome()
      }
    } finally {
      homeLoad = null
    }
  })()
  return homeLoad
}

async function refreshHome() {
  error.value = ''
  const embedded = (window as any).__LINJIAN_STARTUP__
  // The injected payload only accelerates the first paint. Profile changes
  // must fetch fresh counts for the newly active question bank.
  if (embedded && !data.value) {
    try { data.value = embedded } catch { data.value = null }
  }
  if (embedded) delete (window as any).__LINJIAN_STARTUP__

  let dashboardResult: PromiseSettledResult<any> | null = null
  let wordsResult: PromiseSettledResult<any> | null = null
  for (let attempt = 0; attempt < 2; attempt++) {
    [dashboardResult, wordsResult] = await Promise.allSettled([
      embedded && !data.value ? Promise.resolve(embedded) : get('/startup'),
      get('/vocabulary/home?limit=20'),
    ])
    if (dashboardResult.status === 'fulfilled') break
    if (attempt === 0) await wait(500)
  }
  if (dashboardResult?.status === 'fulfilled') data.value = dashboardResult.value
  else error.value = 'Home data could not be loaded. Refresh the page to try again.'
  if (wordsResult?.status === 'fulfilled') vocabulary.value = wordsResult.value.items || []
  vocabularyPage.value = 0
}

onMounted(async () => {
  await loadHome()
  startVocabularyRotation()
  clockTimer = window.setInterval(refreshToday, 60000)
})
onBeforeUnmount(() => {
  homeDisposed = true
  if (vocabularyTimer !== null) window.clearInterval(vocabularyTimer)
  if (clockTimer !== null) window.clearInterval(clockTimer)
})

async function randomPractice(type: string) {
  if (!hasPracticeType(type)) {
    error.value = 'This question bank has no published questions for that section yet. Switch banks or import papers first.'
    return
  }
  try {
    const session: any = await post('/practice/sessions', {
      mode: 'random',
      unit_type: type,
      selection_scope: type === 'listening' ? 'paper_unit_type' : 'unit',
      count: 1,
      shuffle_options: true,
    })
    router.push(`/practice/${session.id}`)
  } catch (e) { error.value = String(e) }
}
</script>

<template>
  <div class="page glass-dashboard">
    <header class="dashboard-masthead">
      <div class="masthead-copy">
        <h1>Read closely.<br />The answer is often between the lines.</h1>
        <div class="masthead-lede">
          <p>Start with one real exam paper today — or review the words that are due.</p>
          <button
            v-if="data && suggestedType"
            class="button masthead-cta"
            type="button"
            title="Start a random practice set"
            @click="startSuggestedPractice"
          >
            {{ suggestedPracticeLabel }}<ArrowRight :size="17" aria-hidden="true" />
          </button>
        </div>
      </div>
      <time
        class="masthead-date"
        :datetime="today.iso"
        :aria-label="`Today is ${today.weekday}, ${today.month} ${today.day}`"
      >
        <strong>{{ today.day }}</strong>
        <span>{{ today.month }}<br />{{ today.weekday }}</span>
      </time>
    </header>
    <div class="dashboard-bank-row"><QuestionBankSwitcher :show-label="true" :show-library-link="true" @changed="loadHome" /></div>
    <StudyTodos :tasks="studyTodos" :failed="!!error" @retry="loadHome" />
    <div v-if="error" class="warning">{{ error }}</div>

    <div v-if="data" class="dashboard-workbench">
      <section class="practice-board">
        <div class="board-heading">
          <h2>Practice by section</h2>
          <p>One passage at a time, with the full context intact.</p>
        </div>
        <div v-if="hasAnyPractice" class="practice-list">
          <button v-if="hasPracticeType('cloze')" class="practice-row" type="button" @click="randomPractice('cloze')">
            <span class="practice-icon"><TextCursorInput :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>Cloze</strong><small><b>{{ practiceCount('cloze') }}</b> {{ practiceCountUnit('cloze') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasPracticeType('reading')" class="practice-row" type="button" @click="randomPractice('reading')">
            <span class="practice-icon"><BookOpen :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>Reading</strong><small><b>{{ practiceCount('reading') }}</b> {{ practiceCountUnit('reading') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasPracticeType('part_b')" class="practice-row" type="button" @click="randomPractice('part_b')">
            <span class="practice-icon"><ListOrdered :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>Part B</strong><small><b>{{ practiceCount('part_b') }}</b> {{ practiceCountUnit('part_b') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasListening" class="practice-row" type="button" @click="randomPractice('listening')">
            <span class="practice-icon"><Headphones :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>Listening</strong><small><b>{{ practiceCount('listening') }}</b> {{ practiceCountUnit('listening') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
        </div>
        <div v-else class="practice-empty">
          <p>No published questions in this question bank yet. Switch banks or import a paper to get started.</p>
          <RouterLink class="button ghost compact" to="/library">Open library</RouterLink>
        </div>
      </section>
      <aside class="bank-ledger" aria-label="Question bank overview">
        <div class="ledger-head">
          <h2>Question bank</h2>
          <BookOpen :size="18" aria-hidden="true" />
        </div>
        <dl class="ledger-list">
          <div><dt>Papers</dt><dd>{{ data.paper_count }}<small>papers</small></dd></div>
          <div><dt>Units</dt><dd>{{ data.unit_count }}<small>units</small></dd></div>
          <div><dt>Questions</dt><dd>{{ data.question_count }}<small>objective</small></dd></div>
        </dl>
        <RouterLink class="ledger-link" to="/library">
          <span>Browse all papers</span><ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </aside>
    </div>

    <div v-else-if="!error" class="dashboard-workbench dashboard-workbench-skeleton" aria-hidden="true">
      <section class="practice-board">
        <div class="board-heading"><span class="skeleton-line skeleton-title"></span></div>
        <div class="practice-list">
          <div v-for="index in 3" :key="index" class="practice-row skeleton-practice-row">
            <span class="skeleton-block"></span>
            <span class="practice-copy"><span class="skeleton-line wide"></span><span class="skeleton-line"></span></span>
          </div>
        </div>
      </section>
      <aside class="bank-ledger skeleton-ledger">
        <div class="ledger-head"><span class="skeleton-line wide"></span></div>
        <div class="ledger-list">
          <div v-for="index in 3" :key="index" class="ledger-skeleton-row"><span class="skeleton-line"></span><span class="skeleton-line"></span></div>
        </div>
      </aside>
    </div>

    <section
      v-if="vocabulary.length"
      class="vocabulary-ticker"
      @mouseenter="tickerPaused = true"
      @mouseleave="tickerPaused = false"
      @focusin="tickerPaused = true"
      @focusout="tickerPaused = false"
    >
      <div class="ticker-heading">
        <h3>Vocabulary review</h3>
        <div class="ticker-head-tools">
          <div v-if="vocabularyPages.length > 1" class="ticker-dots" role="group" aria-label="Vocabulary review pages">
            <button
              v-for="(page, index) in vocabularyPages"
              :key="index"
              type="button"
              class="ticker-dot"
              :class="{ active: vocabularyPage === index }"
              :aria-label="`Page ${index + 1} of ${vocabularyPages.length}`"
              :aria-current="vocabularyPage === index ? 'true' : undefined"
              @click="showVocabularyPage(index)"
            ></button>
          </div>
          <RouterLink to="/vocabulary">Open vocabulary →</RouterLink>
        </div>
      </div>
      <div class="ticker-window">
        <Transition name="vocabulary-flip" mode="out-in">
          <div :key="vocabularyPage" class="ticker-group">
            <RouterLink v-for="word in visibleWords" :key="word.id" :to="`/vocabulary?word=${word.id}`" class="ticker-word">
              <Star v-if="word.is_frequent" class="vocab-star" :size="15" fill="currentColor" aria-label="High-frequency word" />
              <span class="ticker-word-copy">
                <strong>{{ word.lemma || word.term }}</strong>
                <small :title="wordMeaning(word)">{{ wordMeaning(word) }}</small>
              </span>
            </RouterLink>
          </div>
        </Transition>
      </div>
    </section>
  </div>
</template>
