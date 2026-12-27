<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, BookOpenCheck } from 'lucide-vue-next'
import { get } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()
const props = defineProps<{ refreshToken?: number }>()
const router = useRouter()
const books = ref<any[]>([])
const selected = ref('kaoyan')
const loading = ref(true)
const error = ref('')
let disposed = false

const selectedBook = computed(() => books.value.find(book => book.key === selected.value) || books.value[0] || null)
function label(book: any) {
  return uiLanguage.value === 'en' ? book.label_en : book.label_zh
}

async function load() {
  loading.value = true
  try {
    const result: any = await get('/vocabulary/study/overview')
    if (disposed) return
    books.value = result.books || []
    if (!books.value.some(book => book.key === selected.value)) selected.value = books.value[0]?.key || 'kaoyan'
    error.value = ''
  } catch (cause) {
    if (!disposed) error.value = apiErrorText(cause, t('Could not load the wordbooks.', '无法加载词书。'))
  } finally {
    if (!disposed) loading.value = false
  }
}

function start() {
  if (!selectedBook.value) return
  try { localStorage.setItem('vocab-study-book', selected.value) } catch { /* storage is optional */ }
  void router.push({ path: '/vocabulary/study', query: { book: selected.value } })
}

onMounted(load)
watch(() => props.refreshToken, load)
</script>

<template>
  <section class="vocab-study-panel card" aria-labelledby="vocab-study-panel-title">
    <header class="vocab-panel-head">
      <span class="vocab-panel-icon" aria-hidden="true"><BookOpenCheck :size="19" /></span>
      <div>
        <h2 id="vocab-study-panel-title">{{ t('Word study', '背单词') }}</h2>
        <p>{{ t('Pick a wordbook. Unknown words join your vocabulary and review queue.', '选择词书开始背单词；不会或模糊的词会自动加入单词本，一起进入复习。') }}</p>
      </div>
    </header>
    <div v-if="error" class="vocab-panel-error" role="alert">
      <span>{{ error }}</span>
      <button class="button ghost compact" type="button" @click="load">{{ t('Retry', '重试') }}</button>
    </div>
    <p v-else-if="loading" class="vocab-panel-loading">{{ t('Loading wordbooks…', '正在加载词书…') }}</p>
    <template v-else-if="selectedBook">
      <div class="vocab-study-controls">
        <label class="vocab-book-picker">
          <span class="sr-only">{{ t('Wordbook', '词书') }}</span>
          <select v-model="selected">
            <option v-for="book in books" :key="book.key" :value="book.key">{{ label(book) }} · {{ t(`${book.remaining} left`, `剩 ${book.remaining} 词`) }}</option>
          </select>
        </label>
        <button class="button vocab-study-start" type="button" @click="start">
          <BookOpenCheck :size="16" />{{ t('Start word study', '开始背单词') }}<ArrowRight :size="15" />
        </button>
      </div>
      <dl class="vocab-study-metrics">
        <div><dt>{{ t('To learn', '待学') }}</dt><dd>{{ selectedBook.remaining }}</dd></div>
        <div><dt>{{ t('Known', '已认识') }}</dt><dd>{{ selectedBook.known }}</dd></div>
        <div><dt>{{ t('In wordbook', '已加入单词本') }}</dt><dd>{{ selectedBook.added }}</dd></div>
        <div><dt>{{ t('Book total', '词书总量') }}</dt><dd>{{ selectedBook.total }}</dd></div>
      </dl>
      <p v-if="selectedBook.today_known || selectedBook.today_added" class="vocab-study-today">
        {{ t(`Today · ${selectedBook.today_known} known · ${selectedBook.today_added} added`, `今天 · 已认识 ${selectedBook.today_known} · 加入单词本 ${selectedBook.today_added}`) }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.vocab-study-panel { display: flex; flex-direction: column; gap: 12px; min-width: 0; padding: 16px 18px; }
.vocab-panel-head { display: grid; grid-template-columns: 36px minmax(0, 1fr); gap: 11px; align-items: start; }
.vocab-panel-icon { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 10px; background: var(--primary-soft); color: var(--primary); }
.vocab-panel-head h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.02rem; font-weight: 650; line-height: 1.35; letter-spacing: -.01em; }
.vocab-panel-head p { margin: 3px 0 0; max-width: 46ch; color: var(--muted); font-size: .8rem; line-height: 1.55; text-wrap: pretty; }
.vocab-panel-loading, .vocab-panel-error { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin: 0; color: var(--muted); font-size: .82rem; }
.vocab-panel-error { color: var(--danger); }
.vocab-study-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.vocab-book-picker { position: relative; flex: 1 1 200px; min-width: 0; }
.vocab-book-picker select { width: 100%; min-height: 42px; padding: 8px 34px 8px 12px; border: 1px solid var(--line-strong); border-radius: 10px; background: var(--surface); color: var(--ink); font: inherit; font-size: .84rem; font-weight: 550; text-overflow: ellipsis; cursor: pointer; appearance: none; background-image: linear-gradient(45deg, transparent 50%, var(--muted) 50%), linear-gradient(135deg, var(--muted) 50%, transparent 50%); background-position: calc(100% - 17px) 18px, calc(100% - 12px) 18px; background-size: 5px 5px, 5px 5px; background-repeat: no-repeat; }
.vocab-book-picker select:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.vocab-study-start { flex: none; min-height: 42px; padding: 8px 14px; gap: 7px; font-size: .84rem; white-space: nowrap; }
.vocab-study-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin: 0; border: 1px solid var(--line); border-radius: 11px; background: var(--bg-soft); overflow: hidden; }
.vocab-study-metrics > div { display: grid; gap: 1px; padding: 9px 11px; border-right: 1px solid var(--line); min-width: 0; }
.vocab-study-metrics > div:last-child { border-right: 0; }
.vocab-study-metrics dt { color: var(--muted); font-size: .69rem; font-weight: 550; line-height: 1.35; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vocab-study-metrics dd { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.08rem; font-weight: 650; line-height: 1.25; font-variant-numeric: tabular-nums; }
.vocab-study-today { margin: 0; color: var(--muted); font-size: .74rem; line-height: 1.45; }
@media (max-width: 560px) {
  .vocab-study-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .vocab-study-metrics > div:nth-child(2) { border-right: 0; }
  .vocab-study-metrics > div:nth-child(-n + 2) { border-bottom: 1px solid var(--line); }
}
</style>
