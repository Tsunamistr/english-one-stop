<script setup lang="ts">
import { TextCursorInput, ListOrdered, Headphones, ArrowRight, BookOpen, Star, CalendarCheck2 } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { get, post } from '../api'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import StudyTodos from '../components/StudyTodos.vue'
import '../dashboard-glass.css'
import { useActivity } from '../services/activity'
import { useUiLanguage } from '../services/uiLanguage'

const router = useRouter()
const { t, uiLanguage } = useUiLanguage()
const { activity: activityState, checkIn: checkInActivity } = useActivity()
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
    void checkInActivity()
  }
}

type CheckinCell = { iso: string; active: boolean; today: boolean; future: boolean; title: string }
type CheckinWeek = { key: string; month: string; days: CheckinCell[] }
const checkinWeekdayInitials = computed(() => uiLanguage.value === 'zh'
  ? ['一', '二', '三', '四', '五', '六', '日']
  : ['M', 'T', 'W', 'T', 'F', 'S', 'S'])
const checkinMonthNames = computed(() => uiLanguage.value === 'zh'
  ? ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
  : ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
function parseIsoDay(value: string): Date {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, (month || 1) - 1, day || 1)
}
function isoDay(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}
function addDays(value: Date, days: number): Date {
  return new Date(value.getFullYear(), value.getMonth(), value.getDate() + days)
}
const checkinWeeks = computed<CheckinWeek[]>(() => {
  const summary = activityState.summary
  if (!summary) return []
  const start = parseIsoDay(summary.window_start)
  const active = new Set(summary.days)
  const dateFormatter = new Intl.DateTimeFormat(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US', {
    year: 'numeric', month: 'short', day: 'numeric',
  })
  const weeks: CheckinWeek[] = []
  for (let index = 0; index < summary.weeks; index++) {
    const days: CheckinCell[] = []
    for (let offset = 0; offset < 7; offset++) {
      const day = addDays(start, index * 7 + offset)
      const iso = isoDay(day)
      const isActive = active.has(iso)
      const isToday = iso === summary.today
      const future = iso > summary.today
      const status = future
        ? ''
        : isToday
          ? t('Checked in today', '今日已点亮')
          : isActive
            ? t('Checked in', '已点亮')
            : t('Not checked in', '未点亮')
      days.push({
        iso,
        active: isActive,
        today: isToday,
        future,
        title: status ? `${dateFormatter.format(day)} · ${status}` : '',
      })
    }
    const first = parseIsoDay(days[0].iso)
    const previous = index > 0 ? parseIsoDay(weeks[index - 1].days[0].iso) : null
    const month = !previous || previous.getMonth() !== first.getMonth() ? checkinMonthNames.value[first.getMonth()] : ''
    weeks.push({ key: days[0].iso, month, days })
  }
  return weeks
})
const checkinAriaLabel = computed(() => {
  const summary = activityState.summary
  if (!summary) return ''
  return t(
    `Longest streak ${summary.longest_streak} days. Checked in on ${summary.window_days} days in the last ${summary.weeks} weeks.`,
    `最长连续登录 ${summary.longest_streak} 天。近 ${summary.weeks} 周点亮 ${summary.window_days} 天。`,
  )
})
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
  void checkInActivity()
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

    <section
      v-if="activityState.summary && checkinWeeks.length"
      class="checkin-ledger"
      :aria-label="t('Login statistics', '登录统计')"
    >
      <div class="checkin-stat">
        <p class="checkin-kicker"><CalendarCheck2 :size="15" aria-hidden="true" />{{ t('Login streak', '登录统计') }}</p>
        <div class="checkin-number-row">
          <strong class="checkin-number">{{ activityState.summary.longest_streak }}</strong>
          <span class="checkin-number-copy">
            <b>{{ t(activityState.summary.longest_streak === 1 ? 'day' : 'days', '天') }}</b>
            <small>{{ t('Longest streak', '最长连续登录') }}</small>
          </span>
        </div>
        <p class="checkin-current">
          <span>{{ t(`Current streak ${activityState.summary.current_streak} ${activityState.summary.current_streak === 1 ? 'day' : 'days'}`, `当前连续 ${activityState.summary.current_streak} 天`) }}</span>
          <i aria-hidden="true">·</i>
          <span>{{ t(`${activityState.summary.total_days} ${activityState.summary.total_days === 1 ? 'day' : 'days'} lit in total`, `累计点亮 ${activityState.summary.total_days} 天`) }}</span>
        </p>
      </div>
      <div class="checkin-calendar">
        <div class="checkin-calendar-copy">
          <h3>{{ t('Lit dates', '点亮日期') }}</h3>
          <p>{{ t(`Checked in on ${activityState.summary.window_days} ${activityState.summary.window_days === 1 ? 'day' : 'days'} in the last ${activityState.summary.weeks} weeks.`, `近 ${activityState.summary.weeks} 周点亮了 ${activityState.summary.window_days} 天。`) }}</p>
          <div class="checkin-legend" aria-hidden="true">
            <span><i class="checkin-swatch lit"></i>{{ t('Lit', '已点亮') }}</span>
            <span><i class="checkin-swatch today"></i>{{ t('Today', '今天') }}</span>
          </div>
        </div>
        <div class="checkin-grid" role="img" :aria-label="checkinAriaLabel">
          <div class="checkin-weekdays" aria-hidden="true">
            <span></span>
            <span v-for="(initial, index) in checkinWeekdayInitials" :key="`weekday-${index}`">{{ initial }}</span>
          </div>
          <div class="checkin-weeks">
            <div
              class="checkin-months"
              aria-hidden="true"
              :style="{ gridTemplateColumns: `repeat(${activityState.summary.weeks}, var(--checkin-cell))` }"
            >
              <span v-for="week in checkinWeeks" :key="`month-${week.key}`">{{ week.month }}</span>
            </div>
            <div
              v-for="(weekday, row) in checkinWeekdayInitials"
              :key="`row-${row}`"
              class="checkin-week-row"
              aria-hidden="true"
              :style="{ gridTemplateColumns: `repeat(${activityState.summary.weeks}, var(--checkin-cell))` }"
            >
              <span
                v-for="week in checkinWeeks"
                :key="`${week.key}-${row}`"
                class="checkin-cell"
                :class="{ lit: week.days[row].active, today: week.days[row].today, future: week.days[row].future }"
                :title="week.days[row].title"
              ></span>
            </div>
          </div>
        </div>
      </div>
    </section>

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
            <path class="ledger-folder-fill" d="M0 0 H20 A10 10 0 0 1 30 10 V90.5 Q30 94 27.9 96.8 L14.1 115.2 Q12 118 12 121.5 H0 Z" />
            <rect class="ledger-folder-slot" x="13.75" y="38" width="4.5" height="28" rx="2.25" />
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

