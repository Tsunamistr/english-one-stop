<script setup lang="ts">
import { TextCursorInput, ListOrdered, Headphones, ArrowRight, BookMarked, BookOpen, Newspaper, Star, PenLine, X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { get, post } from '../api'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import StudyTodos from '../components/StudyTodos.vue'
import '../dashboard-glass.css'
import { loadActivityYear, useActivity } from '../services/activity'
import { displayPaperTitle } from '../services/displayLabels'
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

type CheckinCell = { iso: string; active: boolean; today: boolean; future: boolean; title: string } | null
type CheckinWeek = { key: string; days: CheckinCell[] }
type YearMonthGrid = { key: string; label: string; lit: number; weeks: CheckinWeek[] }
const checkinWeekdayInitials = computed(() => uiLanguage.value === 'zh'
  ? ['一', '二', '三', '四', '五', '六', '日']
  : ['M', 'T', 'W', 'T', 'F', 'S', 'S'])
function parseIsoDay(value: string): Date {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, (month || 1) - 1, day || 1)
}
function isoDay(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}
function buildMonthWeeks(year: number, month: number, active: Set<string>, todayIso: string, dateFormatter: Intl.DateTimeFormat): { weeks: CheckinWeek[]; lit: number } {
  const first = new Date(year, month, 1)
  const lastDay = new Date(year, month + 1, 0).getDate()
  const leading = (first.getDay() + 6) % 7
  const weekCount = Math.ceil((leading + lastDay) / 7)
  const weeks: CheckinWeek[] = []
  let lit = 0
  for (let index = 0; index < weekCount; index++) {
    const days: CheckinCell[] = []
    for (let offset = 0; offset < 7; offset++) {
      const dayNumber = index * 7 + offset - leading + 1
      if (dayNumber < 1 || dayNumber > lastDay) {
        days.push(null)
        continue
      }
      const day = new Date(year, month, dayNumber)
      const iso = isoDay(day)
      const isActive = active.has(iso)
      if (isActive) lit += 1
      const isToday = iso === todayIso
      const future = iso > todayIso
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
    weeks.push({ key: isoDay(new Date(year, month, index * 7 - leading + 1)), days })
  }
  return { weeks, lit }
}
const checkinWeeks = computed<CheckinWeek[]>(() => {
  const summary = activityState.summary
  if (!summary) return []
  const today = parseIsoDay(summary.today)
  const dateFormatter = new Intl.DateTimeFormat(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US', {
    year: 'numeric', month: 'short', day: 'numeric',
  })
  return buildMonthWeeks(today.getFullYear(), today.getMonth(), new Set(summary.month_days || []), summary.today, dateFormatter).weeks
})
const yearCalendarOpen = ref(false)
const yearCalendarLoading = ref(false)
const yearCalendarError = ref('')
const yearCalendarDays = ref<string[]>([])
const yearCalendarWrap = ref<HTMLElement | null>(null)
const yearCalendarButton = ref<HTMLButtonElement | null>(null)
const yearMonthGrids = computed<YearMonthGrid[]>(() => {
  const year = now.value.getFullYear()
  const todayIso = today.value.iso
  const active = new Set(yearCalendarDays.value)
  const locale = uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US'
  const dateFormatter = new Intl.DateTimeFormat(locale, { year: 'numeric', month: 'short', day: 'numeric' })
  const monthFormatter = new Intl.DateTimeFormat(locale, { month: 'short' })
  return Array.from({ length: 12 }, (_, month) => {
    const { weeks, lit } = buildMonthWeeks(year, month, active, todayIso, dateFormatter)
    return {
      key: `${year}-${String(month + 1).padStart(2, '0')}`,
      label: uiLanguage.value === 'zh' ? `${month + 1}月` : monthFormatter.format(new Date(year, month, 1)),
      lit,
      weeks,
    }
  })
})
async function loadYearCalendar() {
  yearCalendarLoading.value = true
  yearCalendarError.value = ''
  try {
    const result = await loadActivityYear(now.value.getFullYear())
    yearCalendarDays.value = Array.isArray(result.days) ? result.days : []
  } catch (cause) {
    yearCalendarError.value = String(cause)
  } finally {
    yearCalendarLoading.value = false
  }
}
function toggleYearCalendar() {
  if (yearCalendarOpen.value) {
    yearCalendarOpen.value = false
    return
  }
  yearCalendarOpen.value = true
  void loadYearCalendar()
}
function closeYearCalendar(restoreFocus = false) {
  yearCalendarOpen.value = false
  if (restoreFocus) yearCalendarButton.value?.focus()
}
function onYearCalendarPointerDown(event: PointerEvent) {
  if (!yearCalendarOpen.value) return
  const target = event.target as Node | null
  if (yearCalendarWrap.value && target && !yearCalendarWrap.value.contains(target)) yearCalendarOpen.value = false
}
function onYearCalendarKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && yearCalendarOpen.value) closeYearCalendar(true)
}
const checkinAriaLabel = computed(() => {
  const summary = activityState.summary
  if (!summary) return ''
  return t(
    `Current streak ${summary.current_streak} days. Checked in on ${summary.month_days.length} days this month, ${summary.total_days} days in total.`,
    `当前连续登录 ${summary.current_streak} 天。本月点亮 ${summary.month_days.length} 天，累计点亮 ${summary.total_days} 天。`,
  )
})
const streakDigits = computed(() => String(activityState.summary?.current_streak ?? 0).length)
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
const vocabularyCounts = ref({ total: 0, review: 0, mastered: 0, frequent: 0, pending: 0 })
const readingPreview = ref<any[]>([])
const readingCounts = ref({ all: 0, unread: 0, saved: 0 })
const readingFeeds = ref<any[]>([])
const tutorData = ref<any>(null)
const tutorLoadFailed = ref(false)
const homeModulesReady = ref(false)
const vocabularyWordsFailed = ref(false)
const readingArticlesFailed = ref(false)
const readingEnabledFeeds = computed(() => readingFeeds.value.filter(feed => feed.enabled).length)
const readingTotalFeeds = computed(() => readingFeeds.value.length)
const tutorStatus = computed(() => tutorData.value?.status ?? { speech_available: false, ai_available: false, ai_model: '' })
const tutorReady = computed(() => Boolean(tutorStatus.value.speech_available && tutorStatus.value.ai_available))
const tutorRolesCount = computed(() => (tutorLoadFailed.value ? '—' : Number(tutorData.value?.roles?.length || 0)))
const tutorTopicsCount = computed(() => (tutorLoadFailed.value ? '—' : Number(tutorData.value?.topics?.length || 0)))
const tutorSessionsCount = computed(() => (tutorLoadFailed.value ? '—' : Number(tutorData.value?.sessions?.length || 0)))
const tutorLatestSession = computed(() => tutorData.value?.sessions?.[0] || null)
const tutorStatusText = computed(() => {
  if (tutorLoadFailed.value) return t('AI Tutor status could not load — open it to check.', '暂时无法读取 AI 口语状态，进入页面查看。')
  if (tutorReady.value) return t('Voice and chat model ready', '语音与对话模型已就绪')
  return t('Setup needed — open AI Tutor to configure voice or chat model', '需要配置语音或对话模型，进入后按提示完成')
})
const tutorLatestTitle = computed(() => {
  const latest = tutorLatestSession.value
  if (!latest) return ''
  return `${latest.role_name} × ${latest.topic_title || (latest.mode === 'free' ? t('Free talk', '自由闲聊') : t('Untitled topic', '未命名主题'))}`
})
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
// Subjective questions (translation + writing) are bound to a paper and graded
// with the whole paper, so one combined row opens the newest paper at its first
// subjective question instead of starting a random single-unit session.
const SUBJECTIVE_KINDS = ['translation', 'writing'] as const
type SubjectiveKind = (typeof SUBJECTIVE_KINDS)[number]
const subjectiveBusy = ref(false)
function subjectiveCount(kind: SubjectiveKind) {
  return Number(data.value?.subjective_type_counts?.[kind] || 0)
}
const subjectiveTotal = computed(() => SUBJECTIVE_KINDS.reduce((sum, kind) => sum + subjectiveCount(kind), 0))
function subjectiveTarget(): any {
  const target = data.value?.subjective_targets?.subjective
  if (!target || !Number(target.paper_id) || !Number(target.question_id)) return null
  return target
}
const hasSubjective = computed(() => subjectiveTotal.value > 0 && !!subjectiveTarget())
const subjectivePaper = computed(() => displayPaperTitle(subjectiveTarget()?.paper_title || ''))
const subjectiveRowTitle = computed(() => {
  if (!subjectivePaper.value) return t('Opens the paper at its first subjective question; switch tabs for the rest', '打开所在试卷并定位到第一道主观题，其余题目可在卷内切换')
  return t(
    `Opens ${subjectivePaper.value} at its first subjective question; switch tabs for the rest`,
    `打开 ${subjectivePaper.value} 并定位到第一道主观题，其余题目可在卷内切换`,
  )
})
const hasAnyPractice = computed(() =>
  ['cloze', 'reading', 'part_b', 'listening'].some(hasPracticeType) || hasSubjective.value,
)
const suggestedType = computed(() =>
  ['reading', 'cloze', 'part_b', 'listening'].find(hasPracticeType) || null,
)
const suggestedPracticeLabel = computed(() => suggestedType.value === 'listening' ? t('Start a set', '开始一组真题') : t('Start a paper', '开始一篇真题'))
function startSuggestedPractice() {
  if (suggestedType.value) void randomPractice(suggestedType.value)
}
const practiceCountUnit = (type: string, count = practiceCount(type)) =>
  type === 'listening'
    ? t(count === 1 ? 'set ready' : 'sets ready', '套可练')
    : t(count === 1 ? 'question' : 'questions', '题可练')
