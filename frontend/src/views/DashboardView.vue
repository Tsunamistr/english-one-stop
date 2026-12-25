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
const monthNames = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月']
const weekdayNames = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
const now = new Date()
const today = {
  day: String(now.getDate()).padStart(2, '0'),
  month: monthNames[now.getMonth()],
  weekday: weekdayNames[now.getDay()],
  iso: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`,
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
const hasListening = computed(() =>
  Number(data.value?.paper_type_counts?.listening || 0) > 0,
)
const hasPracticeType = (type: string) =>
  Number(type === 'listening' ? data.value?.paper_type_counts?.listening || 0 : data.value?.unit_type_counts?.[type] || 0) > 0
const hasAnyPractice = computed(() =>
  ['cloze', 'reading', 'part_b', 'listening'].some(hasPracticeType),
)
function practiceCountLabel(type: string) {
  if (type === 'listening') {
    const count = Number(data.value?.paper_type_counts?.listening || 0)
    return count ? `${count} 套可练` : ''
  }
  const count = Number(data.value?.unit_type_counts?.[type] || 0)
  return count ? `${count} 题可练` : ''
}

function wordMeaning(word: any) {
  return word.common_meaning || word.contextual_meaning || '释义整理中'
}

function advanceVocabulary() {
  if (tickerPaused.value || vocabularyPages.value.length <= 1) return
  vocabularyPage.value = (vocabularyPage.value + 1) % vocabularyPages.value.length
}

function startVocabularyRotation() {
  if (homeDisposed) return
  if (vocabularyTimer !== null) window.clearInterval(vocabularyTimer)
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
  else error.value = '首页数据暂时没有加载成功，请刷新页面重试。'
  if (wordsResult?.status === 'fulfilled') vocabulary.value = wordsResult.value.items || []
  vocabularyPage.value = 0
}

onMounted(async () => {
  await loadHome()
  startVocabularyRotation()
})
onBeforeUnmount(() => {
  homeDisposed = true
  if (vocabularyTimer !== null) window.clearInterval(vocabularyTimer)
})

async function randomPractice(type: string) {
  if (!hasPracticeType(type)) {
    error.value = '当前题库配置中没有可练习的该题型，请先切换题库配置或导入题目。'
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
        <h1>慢一点读，<br />答案常藏在句子之间。</h1>
        <p>今天从一篇真题开始，或者先复习到期的生词。</p>
      </div>
      <time
        class="masthead-date"
        :datetime="today.iso"
        :aria-label="`今天 ${today.month}${today.day}日 ${today.weekday}`"
      >
        <strong>{{ today.day }}</strong>
        <span>{{ today.month }}<br />{{ today.weekday }}</span>
      </time>
    </header>
    <div class="dashboard-bank-row"><QuestionBankSwitcher :show-library-link="true" @changed="loadHome" /></div>
    <StudyTodos :tasks="studyTodos" :failed="!!error" @retry="loadHome" />
    <div v-if="error" class="warning">{{ error }}</div>
    <section v-if="vocabulary.length" class="vocabulary-ticker" @mouseenter="tickerPaused=true" @mouseleave="tickerPaused=false">
      <div class="ticker-heading"><h3>词汇回顾</h3><RouterLink to="/vocabulary">查看单词本 →</RouterLink></div>
      <div class="ticker-window">
        <Transition name="vocabulary-flip" mode="out-in">
          <div :key="vocabularyPage" class="ticker-group">
          <RouterLink v-for="word in visibleWords" :key="word.id" :to="`/vocabulary?word=${word.id}`" class="ticker-word">
            <Star v-if="word.is_frequent" class="vocab-star" :size="15" fill="currentColor" aria-label="高频词" />
            <span class="ticker-word-copy">
              <strong>{{ word.lemma || word.term }}</strong>
              <small :title="wordMeaning(word)">{{ wordMeaning(word) }}</small>
            </span>
          </RouterLink>
          </div>
        </Transition>
      </div>
    </section>
    <div v-if="data" class="dashboard-workbench">
      <section class="practice-board">
        <div class="board-heading">
          <h2>题型练习</h2>
          <p>随机抽取一篇，保留完整语境。</p>
        </div>
        <div v-if="hasAnyPractice" class="practice-list">
          <button v-if="hasPracticeType('cloze')" class="practice-row" type="button" @click="randomPractice('cloze')">
            <span class="practice-icon"><TextCursorInput :size="23" /></span>
            <span class="practice-copy"><strong>完形填空</strong><small>{{ practiceCountLabel('cloze') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="20" />
          </button>
          <button v-if="hasPracticeType('reading')" class="practice-row" type="button" @click="randomPractice('reading')">
            <span class="practice-icon"><BookOpen :size="23" /></span>
            <span class="practice-copy"><strong>阅读理解</strong><small>{{ practiceCountLabel('reading') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="20" />
          </button>
          <button v-if="hasPracticeType('part_b')" class="practice-row" type="button" @click="randomPractice('part_b')">
            <span class="practice-icon"><ListOrdered :size="23" /></span>
            <span class="practice-copy"><strong>阅读 Part B</strong><small>{{ practiceCountLabel('part_b') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="20" />
          </button>
          <button v-if="hasListening" class="practice-row" type="button" @click="randomPractice('listening')">
            <span class="practice-icon"><Headphones :size="23" /></span>
            <span class="practice-copy"><strong>听力练习</strong><small>{{ practiceCountLabel('listening') }}</small></span>
            <ArrowRight class="practice-row-arrow" :size="20" />
          </button>
        </div>
        <div v-else class="practice-empty">
          <p>当前题库配置中还没有可练习的已发布题目，请先切换题库配置或导入题库。</p>
          <RouterLink class="button ghost compact" to="/library">前往题库</RouterLink>
        </div>
      </section>
      <aside class="bank-ledger" aria-label="题库概览">
        <div class="ledger-head">
          <h2>题库概览</h2>
          <BookOpen :size="18" aria-hidden="true" />
        </div>
        <dl class="ledger-list">
          <div><dt>试卷</dt><dd>{{ data.paper_count }}<small>套</small></dd></div>
          <div><dt>篇目</dt><dd>{{ data.unit_count }}<small>篇</small></dd></div>
          <div><dt>客观题</dt><dd>{{ data.question_count }}<small>道</small></dd></div>
        </dl>
      </aside>
    </div>
  </div>
</template>
