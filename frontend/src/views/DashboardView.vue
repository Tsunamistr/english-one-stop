<script setup lang="ts">
import { TextCursorInput, ListOrdered, Headphones, ArrowRight, BookOpen, Star } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { get, post } from '../api'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import StudyTodos from '../components/StudyTodos.vue'
import '../dashboard-glass.css'
import { useUiLanguage } from '../services/uiLanguage'

const router = useRouter()
const { t, uiLanguage } = useUiLanguage()
const data = ref<any>(null)
const error = ref('')
const monthNames = computed(() => uiLanguage.value === 'zh'
  ? ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月']
  : ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'])
const weekdayNames = computed(() => uiLanguage.value === 'zh'
  ? ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
  : ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'])
const now = ref(new Date())
const today = computed(() => {
  const value = now.value
  return {
    day: String(value.getDate()).padStart(2, '0'),
    month: monthNames.value[value.getMonth()],
    weekday: weekdayNames.value[value.getDay()],
    iso: `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`,
    year: String(value.getFullYear()),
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
const suggestedPracticeLabel = computed(() => suggestedType.value === 'listening' ? t('Start a set', '开始一组真题') : t('Start a paper', '开始一篇真题'))
function startSuggestedPractice() {
  if (suggestedType.value) void randomPractice(suggestedType.value)
}
const practiceCountUnit = (type: string) => type === 'listening' ? t('sets ready', '套可练') : t('questions', '题可练')

function wordMeaning(word: any) {
  return word.common_meaning || word.contextual_meaning || t('Meaning coming soon', '释义整理中')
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
  else error.value = t('Home data could not be loaded. Refresh the page to try again.', '首页数据暂时没有加载成功，请刷新页面重试。')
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
    error.value = t('This question bank has no published questions for that section yet. Switch banks or import papers first.', '当前题库配置中没有可练习的该题型，请先切换题库配置或导入题目。')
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
        <h1>{{ t('The limits of my language', '语言的边界，') }}<br />{{ t('mean the limits of my world.', '就是世界的边界。') }}</h1>
        <p class="masthead-attribution">{{ t('— Ludwig Wittgenstein', '—— 路德维希·维特根斯坦') }}</p>
        <div class="masthead-lede">
          <p>{{ t('Read, listen, write, and review — one focused step at a time.', '阅读、听力、写作、词汇——一次专注一步。') }}</p>
          <button
            v-if="data && suggestedType"
            class="button masthead-cta"
            type="button"
            :title="t('Start a random practice set', '随机开始：考研英语真题')"
            @click="startSuggestedPractice"
          >
            <span class="masthead-cta-label">{{ suggestedPracticeLabel }}</span><ArrowRight :size="17" aria-hidden="true" />
          </button>
        </div>
      </div>
      <time
        class="masthead-date"
        :datetime="today.iso"
        :aria-label="t(`Today is ${today.weekday}, ${today.month} ${today.day}, ${today.year}`, `今天 ${today.year} 年 ${today.month}${today.day}日 ${today.weekday}`)"
      >
        <span class="date-day">{{ today.day }}</span>
        <span class="date-meta">
          <span class="date-month">{{ today.month }}</span>
          <span class="date-weekday">{{ today.weekday }}</span>
          <span class="date-year">{{ today.year }}</span>
        </span>
      </time>
    </header>
    <div class="dashboard-bank-row"><QuestionBankSwitcher :show-label="true" :show-library-link="true" @changed="loadHome" /></div>
    <StudyTodos :tasks="studyTodos" :failed="!!error" @retry="loadHome" />
    <div v-if="error" class="warning">{{ error }}</div>

    <div v-if="data" class="dashboard-workbench">
      <section class="practice-board">
        <div class="board-heading">
          <h2>{{ t('Practice by section', '题型练习') }}</h2>
          <p>{{ t('One passage at a time, with the full context intact.', '随机抽取一篇，保留完整语境。') }}</p>
        </div>
        <div v-if="hasAnyPractice" class="practice-list">
          <button v-if="hasPracticeType('cloze')" class="practice-row" type="button" @click="randomPractice('cloze')">
            <span class="practice-icon"><TextCursorInput :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>{{ t('Cloze', '完形填空') }}</strong><small><b>{{ practiceCount('cloze') }}</b> {{ practiceCountUnit('cloze') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasPracticeType('reading')" class="practice-row" type="button" @click="randomPractice('reading')">
            <span class="practice-icon"><BookOpen :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>{{ t('Reading', '阅读理解') }}</strong><small><b>{{ practiceCount('reading') }}</b> {{ practiceCountUnit('reading') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasPracticeType('part_b')" class="practice-row" type="button" @click="randomPractice('part_b')">
            <span class="practice-icon"><ListOrdered :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>{{ t('Part B', '阅读 Part B') }}</strong><small><b>{{ practiceCount('part_b') }}</b> {{ practiceCountUnit('part_b') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
          <button v-if="hasListening" class="practice-row" type="button" @click="randomPractice('listening')">
            <span class="practice-icon"><Headphones :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>{{ t('Listening', '听力练习') }}</strong><small><b>{{ practiceCount('listening') }}</b> {{ practiceCountUnit('listening') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="19" aria-hidden="true" />
          </button>
        </div>
        <div v-else class="practice-empty">
          <p>{{ t('No published questions in this question bank yet. Switch banks or import a paper to get started.', '当前题库配置中还没有可练习的已发布题目，请先切换题库配置或导入题库。') }}</p>
          <RouterLink class="button ghost compact" to="/library">{{ t('Open library', '前往题库') }}</RouterLink>
        </div>
      </section>
      <aside class="bank-ledger" :aria-label="t('Question bank overview', '题库概览')">
        <span class="ledger-folder-art" aria-hidden="true">
          <i class="ledger-folder-paper"></i>
          <i class="ledger-folder-body"></i>
          <svg class="ledger-folder-tab" viewBox="0 0 30 300" preserveAspectRatio="none" focusable="false">
            <path class="ledger-folder-fill" d="M0 0 H19 C25.5 0 30 4.5 30 11 V164 C30 172 27 179 22 186 L15.5 200 C13.2 204.5 12 207.5 12 211 V300 H0 Z" />
            <path class="ledger-folder-edge" d="M19 0 C25.5 0 30 4.5 30 11 V164 C30 172 27 179 22 186 L15.5 200 C13.2 204.5 12 207.5 12 211" fill="none" />
            <rect class="ledger-folder-slot" x="19.5" y="24" width="3" height="16" rx="1.5" />
          </svg>
        </span>
        <div class="ledger-head">
          <h2>{{ t('Question bank', '题库概览') }}</h2>
        </div>
        <dl class="ledger-list">
          <div><dt>{{ t('Papers', '试卷') }}</dt><dd>{{ data.paper_count }}</dd></div>
          <div><dt>{{ t('Units', '篇目') }}</dt><dd>{{ data.unit_count }}</dd></div>
          <div><dt>{{ t('Questions', '客观题') }}</dt><dd>{{ data.question_count }}</dd></div>
        </dl>
        <RouterLink class="ledger-link" to="/library">
          <span>{{ t('Browse all papers', '查看全部题库') }}</span><ArrowRight :size="16" aria-hidden="true" />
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
        <h3>{{ t('Vocabulary review', '词汇回顾') }}</h3>
        <div class="ticker-head-tools">
          <div v-if="vocabularyPages.length > 1" class="ticker-dots" role="group" :aria-label="t('Vocabulary review pages', '词汇回顾翻页')">
            <button
              v-for="(page, index) in vocabularyPages"
              :key="index"
              type="button"
              class="ticker-dot"
              :class="{ active: vocabularyPage === index }"
              :aria-label="t(`Page ${index + 1} of ${vocabularyPages.length}`, `第 ${index + 1} 页，共 ${vocabularyPages.length} 页`)"
              :aria-current="vocabularyPage === index ? 'true' : undefined"
              @click="showVocabularyPage(index)"
            ></button>
          </div>
          <RouterLink to="/vocabulary">{{ t('Open vocabulary', '查看单词本') }} →</RouterLink>
        </div>
      </div>
      <div class="ticker-window">
        <Transition name="vocabulary-flip" mode="out-in">
          <div :key="vocabularyPage" class="ticker-group">
            <RouterLink v-for="word in visibleWords" :key="word.id" :to="`/vocabulary?word=${word.id}`" class="ticker-word">
              <Star v-if="word.is_frequent" class="vocab-star" :size="15" fill="currentColor" :aria-label="t('High-frequency word', '高频词')" />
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