async function startSubjective() {
  if (subjectiveBusy.value) return
  const target = subjectiveTarget()
  if (!target) return
  subjectiveBusy.value = true
  try {
    const session: any = await post('/practice/sessions', {
      mode: 'paper',
      paper_id: Number(target.paper_id),
      shuffle_options: true,
    })
    await router.push({ path: `/practice/${session.id}`, query: { subjective: String(target.question_id) } })
  } catch (e) {
    error.value = String(e)
  } finally {
    subjectiveBusy.value = false
  }
}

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

  let results: PromiseSettledResult<any>[] = []
  for (let attempt = 0; attempt < 2; attempt++) {
    results = await Promise.allSettled([
      embedded && !data.value ? Promise.resolve(embedded) : get('/startup'),
      get('/vocabulary/home?limit=20'),
      get('/vocabulary/status'),
      get('/reading/articles?state=unread&sort=latest&limit=3'),
      get('/reading/feeds'),
      get('/tutor/bootstrap'),
    ])
    if (results[0]?.status === 'fulfilled') break
    if (attempt === 0) await wait(500)
  }
  const [dashboardResult, wordsResult, vocabStatusResult, readingArticlesResult, readingFeedsResult, tutorResult] = results
  if (dashboardResult?.status === 'fulfilled') data.value = dashboardResult.value
  else error.value = t('Home data could not be loaded. Refresh the page to try again.', '首页数据暂时没有加载成功，请刷新页面重试。')
  vocabularyWordsFailed.value = wordsResult?.status !== 'fulfilled'
  vocabulary.value = wordsResult?.status === 'fulfilled' ? wordsResult.value.items || [] : []
  const vocabCounts = vocabStatusResult?.status === 'fulfilled' ? vocabStatusResult.value.counts || {} : {}
  vocabularyCounts.value = {
    total: Number(vocabCounts.total || 0),
    review: Number(vocabCounts.review || 0),
    mastered: Number(vocabCounts.mastered || 0),
    frequent: Number(vocabCounts.frequent || 0),
    pending: Number(vocabCounts.pending || 0),
  }
  const readingResult = readingArticlesResult?.status === 'fulfilled' ? readingArticlesResult.value : null
  readingArticlesFailed.value = readingArticlesResult?.status !== 'fulfilled'
  readingPreview.value = readingResult?.items || []
  readingCounts.value = {
    all: Number(readingResult?.counts?.all || 0),
    unread: Number(readingResult?.counts?.unread || 0),
    saved: Number(readingResult?.counts?.saved || 0),
  }
  readingFeeds.value = readingFeedsResult?.status === 'fulfilled' ? readingFeedsResult.value.feeds || [] : []
  tutorLoadFailed.value = tutorResult?.status !== 'fulfilled'
  tutorData.value = tutorResult?.status === 'fulfilled' ? tutorResult.value : null
  homeModulesReady.value = true
  vocabularyPage.value = 0
}

