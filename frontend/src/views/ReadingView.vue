<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  AlertCircle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Check,
  CheckCircle2,
  ExternalLink,
  LoaderCircle,
  Newspaper,
  Plus,
  RefreshCw,
  Rss,
  Search,
  Settings2,
  Trash2,
  Upload,
  X,
} from 'lucide-vue-next'
import { del, get, patch, post } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { formatPhonetic } from '../services/phonetic'
import { confirmDialog } from '../platform/dialogs'
import { useUiLanguage } from '../services/uiLanguage'

type Feed = {
  id: number
  title: string
  url: string
  site_url: string
  description: string
  category: string
  license: string
  is_builtin: boolean
  builtin_key: string
  enabled: boolean
  last_fetched_at: string | null
  last_status: string
  last_error: string
  total_count: number
  unread_count: number
  saved_count: number
}
type SourceGroup = {
  key: string
  title: string
  feeds: Feed[]
  feedIds: number[]
  unread: number
  total: number
  enabled: boolean
  offline: boolean
  errorText: string
}
type ArticleSummary = {
  id: number
  feed_id: number
  title: string
  link: string
  author: string
  summary: string
  published_at: string
  is_read: boolean
  is_saved: boolean
  word_count: number
  reading_minutes: number
  topic: string
  exam_words: number
  exam_coverage: number
  feed_title: string
  feed_site_url: string
  feed_license: string
  feed_is_builtin: boolean
  feed_builtin_key: string
}
type ArticleDetail = ArticleSummary & {
  content_html: string
  image_url: string
  fetched_at: string
  feed_description: string
}

const { t, uiLanguage } = useUiLanguage()
const route = useRoute()
const PAGE_SIZE = 30
const LIST_STATES = ['all', 'unread', 'saved'] as const
type ListState = (typeof LIST_STATES)[number]

const feeds = ref<Feed[]>([])
const articles = ref<ArticleSummary[]>([])
const total = ref(0)
const counts = ref({ all: 0, unread: 0, saved: 0 })
const selectedGroupKey = ref<string | null>(null)
const selectedFeedId = ref<number | null>(null)
const initialListState = LIST_STATES.find(item => item === route.query.state) || 'all'
const initialSort = route.query.sort === 'exam' ? 'exam' : route.query.sort === 'latest' ? 'latest' : null
const stateFilter = ref<ListState>(initialListState)
const sortMode = ref<'latest' | 'exam'>(initialSort || (localStorage.getItem('reading-sort') === 'exam' ? 'exam' : 'latest'))
const search = ref('')
const loadingFeeds = ref(true)
const loadingArticles = ref(false)
const refreshing = ref(false)
const error = ref('')
const notice = ref('')
const refreshErrors = ref<Array<{ feed_id: number; title: string; error: string }>>([])
let noticeTimer: ReturnType<typeof setTimeout> | undefined
let searchTimer: ReturnType<typeof setTimeout> | undefined
let disposed = false
let listToken = 0
let autoRefreshStarted = false

const readerOpen = ref(false)
const readerArticleId = ref(0)
const selectedArticle = ref<ArticleDetail | null>(null)
const loadingArticle = ref(false)
const articleError = ref('')

const showSources = ref(false)
const sourceBusy = ref('')
const addUrl = ref('')
const addTitle = ref('')
const addError = ref('')
const modalNotice = ref('')
const opmlInput = ref<HTMLInputElement | null>(null)

const lookup = reactive({
  visible: false,
  x: 0,
  y: 0,
  term: '',
  loading: false,
  adding: false,
  added: false,
  error: '',
  result: null as any,
})
let lookupToken = 0

const tabs = computed(() => [
  { key: 'all' as const, label: t('All', '全部'), count: counts.value.all },
  { key: 'unread' as const, label: t('Unread', '未读'), count: counts.value.unread },
  { key: 'saved' as const, label: t('Saved', '收藏'), count: counts.value.saved },
])
// Channels from the same publisher stay separate feeds in SQLite (so each RSS
// URL is fetched, paused and removed on its own) but are shown as one grouped
// source in the rail; selecting a group queries all of its feeds together.
function builtinGroupKey(feed: Feed) {
  if (!feed.is_builtin) return ''
  if (feed.builtin_key.startsWith('conversation-')) return 'conversation'
  if (feed.builtin_key.startsWith('cgtn-')) return 'cgtn'
  return ''
}
function groupKeyForFeed(feed: Feed) {
  return builtinGroupKey(feed) || `feed:${feed.id}`
}
function groupLabel(group: SourceGroup, feed: Feed) {
  const prefix = `${group.title} · `
  return feed.title.startsWith(prefix) ? feed.title.slice(prefix.length) : feed.title
}
const sourceGroups = computed<SourceGroup[]>(() => {
  const groups: SourceGroup[] = []
  const byKey = new Map<string, SourceGroup>()
  for (const feed of feeds.value) {
    const key = groupKeyForFeed(feed)
    let group = byKey.get(key)
    if (!group) {
      const title = key === 'conversation' ? 'The Conversation' : key === 'cgtn' ? 'CGTN' : feed.title
      group = { key, title, feeds: [], feedIds: [], unread: 0, total: 0, enabled: false, offline: false, errorText: '' }
      byKey.set(key, group)
      groups.push(group)
    }
    group.feeds.push(feed)
  }
  for (const group of groups) {
    group.feedIds = group.feeds.map(feed => feed.id)
    group.unread = group.feeds.reduce((sum, feed) => sum + Number(feed.unread_count || 0), 0)
    group.total = group.feeds.reduce((sum, feed) => sum + Number(feed.total_count || 0), 0)
    group.enabled = group.feeds.some(feed => feed.enabled)
    group.offline = !group.enabled
    group.errorText = group.feeds
      .filter(feed => feed.last_status === 'error')
      .map(feed => `${feed.title}: ${feed.last_error || t('Fetch failed', '抓取失败')}`)
      .join('\n')
  }
  return groups
})
const currentGroup = computed(() => selectedGroupKey.value ? sourceGroups.value.find(group => group.key === selectedGroupKey.value) || null : null)
const selectedFeed = computed(() => selectedFeedId.value !== null ? feeds.value.find(feed => feed.id === selectedFeedId.value) || null : null)
const allUnread = computed(() => feeds.value.reduce((sum, feed) => sum + Number(feed.unread_count || 0), 0))
const currentTopics = computed(() => {
  const group = currentGroup.value
  if (!group || group.feeds.length < 2) return []
  return group.feeds.map(feed => ({
    id: feed.id,
    label: groupLabel(group, feed),
    count: Number(feed.total_count || 0),
    error: feed.last_status === 'error' ? (feed.last_error || t('Fetch failed', '抓取失败')) : '',
    off: !feed.enabled,
  }))
})
const railInfo = computed(() => {
  if (selectedFeed.value) return { description: selectedFeed.value.description, license: selectedFeed.value.license }
  const group = currentGroup.value
  if (!group) return null
  if (group.feeds.length === 1) return { description: group.feeds[0].description, license: group.feeds[0].license }
  const labels = group.feeds.map(feed => groupLabel(group, feed))
  return {
    description: t(`${group.feeds.length} topic channels: ${labels.join(', ')}`, `${group.feeds.length} 个主题频道：${labels.join('、')}`),
    license: group.feeds[0]?.license || '',
  }
})
const listHeading = computed(() => {
  if (selectedFeed.value) return selectedFeed.value.title
  if (currentGroup.value) return currentGroup.value.title
  if (stateFilter.value === 'saved') return t('Saved articles', '收藏的文章')
  if (stateFilter.value === 'unread') return t('Unread articles', '未读文章')
  if (sortMode.value === 'exam') return t('Exam-word picks', '考纲词优先')
  return t('Latest articles', '最新文章')
})

function showNotice(message: string, duration = 3600) {
  notice.value = message
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => {
    noticeTimer = undefined
    notice.value = ''
  }, duration)
}

function feedNeedRefresh(feed: Feed) {
  if (!feed.enabled) return false
  if (!feed.last_fetched_at) return true
  const at = Date.parse(feed.last_fetched_at)
  return !Number.isFinite(at) || Date.now() - at > 3 * 60 * 60 * 1000
}

function reconcileSelection() {
  if (selectedGroupKey.value && !sourceGroups.value.some(group => group.key === selectedGroupKey.value)) {
    selectedGroupKey.value = null
    selectedFeedId.value = null
    return
  }
  if (selectedFeedId.value !== null) {
    const feed = feeds.value.find(entry => entry.id === selectedFeedId.value)
    if (!feed) selectedFeedId.value = null
    else selectedGroupKey.value = groupKeyForFeed(feed)
  }
}

async function loadFeeds() {
  const result: any = await get('/reading/feeds')
  if (disposed) return
  feeds.value = result.feeds || []
  reconcileSelection()
}