<style scoped>
.checkin-ledger {
  --checkin-cell: 13px;
  --checkin-gap: 4px;
  display: grid;
  grid-template-columns: minmax(225px, 260px) minmax(0, 1fr);
  align-items: stretch;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: var(--surface);
  box-shadow: 0 1px 0 color-mix(in srgb, var(--ink) 6%, transparent);
}
.checkin-stat {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 7px;
  min-width: 0;
  padding: 15px 22px 14px 24px;
  border-right: 1px solid var(--line);
}
.checkin-kicker {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin: 0;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .73rem;
  font-weight: 650;
  line-height: 1.2;
  letter-spacing: .06em;
  text-transform: uppercase;
}
.checkin-kicker svg { flex: none; color: var(--primary); }
.checkin-number-row { display: flex; align-items: flex-end; gap: 10px; }
.checkin-number {
  color: var(--ink);
  font-family: var(--font-display);
  font-size: 3.35rem;
  font-weight: 500;
  line-height: .86;
  letter-spacing: -.045em;
  font-variant-numeric: tabular-nums;
}
.checkin-number-copy { display: grid; gap: 1px; padding-bottom: 2px; }
.checkin-number-copy b {
  color: var(--ink);
  font-family: var(--font-editorial);
  font-size: 1rem;
  font-style: italic;
  font-weight: 500;
  line-height: 1.15;
}
.checkin-number-copy small {
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .73rem;
  line-height: 1.35;
  white-space: nowrap;
}
.checkin-current {
  display: flex;
  flex-wrap: wrap;
  gap: 1px 6px;
  margin: 0;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .73rem;
  line-height: 1.45;
}
.checkin-current i { font-style: normal; opacity: .55; }
.checkin-calendar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 22px 56px;
  min-width: 0;
  padding: 15px 22px 15px 24px;
}
.checkin-calendar-copy { display: grid; align-content: center; gap: 5px; min-width: 0; }
.checkin-calendar-copy h3 {
  margin: 0;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: 1.2rem;
  font-weight: 540;
  line-height: 1.2;
  letter-spacing: -.012em;
}
.checkin-calendar-copy p {
  margin: 0;
  max-width: 32ch;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .77rem;
  line-height: 1.55;
  text-wrap: pretty;
}
.checkin-legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 14px;
  margin-top: 3px;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .69rem;
  line-height: 1.3;
}
.checkin-legend span { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.checkin-swatch { display: inline-block; flex: none; width: 10px; height: 10px; border-radius: 3px; }
.checkin-swatch.lit {
  background: var(--marker);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 24%, transparent);
}
.checkin-swatch.today { background: var(--marker); outline: 1.5px solid var(--ink); outline-offset: 1px; }
.checkin-grid {
  display: grid;
  flex: none;
  grid-template-columns: 12px auto;
  column-gap: 7px;
  align-items: start;
  padding: 1px 3px 1px 1px;
}
.checkin-weekdays { display: grid; grid-template-rows: 16px repeat(7, var(--checkin-cell)); row-gap: var(--checkin-gap); }
.checkin-weekdays span {
  display: grid;
  place-items: center;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .61rem;
  font-weight: 600;
  line-height: 1;
}
.checkin-weeks { display: grid; row-gap: var(--checkin-gap); }
.checkin-months { display: grid; align-items: start; height: 16px; column-gap: var(--checkin-gap); }
.checkin-months span {
  overflow: visible;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .64rem;
  font-weight: 600;
  line-height: 1;
  letter-spacing: .02em;
  white-space: nowrap;
}
.checkin-week-row { display: grid; height: var(--checkin-cell); column-gap: var(--checkin-gap); }
.checkin-cell {
  display: block;
  width: var(--checkin-cell);
  height: var(--checkin-cell);
  border-radius: 3px;
  background: color-mix(in srgb, var(--ink) 9%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 4%, transparent);
  transition: background-color .15s ease, box-shadow .15s ease;
}
.checkin-cell.lit {
  background: var(--marker);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 24%, transparent);
}
.checkin-cell.future { background: transparent; box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--line) 48%, transparent); }
.checkin-cell.today { position: relative; z-index: 1; outline: 1.5px solid var(--ink); outline-offset: 1px; }
@media (max-width: 1100px) {
  .checkin-ledger { grid-template-columns: minmax(0, 1fr); }
  .checkin-stat { padding: 14px 18px 13px; border-right: 0; border-bottom: 1px solid var(--line); }
  .checkin-calendar { padding: 14px 18px 15px; }
}
@media (max-width: 640px) {
  .checkin-calendar { flex-direction: column; align-items: flex-start; gap: 12px; }
  .checkin-grid { max-width: 100%; overflow-x: auto; padding-bottom: 4px; }
}
</style>