onMounted(async () => {
  void checkInActivity()
  await loadHome()
  startVocabularyRotation()
  document.addEventListener('pointerdown', onYearCalendarPointerDown)
  document.addEventListener('keydown', onYearCalendarKeydown)
  clockTimer = window.setInterval(refreshToday, 60000)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onYearCalendarPointerDown)
  document.removeEventListener('keydown', onYearCalendarKeydown)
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
  <div class="page glass-dashboard" :class="{ 'is-zh-ui': uiLanguage === 'zh' }">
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
      <aside class="masthead-aside">
        <div ref="yearCalendarWrap" class="masthead-date-wrap">
          <button
            ref="yearCalendarButton"
            class="masthead-date"
            type="button"
            :aria-label="t(`Today is ${today.weekday}, ${today.month} ${today.day}, ${today.year}. Open the ${today.year} check-in calendar.`, `今天 ${today.year} 年 ${today.month}${today.day}日 ${today.weekday}。打开 ${today.year} 年打卡日历。`)"
            aria-haspopup="dialog"
            aria-controls="year-calendar-popover"
            :aria-expanded="yearCalendarOpen"
            @click="toggleYearCalendar"
          >
            <span class="date-day">{{ today.day }}</span>
            <span class="date-meta">
              <span class="date-month">{{ today.month }}</span>
              <span class="date-weekday">{{ today.weekday }}</span>
              <span class="date-year">{{ today.year }}</span>
            </span>
          </button>
          <div
            v-if="yearCalendarOpen"
            id="year-calendar-popover"
            class="year-calendar-popover card"
            role="dialog"
            :aria-label="t(`${today.year} check-in calendar`, `${today.year} 年打卡日历`)"
          >
            <header class="year-calendar-head">
              <div>
                <p class="eyebrow">CHECK-IN CALENDAR</p>
                <h3>{{ today.year }} · {{ t(`${yearCalendarDays.length} days checked in`, `已打卡 ${yearCalendarDays.length} 天`) }}</h3>
              </div>
              <button class="year-calendar-close" type="button" :aria-label="t('Close calendar', '关闭日历')" @click="closeYearCalendar(true)"><X :size="16" /></button>
            </header>
            <p v-if="yearCalendarLoading" class="year-calendar-state">{{ t('Loading the year…', '正在读取全年记录…') }}</p>
            <p v-else-if="yearCalendarError" class="year-calendar-state is-error" role="alert">{{ yearCalendarError }}</p>
            <div v-else class="year-calendar-grid">
              <section v-for="month in yearMonthGrids" :key="month.key" class="year-month">
                <header>
                  <strong>{{ month.label }}</strong>
                  <small>{{ month.lit }} {{ t('days', '天') }}</small>
                </header>
                <div class="year-month-weekdays" aria-hidden="true">
                  <span v-for="(initial, index) in checkinWeekdayInitials" :key="`ym-${month.key}-${index}`">{{ initial }}</span>
                </div>
                <div class="year-month-cells">
                  <template v-for="week in month.weeks" :key="week.key">
                    <span
                      v-for="(day, weekday) in week.days"
                      :key="`${week.key}-${weekday}`"
                      class="checkin-cell"
                      :class="{ lit: day?.active, today: day?.today, future: day?.future, 'is-empty': !day }"
                      :title="day?.title || ''"
                    ></span>
                  </template>
                </div>
              </section>
            </div>
          </div>
        </div>
        <section
          v-if="activityState.summary && checkinWeeks.length"
          class="checkin-card"
          :class="{ 'is-double': streakDigits === 2, 'is-triple': streakDigits === 3, 'is-many': streakDigits >= 4 }"
          :aria-label="t('Login statistics', '登录统计')"
        >
          <div class="checkin-stat">
            <span class="checkin-label">{{ t('Current streak', '当前连续登录') }}</span>
            <strong class="checkin-number">{{ activityState.summary.current_streak }}</strong>
          </div>
          <div class="checkin-dots">
            <div class="checkin-weekdays" aria-hidden="true">
              <span v-for="(initial, index) in checkinWeekdayInitials" :key="`weekday-${index}`">{{ initial }}</span>
            </div>
            <div class="checkin-grid" role="img" :aria-label="checkinAriaLabel">
              <template v-for="week in checkinWeeks" :key="week.key">
                <span
                  v-for="(day, weekday) in week.days"
                  :key="`${week.key}-${weekday}`"
                  class="checkin-cell"
                  :class="{ lit: day?.active, today: day?.today, future: day?.future, 'is-empty': !day }"
                  :title="day?.title || ''"
                ></span>
              </template>
            </div>
          </div>
        </section>
      </aside>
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
          <button
            v-if="hasSubjective"
            class="practice-row"
            type="button"
            :disabled="subjectiveBusy"
            :aria-busy="subjectiveBusy"
            :title="subjectiveRowTitle"
            @click="startSubjective"
          >
            <span class="practice-icon"><PenLine :size="23" aria-hidden="true" /></span>
            <span class="practice-copy"><strong>{{ t('Subjective', '主观题') }}</strong><small><b>{{ subjectiveTotal }}</b> {{ practiceCountUnit('subjective', subjectiveTotal) }}</small></span>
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

    <div v-if="homeModulesReady" class="home-modules">
      <section class="home-module vocabulary-module" aria-labelledby="home-vocabulary-title">
        <div class="board-heading module-heading">
          <h2 id="home-vocabulary-title">{{ t('Vocabulary', '单词本') }}</h2>
          <p>{{ t('Words worth keeping close.', '把遇见的词留下来。') }}</p>
        </div>
        <div
          class="module-card"
          @mouseenter="tickerPaused = true"
          @mouseleave="tickerPaused = false"
          @focusin="tickerPaused = true"
          @focusout="tickerPaused = false"
        >
          <dl class="module-stats">
            <div><dt>{{ t('Words', '词条') }}</dt><dd>{{ vocabularyCounts.total }}</dd></div>
            <div><dt>{{ t('Due today', '今日到期') }}</dt><dd>{{ vocabularyCounts.review }}</dd></div>
            <div><dt>{{ t('Mastered', '已掌握') }}</dt><dd>{{ vocabularyCounts.mastered }}</dd></div>
          </dl>
          <div v-if="vocabulary.length" class="module-vocab-body">
            <div class="module-vocab-head">
              <span>{{ t('Quick review', '词汇回顾') }}</span>
              <div v-if="vocabularyPages.length > 1" class="module-dots" role="group" :aria-label="t('Vocabulary review pages', '词汇回顾翻页')">
                <button
                  v-for="(page, index) in vocabularyPages"
                  :key="index"
                  type="button"
                  class="module-dot"
                  :class="{ active: vocabularyPage === index }"
                  :aria-label="t(`Page ${index + 1} of ${vocabularyPages.length}`, `第 ${index + 1} 页，共 ${vocabularyPages.length} 页`)"
                  :aria-current="vocabularyPage === index ? 'true' : undefined"
                  @click="showVocabularyPage(index)"
                ></button>
              </div>
            </div>
            <div class="module-vocab-window">
              <Transition name="vocabulary-flip" mode="out-in">
                <div :key="vocabularyPage" class="module-vocab-grid">
                  <RouterLink v-for="word in visibleWords" :key="word.id" :to="`/vocabulary?word=${word.id}`" class="module-word">
                    <Star v-if="word.is_frequent" class="vocab-star" :size="14" fill="currentColor" :aria-label="t('High-frequency word', '高频词')" />
                    <span class="module-word-copy">
                      <strong>{{ word.lemma || word.term }}</strong>
                      <small :title="wordMeaning(word)">{{ wordMeaning(word) }}</small>
                    </span>
                  </RouterLink>
                </div>
              </Transition>
            </div>
          </div>
          <div v-else-if="vocabularyWordsFailed" class="module-empty">
            <span class="module-empty-icon" aria-hidden="true"><BookMarked :size="19" /></span>
            <div>
              <strong>{{ t('Quick review could not load', '词汇速览暂时没有加载出来') }}</strong>
              <p>{{ t('Your saved words are safe. Open vocabulary to review them, or check back in a moment.', '已保存的单词不受影响，可以前往单词本复习，或稍后再试。') }}</p>
            </div>
          </div>
          <div v-else-if="vocabularyCounts.total > 0" class="module-empty">
            <span class="module-empty-icon" aria-hidden="true"><BookMarked :size="19" /></span>
            <div>
              <strong>{{ t('Meanings are on the way', '释义正在整理') }}</strong>
              <p>{{ t(`Your vocabulary book already holds ${vocabularyCounts.total} words. Quick-review cards appear here as soon as their meanings are ready.`, `单词本里已有 ${vocabularyCounts.total} 个词条，释义整理完成后会出现在这里。`) }}</p>
            </div>
          </div>
          <div v-else class="module-empty">
            <span class="module-empty-icon" aria-hidden="true"><BookMarked :size="19" /></span>
            <div>
              <strong>{{ t('No words saved yet', '单词本还是空的') }}</strong>
              <p>{{ t('Look up a word while reading or start Word study — new words join your review queue.', '阅读时查词或开始背单词，生词会自动加入复习队列。') }}</p>
            </div>
          </div>
          <div class="module-foot">
            <RouterLink class="module-foot-link" to="/vocabulary">{{ t('Open vocabulary', '查看单词本') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-if="vocabularyCounts.review > 0" class="module-foot-action" to="/vocabulary?review=scheduled">{{ t(`Review ${vocabularyCounts.review} due`, `复习到期 ${vocabularyCounts.review} 词`) }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-else class="module-foot-action" to="/vocabulary/study">{{ t('Start word study', '开始背单词') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
          </div>
        </div>
      </section>

      <section class="home-module reading-module" aria-labelledby="home-reading-title">
        <div class="board-heading module-heading">
          <h2 id="home-reading-title">{{ t('Reading', '外刊阅读') }}</h2>
          <p>{{ t('Long-form pieces from the sources you follow.', '来自常读外刊的完整原文。') }}</p>
        </div>
        <div class="module-card">
          <dl class="module-stats">
            <div><dt>{{ t('Unread', '未读') }}</dt><dd>{{ readingCounts.unread }}</dd></div>
            <div><dt>{{ t('Saved', '收藏') }}</dt><dd>{{ readingCounts.saved }}</dd></div>
            <div><dt>{{ t('Sources', '订阅源') }}</dt><dd>{{ readingEnabledFeeds }}</dd></div>
          </dl>
          <div v-if="readingPreview.length" class="module-reading-list">
            <RouterLink v-for="article in readingPreview" :key="article.id" class="module-article" :to="`/reading?article=${article.id}`">
              <span class="module-article-copy">
                <small>
                  {{ article.feed_title }}
                  <template v-if="article.reading_minutes"> · {{ t(`${article.reading_minutes} min read`, `${article.reading_minutes} 分钟`) }}</template>
                  <template v-if="article.exam_words"> · {{ t(`${article.exam_words} exam words`, `考纲词 ${article.exam_words}`) }}</template>
                </small>
                <strong>{{ article.title }}</strong>
              </span>
              <ArrowRight class="module-article-arrow" :size="16" aria-hidden="true" />
            </RouterLink>
          </div>
          <div v-else-if="readingArticlesFailed" class="module-empty">
            <span class="module-empty-icon" aria-hidden="true"><Newspaper :size="19" /></span>
            <div>
              <strong>{{ t('Articles could not load', '文章列表暂时没有加载出来') }}</strong>
              <p>{{ t('Open reading to check your sources, or try again in a moment.', '可以前往外刊阅读检查订阅源，或稍后再试。') }}</p>
            </div>
          </div>
          <div v-else class="module-empty">
            <span class="module-empty-icon" aria-hidden="true"><Newspaper :size="19" /></span>
            <div>
              <strong>{{ readingTotalFeeds ? t('All caught up', '全部读完了') : t('No sources yet', '还没有订阅源') }}</strong>
              <p v-if="readingTotalFeeds">{{ t('No unread articles right now. Saved pieces stay here whenever you want them.', '当前没有未读文章，收藏的文章会一直保留。') }}</p>
              <p v-else>{{ t('Open Reading to add an RSS feed or import an OPML list.', '前往外刊阅读添加 RSS 订阅源或导入 OPML 列表。') }}</p>
            </div>
          </div>
          <div class="module-foot">
            <RouterLink class="module-foot-link" to="/reading">{{ t('Open reading', '查看外刊阅读') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-if="readingCounts.unread > 0" class="module-foot-action" to="/reading?state=unread">{{ t('Read unread', '阅读未读') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-else-if="readingCounts.saved > 0" class="module-foot-action" to="/reading?state=saved">{{ t('Saved articles', '收藏文章') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-else class="module-foot-action" to="/reading">{{ t('Browse sources', '浏览订阅源') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
          </div>
        </div>
      </section>

      <section class="home-module tutor-module" aria-labelledby="home-tutor-title">
        <div class="board-heading module-heading">
          <h2 id="home-tutor-title">{{ t('AI Tutor', 'AI 口语对话') }}</h2>
          <p>{{ t('Talk out loud with a character — every session ends with a review.', '和角色开口聊，每次对话结束都会生成一份复盘。') }}</p>
        </div>
        <div class="module-card tutor-home-card">
          <dl class="module-stats">
            <div><dt>{{ t('Characters', '角色') }}</dt><dd>{{ tutorRolesCount }}</dd></div>
            <div><dt>{{ t('Topics', '主题') }}</dt><dd>{{ tutorTopicsCount }}</dd></div>
            <div><dt>{{ t('Sessions', '练习记录') }}</dt><dd>{{ tutorSessionsCount }}</dd></div>
          </dl>
          <div class="tutor-home-body">
            <div class="tutor-home-intro">
              <p class="eyebrow">SPEAK · LISTEN · REVIEW</p>
              <h3>{{ t('Pick a character and start talking — a focused scene, or anything at all.', '选个角色直接开口，想练主题场景或者随便聊都可以。') }}</h3>
              <p>{{ t('Replies come back as voice with natural tone, and you get a practical review when the conversation ends.', '角色会带语气地语音回应，聊完还会得到一份可操作的复盘。') }}</p>
              <span class="tutor-home-status" :class="{ 'is-ready': tutorReady }">
                <span class="tutor-home-status-dot" aria-hidden="true"></span>
                {{ tutorStatusText }}
              </span>
            </div>
            <div class="tutor-home-modes">
              <RouterLink class="tutor-home-mode" to="/assistant">
                <span class="tutor-home-mode-tag">SCENE</span>
                <strong>{{ t('Scene practice', '主题练习') }}</strong>
                <small>{{ t('A role × a topic with a clear goal', '角色 × 主题，带着目标练') }}</small>
                <ArrowRight :size="15" aria-hidden="true" />
              </RouterLink>
              <RouterLink class="tutor-home-mode" to="/assistant?tab=free">
                <span class="tutor-home-mode-tag">FREE</span>
                <strong>{{ t('Free talk', '自由闲聊') }}</strong>
                <small>{{ t('No topic; 36 voice tags for richer tone', '不设主题，36 个语气标签') }}</small>
                <ArrowRight :size="15" aria-hidden="true" />
              </RouterLink>
            </div>
          </div>
          <div class="module-foot tutor-home-foot">
            <RouterLink class="module-foot-link" to="/assistant">{{ t('Open AI Tutor', '打开 AI 口语对话') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
            <RouterLink v-if="tutorLatestSession" class="module-foot-action" to="/assistant?tab=history">
              {{ t('Last session', '上次练习') }} · {{ tutorLatestTitle }}<ArrowRight :size="14" aria-hidden="true" />
            </RouterLink>
            <RouterLink v-else class="module-foot-action" to="/assistant?tab=free">{{ t('Start a free talk', '开始自由闲聊') }}<ArrowRight :size="14" aria-hidden="true" /></RouterLink>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.masthead-aside {
  display: flex;
  flex: none;
  flex-direction: column;
  align-items: flex-end;
  gap: 54px;
  width: 204px;
}
.checkin-card {
  --checkin-dot: 8px;
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr);
  align-items: start;
  column-gap: 2px;
  width: 100%;
}
.checkin-card.is-double,
.checkin-card.is-triple,
.checkin-card.is-many {
  grid-template-columns: 88px minmax(0, 1fr);
  column-gap: 4px;
}
.checkin-stat { display: grid; gap: 8px; min-width: 0; transform: translateY(-40px); }
.checkin-card.is-double .checkin-stat { transform: translateY(-38px); }
.checkin-card.is-triple .checkin-stat { transform: translateY(-36px); }
.checkin-card.is-many .checkin-stat { transform: translateY(-33px); }
.checkin-label {
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .68rem;
  font-weight: 600;
  line-height: 1.05;
  white-space: nowrap;
}
.checkin-number {
  display: block;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: 3.15rem;
  font-weight: 500;
  line-height: .9;
  letter-spacing: -.035em;
  font-variant-numeric: tabular-nums;
}
.checkin-card.is-double .checkin-number { font-size: 2.85rem; }
.checkin-card.is-triple .checkin-number { font-size: 2.3rem; }
.checkin-card.is-many .checkin-number { font-size: 1.8rem; }
.checkin-dots { min-width: 0; transform: translateY(9px); }
.checkin-card.is-double .checkin-dots { transform: translateY(8px); }
.checkin-card.is-triple .checkin-dots { transform: translateY(5px); }
.checkin-card.is-many .checkin-dots { transform: translateY(4px); }
.checkin-weekdays {
  display: grid;
  grid-template-columns: repeat(7, var(--checkin-dot));
  justify-content: space-between;
  margin-bottom: 6px;
}
.checkin-weekdays span {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .63rem;
  font-weight: 600;
  line-height: 1;
}
.checkin-grid {
  display: grid;
  grid-template-columns: repeat(7, var(--checkin-dot));
  justify-content: space-between;
  row-gap: 9px;
}
.checkin-cell {
  display: block;
  width: var(--checkin-dot);
  height: var(--checkin-dot);
  border-radius: 50%;
  background: color-mix(in srgb, var(--ink) 20%, transparent);
  transition: background-color .15s ease;
}
.checkin-cell.lit {
  background: var(--marker);
  box-shadow: 2px 2px 0 color-mix(in srgb, var(--ink) 66%, transparent);
}
.checkin-cell.future { background: color-mix(in srgb, var(--ink) 9%, transparent); }
.checkin-cell.is-empty { background: transparent; box-shadow: none; }
.checkin-cell.today:not(.lit) {
  background: transparent;
  box-shadow: inset 0 0 0 2px var(--ink);
}
.masthead-date-wrap { position: relative; display: flex; width: 100%; justify-content: flex-end; }
.masthead-date { font: inherit; text-align: left; cursor: pointer; }
.masthead-date:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.year-calendar-popover {
  --checkin-dot: 7px;
  position: absolute;
  top: calc(100% + 12px);
  right: 0;
  z-index: 80;
  width: min(680px, calc(100vw - 40px));
  max-height: min(76vh, 660px);
  overflow: auto;
  padding: 16px 18px 18px;
  border: 1px solid var(--line-strong);
  border-radius: 12px;
  background: var(--surface-solid);
  box-shadow: var(--shadow);
  text-align: left;
}
.year-calendar-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.year-calendar-head .eyebrow { margin: 0 0 4px; }
.year-calendar-head h3 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1rem; font-weight: 600; }
.year-calendar-close { display: grid; place-items: center; width: 30px; height: 30px; flex: none; border: 1px solid var(--line); border-radius: 8px; background: transparent; color: var(--muted); cursor: pointer; }
.year-calendar-close:hover { color: var(--ink); background: var(--primary-faint); }
.year-calendar-state { margin: 18px 0 8px; color: var(--muted); font-size: .82rem; }
.year-calendar-state.is-error { color: var(--danger); }
.year-calendar-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px 20px; }
.year-month { min-width: 0; }
.year-month > header { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 5px; }
.year-month > header strong { color: var(--ink); font-family: var(--font-display); font-size: .86rem; font-weight: 600; }
.year-month > header small { color: var(--muted); font-size: .66rem; }
.year-month-weekdays { display: grid; grid-template-columns: repeat(7, var(--checkin-dot)); justify-content: space-between; margin-bottom: 4px; }
.year-month-weekdays span { color: var(--muted); font-size: .52rem; font-weight: 600; text-align: center; line-height: 1; }
.year-month-cells { display: grid; grid-template-columns: repeat(7, var(--checkin-dot)); justify-content: space-between; row-gap: 5px; }
.year-month-cells .checkin-cell { width: var(--checkin-dot); height: var(--checkin-dot); box-shadow: none; }
.year-month-cells .checkin-cell.lit { box-shadow: 1.5px 1.5px 0 color-mix(in srgb, var(--ink) 45%, transparent); }
.year-month-cells .checkin-cell.is-empty { box-shadow: none; }
.year-month-cells .checkin-cell.today:not(.lit) { box-shadow: inset 0 0 0 1.5px var(--ink); }
@media (max-width: 760px) {
  .year-calendar-popover { width: min(560px, calc(100vw - 32px)); }
  .year-calendar-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 460px) {
  .year-calendar-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 760px) {
  .masthead-aside { width: auto; }
  .checkin-card { display: none; }
}
</style>