function articleUrl(limit = PAGE_SIZE, offset = 0) {
  const params = new URLSearchParams({ state: stateFilter.value, sort: sortMode.value, limit: String(limit), offset: String(offset) })
  if (selectedFeedId.value !== null) params.set('feed_id', String(selectedFeedId.value))
  else if (currentGroup.value) params.set('feed_ids', currentGroup.value.feedIds.join(','))
  if (search.value.trim()) params.set('search', search.value.trim())
  return `/reading/articles?${params.toString()}`
}

async function loadArticles(reset = true) {
  const token = ++listToken
  if (reset) loadingArticles.value = true
  try {
    const offset = reset ? 0 : articles.value.length
    const result: any = await get(articleUrl(PAGE_SIZE, offset))
    if (disposed || token !== listToken) return
    counts.value = { ...counts.value, ...(result.counts || {}) }
    total.value = Number(result.total || 0)
    articles.value = reset ? (result.items || []) : [...articles.value, ...(result.items || [])]
    error.value = ''
  } catch (cause) {
    if (!disposed && token === listToken) {
      error.value = apiErrorText(cause, t('Could not load articles.', '无法加载文章列表。'))
    }
  } finally {
    if (!disposed && token === listToken) loadingArticles.value = false
  }
}

async function refreshAll(auto = false, feedId?: number) {
  if (refreshing.value) return
  refreshing.value = true
  if (!auto) error.value = ''
  try {
    const result: any = await post('/reading/feeds/refresh', { feed_id: feedId ?? null })
    if (disposed) return
    refreshErrors.value = result.errors || []
    if (Array.isArray(result.feeds)) feeds.value = result.feeds
    else await loadFeeds()
    await loadArticles(true)
    if (!auto && result.new_articles > 0) {
      showNotice(t(`Added ${result.new_articles} new article${result.new_articles === 1 ? '' : 's'}.`, `新增 ${result.new_articles} 篇文章。`))
    } else if (!auto && result.refreshed > 0) {
      showNotice(t('Feeds are up to date.', '订阅已是最新。'))
    }
  } catch (cause) {
    if (!disposed) error.value = apiErrorText(cause, t('Could not refresh feeds.', '刷新订阅失败。'))
  } finally {
    if (!disposed) refreshing.value = false
  }
}

async function initialize() {
  loadingFeeds.value = true
  error.value = ''
  try {
    await loadFeeds()
    await loadArticles(true)
    if (!autoRefreshStarted && feeds.value.some(feedNeedRefresh)) {
      autoRefreshStarted = true
      void refreshAll(true)
    }
    const deepArticleId = Number(route.query.article)
    if (Number.isInteger(deepArticleId) && deepArticleId > 0) {
      void openArticle({ id: deepArticleId } as ArticleSummary)
    }
  } catch (cause) {
    if (!disposed) error.value = apiErrorText(cause, t('Could not load the reading library.', '无法加载阅读模块。'))
  } finally {
    if (!disposed) loadingFeeds.value = false
  }
}

function chooseAll() {
  if (selectedGroupKey.value === null && selectedFeedId.value === null) return
  selectedGroupKey.value = null
  selectedFeedId.value = null
  closeReader()
  void loadArticles(true)
}

function chooseGroup(groupKey: string) {
  if (selectedGroupKey.value === groupKey && selectedFeedId.value === null) return
  selectedGroupKey.value = groupKey
  selectedFeedId.value = null
  closeReader()
  void loadArticles(true)
}

function chooseTopic(feedId: number) {
  const feed = feeds.value.find(entry => entry.id === feedId)
  if (!feed) return
  const groupKey = groupKeyForFeed(feed)
  if (selectedGroupKey.value === groupKey && selectedFeedId.value === feedId) return
  selectedGroupKey.value = groupKey
  selectedFeedId.value = feedId
  closeReader()
  void loadArticles(true)
}

function changeState(state: ListState) {
  if (stateFilter.value === state) return
  stateFilter.value = state
  void loadArticles(true)
}

function setSort(mode: 'latest' | 'exam') {
  if (sortMode.value === mode) return
  sortMode.value = mode
  try { localStorage.setItem('reading-sort', mode) } catch { /* storage is optional */ }
  void loadArticles(true)
}

watch(search, () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => { void loadArticles(true) }, 280)
})

function relativeDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const diff = Date.now() - date.getTime()
  const minutes = Math.max(0, Math.round(diff / 60000))
  if (minutes < 1) return t('Just now', '刚刚')
  if (minutes < 60) return t(`${minutes}m ago`, `${minutes} 分钟前`)
  const hours = Math.round(minutes / 60)
  if (hours < 24) return t(`${hours}h ago`, `${hours} 小时前`)
  const days = Math.round(hours / 24)
  if (days < 7) return t(`${days}d ago`, `${days} 天前`)
  return new Intl.DateTimeFormat(uiLanguage.value === 'en' ? 'en-US' : 'zh-CN', { year: 'numeric', month: 'short', day: 'numeric' }).format(date)
}

function fullDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat(uiLanguage.value === 'en' ? 'en-US' : 'zh-CN', { year: 'numeric', month: 'long', day: 'numeric' }).format(date)
}

function readingTime(minutes: number) {
  if (!minutes) return ''
  return t(`${minutes} min read`, `约 ${minutes} 分钟`)
}

function patchListArticle(articleId: number, changes: Partial<ArticleSummary>) {
  const item = articles.value.find(entry => entry.id === articleId)
  if (item) Object.assign(item, changes)
}

async function toggleSaved(article: ArticleSummary) {
  const target = !article.is_saved
  try {
    await patch(`/reading/articles/${article.id}`, { is_saved: target })
    if (disposed) return
    patchListArticle(article.id, { is_saved: target })
    if (selectedArticle.value?.id === article.id) selectedArticle.value.is_saved = target
    const feed = feeds.value.find(entry => entry.id === article.feed_id)
    if (feed) feed.saved_count = Math.max(0, feed.saved_count + (target ? 1 : -1))
    if (stateFilter.value === 'saved') {
      await loadArticles(true)
    } else {
      counts.value.saved = Math.max(0, counts.value.saved + (target ? 1 : -1))
    }
    showNotice(target ? t('Saved for later.', '已收藏。') : t('Removed from saved.', '已取消收藏。'), 2200)
  } catch (cause) {
    error.value = apiErrorText(cause, t('Could not update this article.', '无法更新文章状态。'))
  }
}

async function openArticle(article: ArticleSummary) {
  closeLookup()
  readerOpen.value = true
  readerArticleId.value = article.id
  selectedArticle.value = null
  articleError.value = ''
  loadingArticle.value = true
  try {
    const detail: any = await get(`/reading/articles/${article.id}`)
    if (disposed || readerArticleId.value !== article.id) return
    selectedArticle.value = detail
    if (!detail.is_read) {
      try {
        await patch(`/reading/articles/${article.id}`, { is_read: true })
        if (disposed) return
        detail.is_read = true
        patchListArticle(article.id, { is_read: true })
        counts.value.unread = Math.max(0, counts.value.unread - 1)
        const feed = feeds.value.find(entry => entry.id === detail.feed_id)
        if (feed) feed.unread_count = Math.max(0, feed.unread_count - 1)
        if (stateFilter.value === 'unread') void loadArticles(true)
      } catch { /* reading the article still works if the read marker fails */ }
    }
  } catch (cause) {
    if (!disposed && readerArticleId.value === article.id) {
      articleError.value = apiErrorText(cause, t('Could not load this article.', '无法加载这篇文章。'))
    }
  } finally {
    if (!disposed && readerArticleId.value === article.id) loadingArticle.value = false
  }
}

function retryArticle() {
  const article = articles.value.find(entry => entry.id === readerArticleId.value)
  if (article) void openArticle(article)
  else if (readerArticleId.value) {
    const placeholder = { id: readerArticleId.value, feed_id: 0 } as ArticleSummary
    void openArticle(placeholder)
  }
}

function closeReader() {
  closeLookup()
  readerOpen.value = false
  selectedArticle.value = null
  articleError.value = ''
  readerArticleId.value = 0
}

async function toggleReadFromReader() {
  const article = selectedArticle.value
  if (!article) return
  const target = !article.is_read
  try {
    await patch(`/reading/articles/${article.id}`, { is_read: target })
    if (disposed) return
    article.is_read = target
    patchListArticle(article.id, { is_read: target })
    counts.value.unread = Math.max(0, counts.value.unread + (target ? -1 : 1))
    const feed = feeds.value.find(entry => entry.id === article.feed_id)
    if (feed) feed.unread_count = Math.max(0, feed.unread_count + (target ? -1 : 1))
    if (stateFilter.value === 'unread' || stateFilter.value === 'all') void loadArticles(true)
  } catch (cause) {
    error.value = apiErrorText(cause, t('Could not update this article.', '无法更新文章状态。'))
  }
}

/* ---- Sources dialog ------------------------------------------------------ */
function openSources() {
  addError.value = ''
  modalNotice.value = ''
  showSources.value = true
}

function closeSources() {
  if (sourceBusy.value) return
  showSources.value = false
}

async function addSource() {
  const url = addUrl.value.trim()
  if (!url || sourceBusy.value) return
  sourceBusy.value = 'add'
  addError.value = ''
  modalNotice.value = ''
  try {
    const result: any = await post('/reading/feeds', { url, title: addTitle.value.trim() })
    if (disposed) return
    addUrl.value = ''
    addTitle.value = ''
    showSources.value = false
    const addedId = Number(result.feed?.id || 0)
    await loadFeeds()
    const addedFeed = feeds.value.find(feed => feed.id === addedId)
    if (addedFeed) {
      selectedGroupKey.value = groupKeyForFeed(addedFeed)
      selectedFeedId.value = null
    }
    stateFilter.value = 'all'
    await loadArticles(true)
    const n = Number(result.new_articles || 0)
    showNotice(n > 0
      ? t(`Added ${result.feed?.title || 'feed'} · ${n} new article${n === 1 ? '' : 's'}.`, `已订阅《${result.feed?.title || '新来源'}》，获取 ${n} 篇文章。`)
      : t(`Added ${result.feed?.title || 'feed'}.`, `已订阅《${result.feed?.title || '新来源'}》。`))
  } catch (cause) {
    if (!disposed) addError.value = apiErrorText(cause, t('Could not add this feed.', '无法添加该订阅源。'))
  } finally {
    if (!disposed) sourceBusy.value = ''
  }
}

async function importOpml(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || sourceBusy.value) return
  if (file.size > 2 * 1024 * 1024) {
    addError.value = t('The OPML file is too large (maximum 2 MB).', 'OPML 文件过大（最多 2 MB）。')
    return
  }
  sourceBusy.value = 'opml'
  addError.value = ''
  try {
    const text = await file.text()
    const result: any = await post('/reading/opml', { opml: text })
    if (disposed) return
    modalNotice.value = t(`Imported ${result.imported} feed${result.imported === 1 ? '' : 's'} (${result.skipped} skipped).`, `已导入 ${result.imported} 个订阅源（跳过 ${result.skipped} 个）。`)
    addError.value = ''
    await loadFeeds()
    await loadArticles(true)
    showSources.value = false
    showNotice(modalNotice.value)
    if (result.imported > 0) void refreshAll(true)
  } catch (cause) {
    if (!disposed) addError.value = apiErrorText(cause, t('Could not import this OPML file.', '无法导入该 OPML 文件。'))
  } finally {
    if (!disposed) sourceBusy.value = ''
  }
}

async function toggleFeedEnabled(feed: Feed) {
  if (sourceBusy.value) return
  sourceBusy.value = `toggle-${feed.id}`
  addError.value = ''
  try {
    const updated: any = await patch(`/reading/feeds/${feed.id}`, { enabled: !feed.enabled })
    if (disposed) return
    feed.enabled = Boolean(updated.enabled)
  } catch (cause) {
    if (!disposed) addError.value = apiErrorText(cause, t('Could not update this feed.', '无法更新该订阅源。'))
  } finally {
    if (!disposed) sourceBusy.value = ''
  }
}

async function deleteFeed(feed: Feed) {
  if (sourceBusy.value) return
  const confirmed = await confirmDialog({
    title: t('Delete this feed?', '删除这个订阅源？'),
    message: t(`“${feed.title}” and its downloaded articles (including saved ones) will be removed from this device.`, `将删除“${feed.title}”以及已下载的全部文章（包括已收藏的文章）。`),
    confirmLabel: t('Delete feed', '删除订阅源'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  sourceBusy.value = `delete-${feed.id}`
  addError.value = ''
  try {
    await del(`/reading/feeds/${feed.id}`)
    if (disposed) return
    if (selectedFeedId.value === feed.id) selectedFeedId.value = null
    if (selectedArticle.value?.feed_id === feed.id) closeReader()
    await loadFeeds()
    await loadArticles(true)
    modalNotice.value = t(`Removed ${feed.title}.`, `已删除《${feed.title}》。`)
  } catch (cause) {
    if (!disposed) addError.value = apiErrorText(cause, t('Could not delete this feed.', '无法删除该订阅源。'))
  } finally {
    if (!disposed) sourceBusy.value = ''
  }
}

/* ---- Dictionary lookup popup -------------------------------------------- */
function closeLookup() {
  lookupToken++
  lookup.visible = false
  lookup.loading = false
  lookup.adding = false
  lookup.added = false
  lookup.error = ''
  lookup.result = null
  lookup.term = ''
}

async function handleArticleSelection() {
  const selection = window.getSelection()
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) return
  const term = selection.toString().trim().replace(/\s+/g, ' ')
  if (!term || term.length > 64 || !/^[A-Za-z][A-Za-z'’\-]*(?:\s+[A-Za-z][A-Za-z'’\-]*){0,4}$/.test(term)) return
  const range = selection.getRangeAt(0)
  const body = document.querySelector('.reading-article-body')
  if (!body || !body.contains(range.commonAncestorContainer)) return
  const rect = range.getBoundingClientRect()
  if (!rect || (rect.width === 0 && rect.height === 0)) return
  const x = Math.min(Math.max(12, rect.left + rect.width / 2 - 144), Math.max(12, window.innerWidth - 306))
  let y = rect.bottom + 10
  if (y > window.innerHeight - 270) y = Math.max(12, rect.top - 280)
  const token = ++lookupToken
  lookup.visible = true
  lookup.x = x
  lookup.y = y
  lookup.term = term
  lookup.result = null
  lookup.loading = true
  lookup.adding = false
  lookup.added = false
  lookup.error = ''
  try {
    const result: any = await get(`/dictionary/lookup?q=${encodeURIComponent(term)}`)
    if (disposed || token !== lookupToken) return
    lookup.result = result
  } catch (cause) {
    if (!disposed && token === lookupToken) {
      lookup.error = apiErrorText(cause, t('Could not look up this word.', '无法查询这个单词。'))
    }
  } finally {
    if (!disposed && token === lookupToken) lookup.loading = false
  }
}

async function addLookupWord() {
  if (lookup.adding || lookup.added || lookup.loading || !lookup.term) return
  lookup.adding = true
  lookup.error = ''
  const found = Boolean(lookup.result?.found && lookup.result?.entry)
  try {
    if (found) {
      await post('/vocabulary/from-dictionary', { term: lookup.term, source_kind: 'fragment' })
      lookup.added = true
      showNotice(t('Added to vocabulary — it will join your daily review.', '已加入单词本，将进入复习。'))
    } else {
      const result: any = await post('/vocabulary', { term: lookup.term, source_kind: 'fragment' })
      try {
        await post('/vocabulary/translation-runs', { entry_ids: [result.entry_id], trigger: 'manual' })
      } catch { /* translation can be retried later from the vocabulary page */ }
      lookup.added = true
      showNotice(t('Added to vocabulary — AI will fill in the meaning.', '已加入单词本，AI 会在后台补全释义。'))
    }
  } catch (cause) {
    lookup.error = apiErrorText(cause, t('Could not add this word to your vocabulary.', '无法加入单词本。'))
  } finally {
    lookup.adding = false
  }
}

function documentMouseDown(event: MouseEvent) {
  if (!lookup.visible) return
  const target = event.target as HTMLElement | null
  if (target?.closest('.reading-lookup-menu')) return
  closeLookup()
}

function documentKeyDown(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  if (lookup.visible) {
    closeLookup()
    return
  }
  if (showSources.value) closeSources()
}

onMounted(() => {
  document.addEventListener('mousedown', documentMouseDown)
  document.addEventListener('keydown', documentKeyDown)
  window.addEventListener('scroll', closeLookup, true)
  void initialize()
})

onBeforeUnmount(() => {
  disposed = true
  listToken++
  lookupToken++
  if (noticeTimer) clearTimeout(noticeTimer)
  if (searchTimer) clearTimeout(searchTimer)
  document.removeEventListener('mousedown', documentMouseDown)
  document.removeEventListener('keydown', documentKeyDown)
  window.removeEventListener('scroll', closeLookup, true)
})
</script>

<template>
  <div class="page reading-page">
    <header class="page-head reading-head">
      <div>
        <h1>{{ t('Reading', '外刊阅读') }}</h1>
        <p>{{ t('Politics, economy, education, culture and more — sorted by exam-word overlap. Select any word for offline lookup and vocabulary capture.', '政治、经济、教育、文化等常考主题外刊，可按考纲词覆盖优先排序；选中单词即可离线查词并加入单词本。') }}</p>
      </div>
      <div class="reading-head-actions">
        <button class="button secondary" type="button" :disabled="refreshing" @click="refreshAll(false)">
          <LoaderCircle v-if="refreshing" class="spin" :size="16" /><RefreshCw v-else :size="16" />
          {{ refreshing ? t('Updating…', '更新中…') : t('Refresh feeds', '刷新订阅') }}
        </button>
        <button class="button" type="button" @click="openSources"><Rss :size="16" />{{ t('Sources', '订阅源') }}<span v-if="sourceGroups.length" class="reading-count-badge">{{ sourceGroups.length }}</span></button>
      </div>
    </header>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="refreshErrors.length" class="reading-refresh-warning card" role="status">
      <AlertCircle :size="16" aria-hidden="true" />
      <div>
        <strong>{{ t('Some feeds could not be updated', '部分订阅源更新失败') }}</strong>
        <ul><li v-for="item in refreshErrors" :key="item.feed_id"><b>{{ item.title }}</b> — {{ item.error }}</li></ul>
      </div>
    </div>
    <div v-if="notice" class="card reading-notice" role="status"><CheckCircle2 :size="16" aria-hidden="true" />{{ notice }}</div>

    <div class="reading-layout">
      <aside class="reading-rail card" :aria-label="t('Reading sources', '订阅来源')">
        <button class="reading-rail-item reading-rail-all" :class="{ active: selectedGroupKey === null }" type="button" @click="chooseAll()">
          <span class="reading-rail-icon" aria-hidden="true"><Newspaper :size="17" /></span>
          <span class="reading-rail-name">{{ t('All sources', '全部来源') }}</span>
          <span v-if="allUnread" class="reading-rail-count">{{ allUnread > 99 ? '99+' : allUnread }}</span>
        </button>
        <div class="reading-rail-heading">{{ t('Sources', '订阅来源') }}</div>
        <nav class="reading-rail-list" :aria-label="t('Filter by source', '按来源筛选')">
          <button
            v-for="group in sourceGroups" :key="group.key" class="reading-rail-item" :class="{ active: currentGroup?.key === group.key, off: group.offline }"
            type="button" :title="group.errorText || group.feeds.map(feed => feed.title).join(' · ')" @click="chooseGroup(group.key)"
          >
            <span class="reading-rail-dot" aria-hidden="true"></span>
            <span class="reading-rail-name">{{ group.title }}<span v-if="group.errorText" class="reading-rail-alert" :title="group.errorText">!</span></span>
            <span v-if="group.unread" class="reading-rail-count">{{ group.unread > 99 ? '99+' : group.unread }}</span>
          </button>
          <p v-if="!sourceGroups.length && !loadingFeeds" class="reading-rail-empty">{{ t('No sources yet.', '还没有订阅源。') }}</p>
        </nav>
        <div class="reading-rail-foot">
          <p v-if="railInfo?.description">{{ railInfo.description }}<small v-if="railInfo.license">{{ railInfo.license }}</small></p>
          <button class="button ghost compact" type="button" @click="openSources"><Settings2 :size="15" />{{ t('Manage sources', '管理订阅源') }}</button>
        </div>
      </aside>

      <section class="reading-main" :aria-label="readerOpen ? t('Article reader', '文章阅读') : t('Article list', '文章列表')">
        <div v-if="readerOpen" class="reading-reader card">
          <div class="reading-reader-bar">
            <button class="button ghost compact" type="button" @click="closeReader"><ArrowLeft :size="16" />{{ t('Back to list', '返回列表') }}</button>
            <div v-if="selectedArticle" class="reading-reader-actions">
              <button class="button ghost compact" type="button" @click="toggleReadFromReader"><Check :size="15" />{{ selectedArticle.is_read ? t('Mark unread', '标为未读') : t('Mark read', '标为已读') }}</button>
              <button class="button secondary compact" type="button" :aria-pressed="selectedArticle.is_saved" @click="toggleSaved(selectedArticle)">
                <BookmarkCheck v-if="selectedArticle.is_saved" :size="15" /><Bookmark v-else :size="15" />{{ selectedArticle.is_saved ? t('Saved', '已收藏') : t('Save', '收藏') }}
              </button>
              <a v-if="selectedArticle.link" class="button secondary compact" :href="selectedArticle.link" target="_blank" rel="noopener noreferrer"><ExternalLink :size="15" />{{ t('Original', '原文') }}</a>
            </div>
          </div>
          <div v-if="loadingArticle" class="reading-reader-state" role="status" aria-busy="true">
            <LoaderCircle class="spin" :size="22" /><p>{{ t('Loading article…', '正在加载文章…') }}</p>
          </div>
          <div v-else-if="articleError" class="reading-reader-state" role="alert">
            <AlertCircle :size="24" /><p>{{ articleError }}</p>
            <div class="reading-state-actions">
              <button class="button secondary compact" type="button" @click="retryArticle">{{ t('Retry', '重试') }}</button>
              <button class="button ghost compact" type="button" @click="closeReader">{{ t('Back to list', '返回列表') }}</button>
            </div>
          </div>
          <article v-else-if="selectedArticle" class="reading-article">
            <header class="reading-article-head">
              <p class="reading-article-kicker">{{ selectedArticle.feed_title }}<template v-if="selectedArticle.author"> · {{ selectedArticle.author }}</template></p>
              <h1>{{ selectedArticle.title }}</h1>
              <p class="reading-article-meta">
                <time :datetime="selectedArticle.published_at">{{ fullDate(selectedArticle.published_at) }}</time>
                <template v-if="selectedArticle.reading_minutes"><span> · {{ readingTime(selectedArticle.reading_minutes) }}</span></template>
                <template v-if="selectedArticle.word_count"><span> · {{ selectedArticle.word_count }} {{ t('words', '词') }}</span></template>
              </p>
            </header>
            <div class="reading-article-body" @mouseup="handleArticleSelection" v-html="selectedArticle.content_html"></div>
            <footer class="reading-article-foot">
              <p v-if="selectedArticle.feed_description || selectedArticle.feed_license">
                {{ selectedArticle.feed_description }}<template v-if="selectedArticle.feed_license"> · {{ t('License', '许可') }}: {{ selectedArticle.feed_license }}</template>
              </p>
              <p>{{ t('Tip: select any English word or phrase to look it up offline and add it to your vocabulary.', '提示：选中任意英文单词或短语，可查离线词典并加入单词本。') }}</p>
              <a v-if="selectedArticle.link" :href="selectedArticle.link" target="_blank" rel="noopener noreferrer">{{ t('Read on the original site', '前往原文阅读') }} <ExternalLink :size="14" /></a>
            </footer>
          </article>
        </div>

        <template v-else>
          <div class="reading-toolbar">
            <div class="reading-tabs" role="tablist" :aria-label="t('Article filters', '文章筛选')">
              <button
                v-for="tab in tabs" :key="tab.key" class="reading-tab" :class="{ active: stateFilter === tab.key }" type="button"
                role="tab" :aria-selected="stateFilter === tab.key" @click="changeState(tab.key)"
              >{{ tab.label }} <span>{{ tab.count }}</span></button>
            </div>
            <label class="reading-search">
              <span class="sr-only">{{ t('Search articles', '搜索文章') }}</span>
              <Search :size="15" aria-hidden="true" />
              <input v-model="search" type="search" :placeholder="t('Search titles or summaries…', '搜索标题或摘要…')" autocomplete="off" />
            </label>
          </div>
          <div class="reading-list-head">
            <h2>{{ listHeading }}</h2>
            <div class="reading-list-tools">
              <span v-if="total">{{ t(`${total} article${total === 1 ? '' : 's'}`, `${total} 篇文章`) }}</span>
              <div class="reading-sort" role="group" :aria-label="t('Sort articles', '文章排序')">
                <button type="button" :class="{ active: sortMode === 'latest' }" :aria-pressed="sortMode === 'latest'" @click="setSort('latest')">{{ t('Latest', '最新') }}</button>
                <button type="button" :class="{ active: sortMode === 'exam' }" :aria-pressed="sortMode === 'exam'" :title="t('Prioritise articles with more postgraduate exam vocabulary', '优先显示考纲词更多的文章')" @click="setSort('exam')">{{ t('Exam words', '考纲词优先') }}</button>
              </div>
            </div>
          </div>
          <div v-if="currentTopics.length" class="reading-topics" role="group" :aria-label="t('Topics in this source', '该来源的主题频道')">
            <button type="button" class="reading-topic" :class="{ active: selectedFeedId === null && currentGroup?.key === selectedGroupKey }" :aria-pressed="selectedFeedId === null" @click="selectedGroupKey && chooseGroup(selectedGroupKey)">
              {{ t('All topics', '全部主题') }}<span v-if="currentGroup?.total">{{ currentGroup.total }}</span>
            </button>
            <button
              v-for="topic in currentTopics" :key="topic.id" type="button" class="reading-topic"
              :class="{ active: selectedFeedId === topic.id, off: topic.off }" :aria-pressed="selectedFeedId === topic.id"
              :title="topic.error || undefined" @click="chooseTopic(topic.id)"
            >
              {{ topic.label }}<span v-if="topic.count">{{ topic.count }}</span><span v-if="topic.error" class="reading-rail-alert" aria-hidden="true">!</span>
            </button>
          </div>

          <div v-if="loadingArticles && !articles.length" class="reading-empty card" role="status" aria-busy="true">
            <LoaderCircle class="spin reading-empty-icon" :size="24" />
            <strong>{{ refreshing ? t('Fetching the latest articles…', '正在获取最新文章…') : t('Loading articles…', '正在加载文章…') }}</strong>
            <p>{{ t('Depending on the network, the first refresh may take a few seconds.', '首次刷新取决于网络情况，通常只需几秒。') }}</p>
          </div>
          <div v-else-if="!articles.length" class="reading-empty card">
            <span class="reading-empty-icon" aria-hidden="true"><Rss :size="24" /></span>
            <template v-if="refreshing">
              <strong>{{ t('Fetching the latest articles…', '正在获取最新文章…') }}</strong>
              <p>{{ t('Free open sources usually finish in a few seconds.', '开放来源通常几秒内完成。') }}</p>
            </template>
            <template v-else-if="search.trim()">
              <strong>{{ t('No articles match your search.', '没有匹配的文章。') }}</strong>
              <p>{{ t('Try fewer words or clear the search box.', '尝试减少关键词或清空搜索。') }}</p>
              <button class="button secondary compact" type="button" @click="search = ''">{{ t('Clear search', '清空搜索') }}</button>
            </template>
            <template v-else-if="stateFilter === 'saved'">
              <strong>{{ t('Nothing saved yet.', '还没有收藏的文章。') }}</strong>
              <p>{{ t('Use the bookmark button on any article to keep it here for later.', '阅读时点击书签按钮即可把文章收藏到这里。') }}</p>
              <button class="button secondary compact" type="button" @click="changeState('all')">{{ t('Browse all articles', '浏览全部文章') }}</button>
            </template>
            <template v-else-if="stateFilter === 'unread' && counts.all > 0">
              <strong>{{ t('You’re all caught up.', '未读文章已经读完。') }}</strong>
              <p>{{ t('Switch to All to reread saved or finished articles.', '切换到“全部”可以重读收藏或已读文章。') }}</p>
              <button class="button secondary compact" type="button" @click="changeState('all')">{{ t('Browse all articles', '浏览全部文章') }}</button>
            </template>
            <template v-else>
              <strong>{{ t('No articles yet.', '还没有文章。') }}</strong>
              <p>{{ t('Refresh your feeds to download the latest stories, or add your own RSS source.', '刷新订阅获取最新文章，或添加自己的 RSS 来源。') }}</p>
              <div class="reading-state-actions">
                <button class="button" type="button" :disabled="refreshing" @click="refreshAll(false)"><RefreshCw :size="15" />{{ refreshing ? t('Updating…', '更新中…') : t('Refresh feeds', '刷新订阅') }}</button>
                <button class="button secondary" type="button" @click="openSources"><Plus :size="15" />{{ t('Add a source', '添加订阅源') }}</button>
              </div>
            </template>
          </div>

          <div v-else class="reading-list">
            <article v-for="article in articles" :key="article.id" class="reading-item card" :class="{ read: article.is_read }">
              <button class="reading-item-main" type="button" @click="openArticle(article)">
                <span class="reading-item-meta">
                  <span class="reading-source">{{ article.feed_title }}</span>
                  <span v-if="article.published_at" class="reading-sep" aria-hidden="true">·</span>
                  <time v-if="article.published_at" :datetime="article.published_at">{{ relativeDate(article.published_at) }}</time>
                  <template v-if="article.reading_minutes"><span class="reading-sep" aria-hidden="true">·</span><span>{{ readingTime(article.reading_minutes) }}</span></template>
                  <template v-if="article.exam_words > 0"><span class="reading-sep" aria-hidden="true">·</span><span class="reading-exam-badge" :title="t(`${article.exam_words} postgraduate wordbook words · ${article.exam_coverage}% of distinct words`, `包含 ${article.exam_words} 个考研大纲词 · 覆盖全文不同词的 ${article.exam_coverage}%`)">{{ t('Exam words', '考纲词') }} {{ article.exam_words }}</span></template>
                  <span v-if="!article.is_read" class="reading-unread-dot" :aria-label="t('Unread', '未读')"></span>
                </span>
                <strong class="reading-item-title">{{ article.title }}</strong>
                <p v-if="article.summary" class="reading-item-summary">{{ article.summary }}</p>
              </button>
              <button
                class="reading-save-button" :class="{ saved: article.is_saved }" type="button"
                :aria-label="article.is_saved ? t('Remove from saved', '取消收藏') : t('Save for later', '收藏文章')" :aria-pressed="article.is_saved"
                @click.stop="toggleSaved(article)"
              ><BookmarkCheck v-if="article.is_saved" :size="18" /><Bookmark v-else :size="18" /></button>
            </article>
            <div v-if="articles.length < total" class="reading-more">
              <button class="button secondary compact" type="button" :disabled="loadingArticles" @click="loadArticles(false)">
                {{ loadingArticles ? t('Loading…', '加载中…') : t('Load more', '加载更多') }}
              </button>
            </div>
          </div>
        </template>
      </section>
    </div>

    <!-- Dictionary lookup popup when selecting text inside an article. -->
    <div
      v-if="lookup.visible" class="reading-lookup-menu" :style="{ left: `${lookup.x}px`, top: `${lookup.y}px` }"
      role="dialog" :aria-label="t(`Look up ${lookup.term}`, `查询 ${lookup.term}`)" @mousedown.stop @mouseup.stop
    >
      <div class="reading-lookup-head">
        <strong>{{ lookup.result?.entry?.word || lookup.term }}</strong>
        <span v-if="lookup.result?.entry?.phonetic">{{ formatPhonetic(lookup.result.entry.phonetic) }}</span>
      </div>
      <p v-if="lookup.loading" class="reading-lookup-hint">{{ t('Looking up the offline dictionary…', '正在查询离线词典…') }}</p>
      <template v-else-if="lookup.result?.found && lookup.result.entry">
        <p v-if="lookup.result.resolved_from && lookup.result.match !== 'exact'" class="reading-lookup-hint">{{ lookup.result.resolved_from }} → {{ lookup.result.entry.word }}</p>
        <p v-if="lookup.result.entry.summary" class="reading-lookup-meaning">{{ lookup.result.entry.summary }}</p>
        <div v-if="lookup.result.entry.tag_labels?.length" class="reading-lookup-tags">
          <span v-for="tag in lookup.result.entry.tag_labels.slice(0, 4)" :key="tag.code">{{ uiLanguage === 'en' ? tag.en : tag.zh }}</span>
        </div>
      </template>
      <p v-else-if="!lookup.error" class="reading-lookup-hint">{{ t('Not in the offline dictionary. AI can translate it when you add it.', '离线词典未收录，加入单词本后可由 AI 翻译。') }}</p>
      <p v-if="lookup.error" class="reading-lookup-error" role="alert">{{ lookup.error }}</p>
      <div class="reading-lookup-actions">
        <span v-if="lookup.added" class="reading-lookup-done"><Check :size="14" />{{ t('Added to vocabulary', '已加入单词本') }}</span>
        <span v-else-if="lookup.result?.existing" class="reading-lookup-existing"><Check :size="14" />{{ t('Already in vocabulary', '已在单词本') }}</span>
        <button v-else class="button reading-lookup-add" type="button" :disabled="lookup.loading || lookup.adding" @click="addLookupWord">
          <LoaderCircle v-if="lookup.adding" class="spin" :size="14" /><Plus v-else :size="14" />
          {{ lookup.adding ? t('Saving…', '保存中…') : lookup.result?.found ? t('Add to vocabulary', '加入单词本') : t('Add with AI translation', '加入单词本并由 AI 翻译') }}
        </button>
        <button class="button ghost compact" type="button" @click="closeLookup">{{ t('Close', '关闭') }}</button>
      </div>
    </div>

    <!-- Sources manager dialog -->
    <div v-if="showSources" class="reading-modal-overlay" role="dialog" aria-modal="true" :aria-label="t('Reading sources', '订阅源管理')" @click.self="closeSources">
      <section class="reading-modal card">
        <header class="reading-modal-head">
          <div><h2>{{ t('Reading sources', '订阅源管理') }}</h2><p>{{ t('Built-in open feeds and your own RSS subscriptions. Articles are stored on this device only.', '内置开放订阅源与你自己的 RSS 订阅；文章仅保存在本机。') }}</p></div>
          <button class="button ghost compact" type="button" :aria-label="t('Close', '关闭')" @click="closeSources"><X :size="18" /></button>
        </header>
        <div class="reading-modal-body">
          <section class="reading-modal-section">
            <h3>{{ t('Add a feed', '添加 RSS 订阅') }}</h3>
            <form class="reading-add-form" @submit.prevent="addSource">
              <label class="field">
                <span>{{ t('Feed URL', 'RSS 地址') }}</span>
                <input v-model="addUrl" type="url" maxlength="2048" placeholder="https://example.com/feed.xml" autocomplete="off" spellcheck="false" />
              </label>
              <label class="field">
                <span>{{ t('Name (optional)', '名称（可选）') }}</span>
                <input v-model="addTitle" type="text" maxlength="200" :placeholder="t('Shown in your source list', '显示在来源列表中')" autocomplete="off" />
              </label>
              <button class="button" type="submit" :disabled="sourceBusy === 'add' || !addUrl.trim()">
                <LoaderCircle v-if="sourceBusy === 'add'" class="spin" :size="15" /><Plus v-else :size="15" />{{ sourceBusy === 'add' ? t('Fetching…', '正在抓取…') : t('Add feed', '添加订阅') }}
              </button>
            </form>
            <div class="reading-opml-row">
              <div><strong>{{ t('Import OPML', '导入 OPML') }}</strong><small>{{ t('Move subscriptions from another RSS reader. Imported feeds are fetched when you refresh.', '从其他 RSS 阅读器迁移订阅；导入后的订阅源会在刷新时抓取文章。') }}</small></div>
              <input ref="opmlInput" class="sr-only" type="file" accept=".opml,.xml,text/xml,application/xml" @change="importOpml" />
              <button class="button secondary compact" type="button" :disabled="Boolean(sourceBusy)" @click="opmlInput?.click()"><Upload :size="15" />{{ sourceBusy === 'opml' ? t('Importing…', '导入中…') : t('Choose OPML file', '选择 OPML 文件') }}</button>
            </div>
            <p v-if="addError" class="reading-modal-error" role="alert">{{ addError }}</p>
            <p v-if="modalNotice" class="reading-modal-notice" role="status">{{ modalNotice }}</p>
          </section>
          <section class="reading-modal-section">
            <h3>{{ t('Your feeds', '我的订阅') }} <span>{{ feeds.length }}</span></h3>
            <p class="reading-source-hint">{{ t('Topic channels from the same publisher are grouped as one source in the left rail. Each feed is still fetched, paused or removed on its own here.', '同一站点的多个主题频道会在左侧栏聚合为一个来源；每个订阅仍在这里单独抓取、暂停或删除。') }}</p>
            <ul class="reading-source-list">
              <li v-for="feed in feeds" :key="feed.id" class="reading-source-row" :class="{ off: !feed.enabled }">
                <div class="reading-source-copy">
                  <strong>{{ feed.title }}<span v-if="feed.is_builtin" class="reading-badge">{{ t('Built-in', '内置') }}</span><span v-if="feed.last_status === 'error'" class="reading-badge error">{{ t('Fetch failed', '抓取失败') }}</span></strong>
                  <small class="reading-source-url">{{ feed.url }}</small>
                  <small v-if="feed.last_error" class="reading-source-error">{{ feed.last_error }}</small>
                  <small v-else>{{ feed.description || t('Custom RSS feed', '自定义 RSS 订阅') }}<template v-if="feed.license"> · {{ feed.license }}</template></small>
                </div>
                <div class="reading-source-actions">
                  <label class="reading-switch" :title="feed.enabled ? t('Enabled', '已启用') : t('Paused', '已暂停')">
                    <span class="sr-only">{{ t(`Enable ${feed.title}`, `启用 ${feed.title}`) }}</span>
                    <input type="checkbox" :checked="feed.enabled" :disabled="Boolean(sourceBusy)" @change="toggleFeedEnabled(feed)" />
                    <span aria-hidden="true"></span>
                  </label>
                  <button class="button ghost compact reading-delete" type="button" :disabled="Boolean(sourceBusy)" :aria-label="t(`Delete ${feed.title}`, `删除 ${feed.title}`)" @click="deleteFeed(feed)"><Trash2 :size="16" /></button>
                </div>
              </li>
            </ul>
          </section>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.reading-page { display: flex; flex-direction: column; gap: 14px; }
.reading-head { margin-bottom: 6px; }
.reading-head-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.reading-count-badge { display: inline-grid; place-items: center; min-width: 21px; height: 21px; margin-left: 3px; padding: 0 6px; border-radius: 999px; background: color-mix(in srgb, var(--action-ink) 20%, transparent); font-size: .72rem; font-weight: 650; font-variant-numeric: tabular-nums; }
.reading-refresh-warning { display: flex; align-items: flex-start; gap: 9px; padding: 11px 14px; border-color: color-mix(in srgb, var(--danger) 30%, var(--line)); background: var(--danger-soft); color: var(--danger); font-size: .8rem; line-height: 1.55; }
.reading-refresh-warning ul { margin: 3px 0 0; padding-left: 17px; }
.reading-notice { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-left: 3px solid var(--marker); background: var(--primary-faint); color: var(--ink); font-size: .82rem; }

.reading-layout { display: grid; grid-template-columns: 272px minmax(0, 1fr); gap: 20px; align-items: start; }
.reading-rail { display: flex; flex-direction: column; gap: 6px; padding: 14px 10px 12px; border-radius: 10px; border-color: var(--line-strong); position: sticky; top: 18px; }
.reading-rail-item { display: grid; grid-template-columns: 16px minmax(0, 1fr) auto; align-items: center; gap: 7px; width: 100%; min-height: 40px; padding: 6px 8px; border: 0; border-radius: 5px; background: transparent; color: var(--ink-soft); font-family: var(--font-ui); font-size: .84rem; font-weight: 500; text-align: left; cursor: pointer; transition: background-color .15s ease, color .15s ease; }
.reading-rail-item:hover { background: color-mix(in srgb, var(--ink) 6%, transparent); color: var(--ink); }
.reading-rail-item.active { background: var(--marker); color: #18203a; font-weight: 600; box-shadow: 2px 2px 0 color-mix(in srgb, var(--ink) 62%, transparent); }
.reading-rail-all { min-height: 42px; margin-bottom: 4px; padding: 8px 9px; border-bottom: 1px solid var(--line); border-radius: 5px; }
.reading-rail-all.active { border-bottom-color: transparent; }
.reading-rail-icon { display: grid; place-items: center; width: 22px; height: 22px; color: var(--primary); }
.reading-rail-item.active .reading-rail-icon { color: #18203a; }
.reading-rail-dot { width: 7px; height: 7px; margin-left: 3px; border-radius: 50%; background: var(--line-strong); }
.reading-rail-item.active .reading-rail-dot { background: #18203a; }
.reading-rail-item.off .reading-rail-name { opacity: .55; }
.reading-rail-name { display: -webkit-box; min-width: 0; overflow: hidden; line-height: 1.35; -webkit-line-clamp: 2; -webkit-box-orient: vertical; text-wrap: pretty; }
.reading-rail-alert { display: inline-grid; place-items: center; width: 14px; height: 14px; margin-left: 5px; border-radius: 50%; background: var(--danger-soft); color: var(--danger); font-size: .65rem; font-weight: 700; vertical-align: 1px; }
.reading-rail-count { min-width: 22px; padding: 1px 6px; border-radius: 999px; background: color-mix(in srgb, var(--ink) 8%, transparent); color: var(--muted); font-size: .7rem; font-weight: 600; text-align: center; font-variant-numeric: tabular-nums; }
.reading-rail-item.active .reading-rail-count { background: color-mix(in srgb, #18203a 14%, transparent); color: #18203a; }
.reading-rail-heading { margin: 4px 9px 2px; color: var(--muted); font-family: var(--font-editorial); font-size: .86rem; font-style: italic; }
.reading-rail-list { display: grid; gap: 2px; }
.reading-rail-empty { margin: 8px 9px; color: var(--muted); font-size: .78rem; }
.reading-rail-foot { display: grid; gap: 9px; margin-top: 8px; padding: 11px 5px 0; border-top: 1px solid var(--line); }
.reading-rail-foot p { margin: 0; color: var(--muted); font-size: .76rem; line-height: 1.55; text-wrap: pretty; }
.reading-rail-foot small { display: block; margin-top: 5px; color: var(--primary); font-size: .7rem; font-weight: 550; }
.reading-rail-foot .button { justify-content: flex-start; padding-left: 4px; }

.reading-main { min-width: 0; display: flex; flex-direction: column; gap: 12px; }
.reading-toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 16px; }
.reading-tabs { display: flex; flex-wrap: wrap; gap: 0 26px; border-bottom: 1px solid var(--line); }
.reading-tab { position: relative; min-height: 40px; padding: 4px 0 9px; border: 0; background: transparent; color: var(--muted); font-family: var(--font-ui); font-size: .84rem; font-weight: 500; cursor: pointer; }
.reading-tab span { margin-left: 2px; color: var(--muted); font-family: var(--font-display); font-size: .92rem; font-weight: 560; font-variant-numeric: tabular-nums; }
.reading-tab:hover { color: var(--ink); }
.reading-tab.active { color: var(--ink); font-weight: 600; }
.reading-tab.active span { color: var(--primary); }
.reading-tab.active::after { content: ""; position: absolute; right: 0; bottom: -1px; left: 0; height: 4px; border-radius: 999px; background: var(--marker); }
.reading-search { display: flex; align-items: center; gap: 7px; min-width: 220px; max-width: 300px; flex: 0 1 280px; min-height: 40px; padding: 0 11px; border: 1px solid var(--line-strong); border-radius: 6px; background: var(--surface); color: var(--muted); }
.reading-search:focus-within { border-color: var(--primary); box-shadow: 0 0 0 3px var(--focus); color: var(--primary); }
.reading-search input { width: 100%; min-width: 0; height: 36px; border: 0; outline: 0; background: transparent; color: var(--ink); font: inherit; font-size: .84rem; }
.reading-list-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 14px; }
.reading-list-tools { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 14px; }
.reading-list-tools > span { color: var(--muted); font-size: .78rem; }
.reading-sort { display: inline-flex; align-items: center; padding: 2px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); }
.reading-sort button { min-height: 28px; padding: 4px 9px; border: 0; border-radius: 4px; background: transparent; color: var(--muted); font-family: var(--font-ui); font-size: .74rem; font-weight: 550; cursor: pointer; transition: background-color .15s ease, color .15s ease; }
.reading-sort button:hover { color: var(--ink); }
.reading-sort button.active { background: var(--ink); color: var(--surface); }
.reading-list-head h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.32rem; font-weight: 560; line-height: 1.25; letter-spacing: -.012em; }
.reading-list-head span { color: var(--muted); font-size: .78rem; }
.reading-topics { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.reading-topic { display: inline-flex; align-items: center; gap: 6px; min-height: 30px; padding: 3px 10px; border: 1px solid var(--line-strong); border-radius: 5px; background: var(--surface); color: var(--ink-soft); font-family: var(--font-ui); font-size: .78rem; font-weight: 550; line-height: 1.3; cursor: pointer; transition: background-color .15s ease, color .15s ease, border-color .15s ease; }
.reading-topic > span { color: var(--muted); font-family: var(--font-display); font-size: .84rem; font-weight: 560; font-variant-numeric: tabular-nums; }
.reading-topic:hover { border-color: var(--line-strong); background: var(--marker-faint); color: var(--ink); }
.reading-topic.active, .reading-topic.active:hover { border-color: transparent; background: var(--marker); color: #18203a; font-weight: 600; box-shadow: 1px 1px 0 color-mix(in srgb, var(--ink) 44%, transparent); }
.reading-topic.active > span { color: #18203a; }
.reading-topic.off { opacity: .58; }
.reading-topic .reading-rail-alert { margin-left: 0; }

.reading-list { display: grid; gap: 9px; }
.reading-item { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 38px; align-items: start; gap: 10px; padding: 0; border-color: var(--line); border-radius: 8px; transition: border-color .15s ease, background-color .15s ease; }
.reading-item:hover { border-color: var(--line-strong); background: var(--surface-raised); }
.reading-item.read .reading-item-title { color: var(--ink-soft); font-weight: 500; }
.reading-item-main { display: grid; gap: 5px; min-width: 0; padding: 15px 0 15px 18px; border: 0; background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.reading-item-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; color: var(--muted); font-family: var(--font-ui); font-size: .72rem; font-weight: 500; line-height: 1.4; }
.reading-source { color: var(--primary); font-weight: 600; }
.reading-sep { opacity: .55; }
.reading-unread-dot { width: 6px; height: 6px; margin-left: 3px; border-radius: 50%; background: var(--primary); }
.reading-exam-badge { padding: 1px 6px; border: 1px solid color-mix(in srgb, var(--primary) 28%, var(--line)); border-radius: 4px; background: var(--primary-faint); color: var(--primary); font-size: .67rem; font-weight: 600; line-height: 1.45; font-variant-numeric: tabular-nums; }
.reading-item-title { color: var(--ink); font-family: var(--font-display); font-size: 1.15rem; font-weight: 560; line-height: 1.3; letter-spacing: -.008em; text-wrap: pretty; }
.reading-item-summary { display: -webkit-box; margin: 1px 0 0; overflow: hidden; color: var(--muted); font-size: .82rem; line-height: 1.6; -webkit-line-clamp: 2; -webkit-box-orient: vertical; text-wrap: pretty; }
.reading-save-button { display: grid; place-items: center; width: 34px; height: 34px; margin: 11px 12px 0 0; border: 0; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; transition: background-color .15s ease, color .15s ease; }
.reading-save-button:hover { background: var(--primary-faint); color: var(--primary); }
.reading-save-button.saved { color: var(--primary); }
.reading-more { display: flex; justify-content: center; padding: 6px 0 2px; }
.reading-empty { display: grid; justify-items: center; align-content: center; gap: 8px; min-height: 300px; padding: 38px 24px; text-align: center; border-style: dashed; border-color: var(--line-strong); border-radius: 8px; background: color-mix(in srgb, var(--surface) 55%, transparent); box-shadow: none; }
.reading-empty-icon { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 6px; background: var(--primary-soft); color: var(--primary); }
.reading-empty strong { color: var(--ink); font-family: var(--font-display); font-size: 1.15rem; font-weight: 560; }
.reading-empty p { margin: 0; max-width: 46ch; color: var(--muted); font-size: .84rem; line-height: 1.65; text-wrap: pretty; }
.reading-state-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 4px; }

.reading-reader { padding: 0; border-color: var(--line-strong); border-radius: 10px; overflow: visible; }
.reading-reader-bar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 12px; padding: 11px 16px; border-bottom: 1px solid var(--line); }
.reading-reader-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.reading-reader-actions .button, .reading-reader-bar > .button { border-radius: 5px; }
.reading-reader-state { display: grid; justify-items: center; gap: 10px; padding: 64px 24px; color: var(--muted); text-align: center; font-size: .86rem; }
.reading-reader-state p { margin: 0; max-width: 50ch; line-height: 1.6; }
.reading-article { max-width: 780px; margin: 0 auto; padding: 32px 34px 36px; }
.reading-article-head { padding-bottom: 18px; border-bottom: 1px solid var(--line); }
.reading-article-kicker { margin: 0 0 9px; color: var(--primary); font-family: var(--font-ui); font-size: .78rem; font-weight: 600; letter-spacing: .02em; line-height: 1.45; }
.reading-article-head h1 { margin: 0 0 12px; color: var(--ink); font-family: var(--font-display); font-size: clamp(1.7rem, 2.8vw, 2.35rem); font-weight: 540; line-height: 1.16; letter-spacing: -.018em; text-wrap: balance; }
.reading-article-meta { margin: 0; color: var(--muted); font-family: var(--font-ui); font-size: .78rem; line-height: 1.5; }
.reading-article-body { margin-top: 22px; color: var(--ink-soft); font-family: var(--font-reading); font-size: 1.06rem; line-height: 1.82; overflow-wrap: anywhere; user-select: text; }
.reading-article-body :deep(p) { margin: 0 0 1.05em; }
.reading-article-body :deep(h2), .reading-article-body :deep(h3), .reading-article-body :deep(h4) { margin: 1.4em 0 .55em; color: var(--ink); font-family: var(--font-display); font-weight: 560; line-height: 1.3; }
.reading-article-body :deep(h2) { font-size: 1.42rem; }
.reading-article-body :deep(h3) { font-size: 1.22rem; }
.reading-article-body :deep(a) { color: var(--primary); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; }
.reading-article-body :deep(ul), .reading-article-body :deep(ol) { margin: 0 0 1.05em; padding-left: 1.35em; }
.reading-article-body :deep(li) { margin-bottom: .35em; }
.reading-article-body :deep(blockquote) { margin: 1.2em 0; padding: 4px 0 4px 17px; border-left: 3px solid var(--marker); color: var(--muted); font-style: italic; }
.reading-article-body :deep(img) { display: block; max-width: 100%; height: auto; margin: 1.35em auto; border-radius: 8px; border: 1px solid var(--line); background: var(--bg-soft); }
.reading-article-body :deep(figure) { margin: 1.35em 0; }
.reading-article-body :deep(figcaption) { margin-top: 6px; color: var(--muted); font-family: var(--font-ui); font-size: .76rem; line-height: 1.5; text-align: center; }
.reading-article-body :deep(table) { width: 100%; margin: 1.2em 0; border-collapse: collapse; font-family: var(--font-ui); font-size: .84rem; }
.reading-article-body :deep(th), .reading-article-body :deep(td) { padding: 7px 9px; border: 1px solid var(--line); text-align: left; }
.reading-article-body :deep(pre) { padding: 12px 14px; overflow-x: auto; border-radius: 6px; background: var(--bg-soft); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: .82rem; line-height: 1.55; }
.reading-article-body :deep(hr) { margin: 1.6em 0; border: 0; border-top: 1px solid var(--line); }
.reading-article-foot { display: grid; gap: 8px; margin-top: 28px; padding-top: 16px; border-top: 1px solid var(--line); color: var(--muted); font-family: var(--font-ui); font-size: .78rem; line-height: 1.6; }
.reading-article-foot p { margin: 0; max-width: 68ch; }
.reading-article-foot a { display: inline-flex; align-items: center; gap: 5px; width: fit-content; color: var(--primary); font-weight: 550; }

.reading-lookup-menu { position: fixed; z-index: 70; display: grid; gap: 8px; width: 288px; max-width: calc(100vw - 24px); max-height: min(360px, calc(100vh - 24px)); padding: 12px 13px; overflow-y: auto; border: 1px solid var(--line-strong); border-radius: 10px; background: var(--surface-raised); box-shadow: 0 16px 44px rgba(15, 23, 42, .22); color: var(--ink); font-family: var(--font-ui); }
.reading-lookup-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 8px; }
.reading-lookup-head strong { color: var(--ink); font-family: var(--font-display); font-size: 1.16rem; font-weight: 560; line-height: 1.25; overflow-wrap: anywhere; }
.reading-lookup-head span { color: var(--muted); font-family: var(--font-reading); font-size: .82rem; }
.reading-lookup-hint { margin: 0; color: var(--muted); font-size: .76rem; line-height: 1.5; }
.reading-lookup-meaning { margin: 0; color: var(--ink-soft); font-size: .83rem; line-height: 1.6; overflow-wrap: anywhere; }
.reading-lookup-tags { display: flex; flex-wrap: wrap; gap: 4px; }
.reading-lookup-tags span { padding: 2px 7px; border-radius: 4px; background: var(--primary-soft); color: var(--primary); font-size: .67rem; font-weight: 600; line-height: 1.5; }
.reading-lookup-error { margin: 0; color: var(--danger); font-size: .76rem; line-height: 1.5; }
.reading-lookup-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding-top: 7px; border-top: 1px solid var(--line); }
.reading-lookup-add { min-height: 36px; padding: 7px 11px; gap: 6px; border-radius: 5px; font-size: .8rem; }
.reading-lookup-done, .reading-lookup-existing { display: inline-flex; align-items: center; gap: 5px; padding: 5px 9px; border-radius: 5px; background: var(--primary-soft); color: var(--primary); font-size: .76rem; font-weight: 600; line-height: 1.4; }

.reading-modal-overlay { position: fixed; inset: 0; z-index: 65; display: grid; place-items: center; padding: 24px; background: color-mix(in srgb, #0b1424 52%, transparent); }
.reading-modal { display: flex; flex-direction: column; width: min(760px, 100%); max-height: min(780px, calc(100vh - 48px)); padding: 0; overflow: hidden; border-color: var(--line-strong); border-radius: 10px; box-shadow: 0 28px 70px rgba(8, 15, 30, .35); }
.reading-modal-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 20px 22px 15px; border-bottom: 1px solid var(--line); }
.reading-modal-head h2 { margin: 0 0 4px; color: var(--ink); font-family: var(--font-display); font-size: 1.45rem; font-weight: 560; line-height: 1.2; letter-spacing: -.012em; }
.reading-modal-head p { margin: 0; max-width: 58ch; color: var(--muted); font-size: .82rem; line-height: 1.55; }
.reading-modal-body { display: grid; gap: 20px; padding: 18px 22px 22px; overflow-y: auto; }
.reading-modal-section h3 { display: flex; align-items: center; gap: 8px; margin: 0 0 10px; color: var(--ink); font-family: var(--font-display); font-size: 1.12rem; font-weight: 560; }
.reading-modal-section h3 span { padding: 1px 7px; border-radius: 4px; background: var(--primary-soft); color: var(--primary); font-family: var(--font-ui); font-size: .72rem; font-weight: 600; }
.reading-source-hint { margin: -4px 0 10px; color: var(--muted); font-size: .76rem; line-height: 1.55; text-wrap: pretty; }
.reading-add-form { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) auto; align-items: end; gap: 10px; }
.reading-add-form .field { margin: 0; gap: 5px; }
.reading-add-form .field span { color: var(--muted); font-size: .78rem; font-weight: 550; }
.reading-add-form .field input { min-height: 42px; padding: 9px 11px; font-size: .85rem; }
.reading-add-form .button { min-height: 42px; padding: 8px 14px; font-size: .84rem; }
.reading-opml-row { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px 16px; margin-top: 12px; padding: 11px 13px; border: 1px dashed var(--line-strong); border-radius: 8px; background: var(--bg-soft); }
.reading-opml-row div { display: grid; gap: 2px; min-width: 0; flex: 1 1 280px; }
.reading-opml-row strong { color: var(--ink); font-size: .86rem; font-weight: 600; }
.reading-opml-row small { color: var(--muted); font-size: .77rem; line-height: 1.5; }
.reading-modal-error { margin: 10px 0 0; color: var(--danger); font-size: .8rem; line-height: 1.5; }
.reading-modal-notice { margin: 10px 0 0; color: var(--primary); font-size: .8rem; line-height: 1.5; }
.reading-source-list { display: grid; gap: 0; margin: 0; padding: 0; list-style: none; border: 1px solid var(--line-strong); border-radius: 8px; overflow: hidden; background: var(--surface); }
.reading-source-row { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 11px 14px; border-bottom: 1px solid var(--line); }
.reading-source-row:last-child { border-bottom: 0; }
.reading-source-row.off .reading-source-copy { opacity: .58; }
.reading-source-copy { display: grid; gap: 2px; min-width: 0; }
.reading-source-copy strong { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; color: var(--ink); font-size: .86rem; font-weight: 600; line-height: 1.4; }
.reading-source-copy small { color: var(--muted); font-size: .76rem; line-height: 1.5; overflow-wrap: anywhere; }
.reading-source-url { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: .7rem !important; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 560px; }
.reading-source-error { color: var(--danger) !important; }
.reading-badge { padding: 1px 6px; border-radius: 4px; background: var(--primary-soft); color: var(--primary); font-family: var(--font-ui); font-size: .66rem; font-weight: 600; line-height: 1.5; }
.reading-badge.error { background: var(--danger-soft); color: var(--danger); }
.reading-source-actions { display: flex; align-items: center; gap: 6px; flex: none; }
.reading-switch { position: relative; display: inline-block; width: 36px; height: 20px; flex: none; cursor: pointer; }
.reading-switch input { position: absolute; inset: 0; opacity: 0; margin: 0; cursor: pointer; }
.reading-switch > span:last-child { position: absolute; inset: 0; border-radius: 999px; background: var(--line-strong); transition: background-color .16s ease; pointer-events: none; }
.reading-switch > span:last-child::after { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: var(--surface); box-shadow: 0 1px 2px rgba(0, 0, 0, .2); transition: transform .16s ease; }
.reading-switch input:checked + span { background: var(--action-bg); }
.reading-switch input:checked + span::after { transform: translateX(16px); }
.reading-switch input:focus-visible + span { outline: 2px solid var(--primary); outline-offset: 2px; }
.reading-switch input:disabled + span { opacity: .55; }
.reading-delete { color: var(--danger); }
.reading-delete:hover:not(:disabled) { background: var(--danger-soft); color: var(--danger); }

.spin { animation: reading-spin .9s linear infinite; }
@keyframes reading-spin { to { transform: rotate(360deg); } }
@media (max-width: 1180px) {
  .reading-layout { grid-template-columns: minmax(0, 1fr); }
  .reading-rail { position: static; }
  .reading-rail-list { grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); }
  .reading-rail-foot { display: none; }
  .reading-add-form { grid-template-columns: minmax(0, 1fr); align-items: stretch; }
}
@media (max-width: 640px) {
  .reading-rail-list { grid-template-columns: minmax(0, 1fr); }
  .reading-article { padding: 22px 18px 26px; }
  .reading-head-actions { width: 100%; }
  .reading-search { max-width: none; flex-basis: 100%; }
  .reading-modal-overlay { padding: 12px; }
  .reading-modal-head, .reading-modal-body { padding-left: 16px; padding-right: 16px; }
  .reading-source-url { max-width: 200px; }
}
@media (prefers-reduced-motion: reduce) {
  .spin { animation: none; }
}
</style>
