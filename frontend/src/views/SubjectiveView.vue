<script setup lang="ts">
import { ImagePlus, PenLine, Pencil, Plus, Trash2, Upload, X } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { del, get, post, put } from '../api'
import { confirmDialog } from '../platform/dialogs'
import OptionSheet from '../components/OptionSheet.vue'
import { formatScore } from '../services/practiceFormat'
import { apiErrorText } from '../services/apiErrorText'
import { displayKindLabel, displayPaperTitle, displaySubject, displaySubjectiveTitle } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()

type QuestionItem = Record<string, any>

const questions = ref<QuestionItem[]>([])
const papers = ref<any[]>([])
const loading = ref(true)
const error = ref('')
const notice = ref('')
const filter = ref<'all' | 'translation' | 'writing'>('all')

const tabs = computed(() => [
  { key: 'all' as const, label: 'All', count: questions.value.length },
  { key: 'translation' as const, label: 'Translation', count: questions.value.filter(q => q.kind === 'translation').length },
  { key: 'writing' as const, label: 'Writing', count: questions.value.filter(q => q.kind === 'writing').length },
])
const filteredQuestions = computed(() =>
  filter.value === 'all' ? questions.value : questions.value.filter(q => q.kind === filter.value),
)

const paperOptions = computed(() => [
  { value: 0, label: 'Leave unbound' },
  ...papers.value.map(paper => ({
    value: paper.id,
    label: `${displayPaperTitle(paper.title)} · ${paper.subjective_count} writing`,
  })),
])

function wordsLabel(item: QuestionItem) {
  if (item.min_words == null && item.max_words == null) return ''
  if (item.min_words != null && item.max_words != null) return `${item.min_words}–${item.max_words} words`
  return item.min_words != null ? `At least ${item.min_words} words` : `At most ${item.max_words} words`
}

function statusText(status?: string) {
  if (status === 'grading') return 'AI grading'
  if (status === 'failed') return 'Grading failed'
  if (status === 'submitted') return 'Submitted, waiting for the paper'
  if (status === 'draft') return 'In progress'
  return 'Graded'
}

async function load() {
  error.value = ''
  try {
    const [list, paperPayload] = await Promise.all([
      get<QuestionItem[]>('/subjective/questions'),
      get<{ papers: any[] }>('/subjective/papers'),
    ])
    questions.value = list
    papers.value = paperPayload.papers || []
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    loading.value = false
  }
}

function flash(message: string) {
  notice.value = message
  window.setTimeout(() => { if (notice.value === message) notice.value = '' }, 4200)
}

// ---- create / edit ---------------------------------------------------------

const formOpen = ref(false)
const formBusy = ref(false)
const formError = ref('')
const editingId = ref<number | null>(null)
const imageInput = ref<HTMLInputElement | null>(null)
const form = ref<any>(emptyForm())

function emptyForm() {
  return {
    external_id: '',
    paper_id: 0,
    sequence: 0,
    kind: 'writing' as 'writing' | 'translation',
    title: '',
    year: null as number | null,
    subject: '',
    prompt: '',
    requirements: '',
    reference_answer: '',
    rubric: '',
    max_score: 20,
    min_words: null as number | null,
    max_words: null as number | null,
    image_note: '',
    image_data_url: null as string | null,
    image_url: '',
    image_preview: '',
    remove_image: false,
  }
}

function setKind(kind: 'writing' | 'translation') {
  const previousDefault = form.value.kind === 'writing' ? 20 : 15
  form.value.kind = kind
  if (!form.value.max_score || Number(form.value.max_score) === previousDefault) {
    form.value.max_score = kind === 'writing' ? 20 : 15
  }
}

function applyPaperDefaults() {
  const paper = papers.value.find(item => Number(item.id) === Number(form.value.paper_id))
  if (!paper) return
  if (!form.value.year) form.value.year = paper.year
  if (!form.value.subject) form.value.subject = paper.subject
}

function startCreate() {
  editingId.value = null
  form.value = emptyForm()
  formError.value = ''
  formOpen.value = true
}

async function editQuestion(item: QuestionItem) {
  formError.value = ''
  try {
    const detail: any = await get(`/subjective/questions/${item.id}`)
    editingId.value = item.id
    form.value = {
      ...emptyForm(),
      ...detail,
      paper_id: detail.paper_id || 0,
      image_url: detail.image_url || '',
      image_preview: '',
      image_data_url: null,
      remove_image: false,
    }
    formOpen.value = true
  } catch (cause) {
    error.value = apiErrorText(cause)
  }
}

function closeForm() {
  if (formBusy.value) return
  formOpen.value = false
}

const imagePreview = computed(() => {
  if (form.value.remove_image) return ''
  return form.value.image_preview || form.value.image_url || ''
})

function chooseImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!/^image\/(png|jpeg|webp|gif)$/.test(file.type)) {
    formError.value = t('Only PNG, JPG, WebP and GIF images are supported', '仅支持 PNG、JPG、WebP、GIF 图片')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    formError.value = t('Each image must be 5 MB or smaller. Compress it and try again.', '单张图片不能超过 5 MB，请压缩后再试')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    form.value.image_data_url = String(reader.result || '')
    form.value.image_preview = form.value.image_data_url
    form.value.remove_image = false
    formError.value = ''
  }
  reader.readAsDataURL(file)
}

function removeImage() {
  form.value.image_data_url = null
  form.value.image_preview = ''
  form.value.remove_image = true
}

function optionalNumber(value: unknown) {
  return value === '' || value === null || value === undefined ? null : Number(value)
}

async function saveForm() {
  if (formBusy.value) return
  formError.value = ''
  if (!form.value.title.trim()) {
    formError.value = t('Enter a question title', '请填写题目标题')
    return
  }
  const payload: Record<string, any> = {
    external_id: form.value.external_id || '',
    paper_id: Number(form.value.paper_id) || null,
    sequence: Number(form.value.sequence) || 0,
    kind: form.value.kind,
    title: form.value.title.trim(),
    year: optionalNumber(form.value.year),
    subject: form.value.subject || '',
    prompt: form.value.prompt || '',
    requirements: form.value.requirements || '',
    reference_answer: form.value.reference_answer || '',
    rubric: form.value.rubric || '',
    max_score: Number(form.value.max_score) || (form.value.kind === 'writing' ? 20 : 15),
    min_words: optionalNumber(form.value.min_words),
    max_words: optionalNumber(form.value.max_words),
    image_note: form.value.image_note || '',
    remove_image: Boolean(form.value.remove_image),
  }
  if (form.value.image_data_url) payload.image_data_url = form.value.image_data_url
  formBusy.value = true
  try {
    if (editingId.value) await put(`/subjective/questions/${editingId.value}`, payload)
    else await post('/subjective/questions', payload)
    formOpen.value = false
    await load()
    flash(editingId.value ? t('Question updated', '题目已更新') : t('Question added', '题目已新增'))
  } catch (cause) {
    formError.value = String(cause)
  } finally {
    formBusy.value = false
  }
}

async function removeQuestion(item: QuestionItem) {
  const confirmed = await confirmDialog({
    title: t(`Delete “${item.title}”?`, `删除“${item.title}”？`),
    message: [t('Existing answers and AI grading records for this question are deleted too and cannot be restored.', '该题已有的作答与 AI 评分记录会一并删除，且不能恢复。')],
    confirmLabel: t('Delete question', '删除题目'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  try {
    await del(`/subjective/questions/${item.id}`)
    await load()
    flash(t('Question deleted', '题目已删除'))
  } catch (cause) {
    error.value = apiErrorText(cause)
  }
}

onMounted(load)
</script>

<template>
  <div class="page subjective-page">
    <header class="page-head">
      <div>
        <h1>Writing</h1>
        <p class="lead subjective-lead">Maintain reference answers and rubrics for writing and translation questions, and bind them to papers. Import whole-paper packages from Import → Whole paper.</p>
      </div>
      <div class="subjective-head-actions">
        <RouterLink class="button secondary" to="/imports"><Upload :size="17" />Import paper</RouterLink>
        <button class="button" type="button" @click="startCreate"><Plus :size="17" />New question</button>
      </div>
    </header>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="card subjective-notice" role="status">{{ notice }}</div>

    <div class="subjective-filter-row">
      <div class="subjective-tabs" role="group" aria-label="Filter by question type">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          class="subjective-tab"
          :class="{ active: filter === tab.key }"
          :aria-pressed="filter === tab.key"
          @click="filter = tab.key"
        >{{ tab.label }} <strong>{{ tab.count }}</strong></button>
      </div>
      <span class="subjective-filter-hint">Unbound questions do not appear in whole-paper practice</span>
    </div>

    <div v-if="loading" class="card empty">Loading writing questions…</div>

    <div v-else-if="!filteredQuestions.length" class="card empty subjective-empty">
      <span class="empty-icon" aria-hidden="true"><PenLine :size="24" /></span>
      <strong>{{ questions.length ? 'No questions match this filter' : 'No writing questions yet' }}</strong>
      <p>Add an essay or translation question manually, or import a whole-paper package (objective + writing in one go), or a writing-only supplement package.</p>
      <div class="subjective-empty-actions">
        <button class="button compact" type="button" @click="startCreate"><Plus :size="16" />New question</button>
        <RouterLink class="button secondary compact" to="/imports"><Upload :size="16" />Import paper</RouterLink>
      </div>
    </div>

    <div v-else class="subjective-grid">
      <article
        v-for="item in filteredQuestions"
        :key="item.id"
        class="card subjective-card"
        :class="{ 'is-unbound': !item.paper_id }"
      >
        <div class="subjective-card-top">
          <span class="subjective-kind" :class="item.kind">{{ displayKindLabel(item.kind_label, item.kind) }}</span>
          <span class="subjective-binding" :class="{ missing: !item.paper_id }">{{ item.paper_title ? displayPaperTitle(item.paper_title) : 'Unbound' }}</span>
          <span v-if="item.year" class="muted">{{ item.year }}<template v-if="item.subject"> · {{ displaySubject(item.subject) }}</template></span>
        </div>
        <h2>{{ displaySubjectiveTitle(item.title) }}</h2>
        <p class="subjective-card-prompt">{{ item.prompt ? item.prompt.slice(0, 150) + (item.prompt.length > 150 ? '…' : '') : '(No prompt text)' }}</p>
        <div class="subjective-card-meta">
          <span>{{ formatScore(item.max_score) }} pts</span>
          <span v-if="wordsLabel(item)">{{ wordsLabel(item) }}</span>
          <span v-if="item.has_image">Image</span>
          <span :class="{ 'is-missing': !item.has_reference }">Reference {{ item.has_reference ? 'ready' : 'missing' }}</span>
          <span :class="{ 'is-missing': !item.has_rubric }">Rubric {{ item.has_rubric ? 'ready' : 'missing' }}</span>
          <span v-if="item.attempt_count">
            {{ item.attempt_count }} attempts
            <template v-if="item.latest_attempt?.status === 'graded'"> · latest {{ formatScore(item.latest_attempt.score) }}/{{ formatScore(item.latest_attempt.max_score) }}</template>
            <template v-else> · {{ statusText(item.latest_attempt?.status) }}</template>
          </span>
        </div>
        <div class="subjective-card-actions">
          <button class="button secondary compact" type="button" @click="editQuestion(item)"><Pencil :size="15" />Edit / bind paper</button>
          <button class="button ghost compact danger-text" type="button" @click="removeQuestion(item)"><Trash2 :size="15" />Delete</button>
        </div>
      </article>
    </div>

    <section
      v-if="formOpen"
      class="app-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="subjective-form-title"
      @click.self="closeForm"
    >
      <div class="app-dialog subjective-dialog">
        <header class="app-dialog-head subjective-dialog-head">
          <span class="app-dialog-icon"><PenLine :size="22" /></span>
          <div><h2 id="subjective-form-title">{{ editingId ? 'Edit question' : 'New question' }}</h2></div>
          <button class="subjective-dialog-close" type="button" :aria-label="t('Close', '关闭')" @click="closeForm"><X :size="19" /></button>
        </header>
        <div class="app-dialog-body subjective-form">
          <div class="subjective-form-row">
            <div class="subjective-field">
              <span>{{ t('Question type', '题型') }}</span>
              <div class="subjective-kind-switch" role="group" :aria-label="t('Question type', '题型')">
                <button type="button" class="button compact" :class="form.kind === 'writing' ? '' : 'secondary'" @click="setKind('writing')">{{ t('Writing', '作文') }}</button>
                <button type="button" class="button compact" :class="form.kind === 'translation' ? '' : 'secondary'" @click="setKind('translation')">{{ t('Translation', '翻译') }}</button>
              </div>
            </div>
            <div class="subjective-field">
              <span>{{ t('Import key (optional; used to match supplement packages or repeated imports)', '导入编号（选填，用于补全包或重复导入时匹配）') }}</span>
              <input v-model.trim="form.external_id" maxlength="80" :placeholder="t('e.g. 2025-en1-writing-b', '例如 2025-en1-writing-b')">
            </div>
          </div>

          <div class="subjective-form-row">
            <div class="subjective-field">
              <span>{{ t('Bind to a paper (it will be answered together with that paper)', '绑定试卷（绑定后会在该套卷子里一起作答）') }}</span>
              <OptionSheet v-model="form.paper_id" :items="paperOptions" :title="t('Choose the paper to bind', '选择绑定的试卷')" @update:model-value="applyPaperDefaults" />
            </div>
            <div class="subjective-form-row two">
              <label class="subjective-field">
                <span>{{ t('Sequence (smaller numbers appear first)', '顺序（数字小的先出现）') }}</span>
                <input v-model.number="form.sequence" type="number" min="0" max="1000">
              </label>
              <label class="subjective-field">
                <span>{{ t('Year (optional)', '年份（选填）') }}</span>
                <input v-model.number="form.year" type="number" min="1990" max="2100" :placeholder="t('e.g. 2025', '例如 2025')">
              </label>
            </div>
          </div>

          <label class="subjective-field">
            <span>{{ t('Title *', '标题 *') }}</span>
            <input v-model="form.title" maxlength="200" :placeholder="t('e.g. 2025 English I Essay', '例如 2025 英语一 大作文')">
          </label>

          <label class="subjective-field">
            <span>{{ t('Prompt / source text *', '题目材料 / 题干 *') }}</span>
            <textarea v-model="form.prompt" rows="5" maxlength="12000" :placeholder="t('Writing directions, source material or the passage to translate…', '作文题目要求、材料或翻译原文……')"></textarea>
          </label>

          <div class="subjective-form-row">
            <label class="subjective-field">
              <span>{{ t('Answer requirements (word count, format, etc.)', '作答要求（词数、格式等）') }}</span>
              <textarea v-model="form.requirements" rows="2" maxlength="4000" :placeholder="t('e.g. 160–200 words; translate the underlined part into Chinese', '例如 160–200 words；将画线部分译成汉语')"></textarea>
            </label>
            <div class="subjective-form-row two">
              <label class="subjective-field">
                <span>{{ t('Full score *', '满分 *') }}</span>
                <input v-model.number="form.max_score" type="number" min="1" max="100" step="0.5">
              </label>
              <label class="subjective-field">
                <span>{{ t('Subject (optional)', '科目（选填）') }}</span>
                <input v-model="form.subject" maxlength="60" :placeholder="t('English I', '英语一')">
              </label>
              <label class="subjective-field">
                <span>{{ t('Minimum words', '最少词数') }}</span>
                <input v-model.number="form.min_words" type="number" min="0">
              </label>
              <label class="subjective-field">
                <span>{{ t('Maximum words', '最多词数') }}</span>
                <input v-model.number="form.max_words" type="number" min="0">
              </label>
            </div>
          </div>

          <div class="subjective-field">
            <span>{{ t('Question image (optional; put essay cartoons or charts here)', '题目配图（选填；大作文的漫画 / 图表可以放在这里）') }}</span>
            <div class="subjective-image-box">
              <img v-if="imagePreview" :src="imagePreview" :alt="t('Question image preview', '题目配图预览')" class="subjective-image-preview">
              <div class="subjective-image-actions">
                <input ref="imageInput" class="subjective-hidden-input" type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="chooseImage">
                <button class="button secondary compact" type="button" @click="imageInput?.click()"><ImagePlus :size="16" />{{ imagePreview ? t('Replace image', '更换图片') : t('Choose image', '选择图片') }}</button>
                <button v-if="imagePreview" class="button ghost danger compact" type="button" @click="removeImage"><Trash2 :size="15" />{{ t('Remove image', '移除图片') }}</button>
                <span class="muted">{{ t('PNG / JPG / WebP / GIF, up to 5 MB', 'PNG / JPG / WebP / GIF，不超过 5 MB') }}</span>
              </div>
            </div>
          </div>

          <label class="subjective-field">
            <span>{{ t('Image note (optional; sent to the grading model and helps text models understand the question)', '图片说明（选填，会写进 AI 判题 prompt，也帮助文字模型理解题目）') }}</span>
            <input v-model="form.image_note" maxlength="2000" :placeholder="t('e.g. A young person stands at a crossroads in the drawing…', '例如：图画中一位年轻人站在岔路口……')">
          </label>

          <label class="subjective-field">
            <span>{{ t('Reference answer / sample essay (sent to the grading model, hidden while answering)', '参考答案 / 参考范文（会写进 AI 判题 prompt，作答时不会显示）') }}</span>
            <textarea v-model="form.reference_answer" rows="4" maxlength="20000" :placeholder="t('Reference translation or sample essay…', '参考译文或参考范文……')"></textarea>
          </label>

          <label class="subjective-field">
            <span>{{ t('Rubric (sent to the grading model)', '评分标准（会写进 AI 判题 prompt）') }}</span>
            <textarea v-model="form.rubric" rows="4" maxlength="20000" :placeholder="t('e.g. 20 points total, banded by content, structure, language and format…', '例如：满分 20 分，按内容、结构、语言、格式分档给分……')"></textarea>
          </label>

          <p v-if="formError" class="error" role="alert">{{ formError }}</p>
        </div>
        <footer class="app-dialog-actions">
          <button class="button secondary" type="button" :disabled="formBusy" @click="closeForm">{{ t('Cancel', '取消') }}</button>
          <button class="button" type="button" :disabled="formBusy" @click="saveForm">{{ formBusy ? t('Saving…', '正在保存…') : t('Save question', '保存题目') }}</button>
        </footer>
      </div>
    </section>
  </div>
</template>

<style scoped>
.subjective-lead { max-width: 800px; margin: 6px 0 0; color: var(--muted); font-size: .9rem; line-height: 1.7; }
.subjective-head-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.subjective-head-actions .button { min-height: 46px; padding: 9px 16px; gap: 7px; text-decoration: none; }
.subjective-notice { margin-bottom: 16px; padding: 12px 16px; color: var(--primary); font-size: .88rem; }
.subjective-filter-row { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 20px; margin-bottom: 22px; }
.subjective-tabs { display: flex; align-items: stretch; flex-wrap: wrap; gap: 0 26px; border-bottom: 1px solid var(--line); }
.subjective-tab { position: relative; min-height: 46px; padding: 5px 0 11px; border: 0; background: transparent; color: var(--muted); font-family: var(--font-ui); font-size: .88rem; font-weight: 550; }
.subjective-tab strong { margin-left: 4px; font-family: Georgia, "Times New Roman", serif; font-weight: 500; }
.subjective-tab:hover { color: var(--ink); }
.subjective-tab.active { color: var(--primary); }
.subjective-tab.active::after { content: ""; position: absolute; right: 0; bottom: -1px; left: 0; height: 2px; border-radius: 999px; background: var(--primary); }
.subjective-filter-hint { color: var(--muted); font-size: .78rem; }
.subjective-empty { display: grid; justify-items: center; align-content: center; gap: 9px; min-height: 260px; padding: 34px 20px; }
.subjective-empty strong { color: var(--ink); font-family: var(--font-display); font-size: 1.08rem; font-weight: 600; }
.subjective-empty p { max-width: 600px; margin: 0; color: var(--muted); font-size: .86rem; line-height: 1.75; }
.subjective-empty-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; }
.subjective-empty-actions .button { min-height: 44px; padding: 8px 16px; text-decoration: none; }
.subjective-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.subjective-card { display: flex; flex-direction: column; gap: 10px; min-width: 0; padding: 20px 22px 16px; border-radius: var(--radius-lg); transition: border-color .18s ease, background-color .18s ease; }
.subjective-card:hover, .subjective-card:focus-within { border-color: color-mix(in srgb, var(--primary) 34%, var(--line)); }
.subjective-card.is-unbound { border-style: dashed; }
.subjective-card-top { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 10px; font-size: .78rem; color: var(--muted); }
.subjective-kind { display: inline-flex; align-items: center; padding: 4px 10px; border-radius: 999px; background: var(--primary-faint); color: var(--primary); font-size: .75rem; font-weight: 600; letter-spacing: .02em; white-space: nowrap; }
.subjective-kind.translation { background: var(--apricot); color: #8a5f2e; }
.subjective-binding { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--ink-soft); }
.subjective-binding.missing { color: var(--muted); font-style: italic; }
.subjective-card h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.24rem; font-weight: 600; line-height: 1.45; letter-spacing: -.01em; overflow-wrap: anywhere; }
.subjective-card-prompt { margin: 0; color: var(--muted); font-size: .85rem; line-height: 1.7; overflow-wrap: anywhere; }
.subjective-card-meta { display: flex; flex-wrap: wrap; gap: 6px 12px; margin-top: auto; padding-top: 4px; color: var(--muted); font-size: .78rem; line-height: 1.5; }
.subjective-card-meta .is-missing { color: var(--danger); }
.subjective-card-actions { display: flex; flex-wrap: wrap; gap: 6px; padding-top: 8px; border-top: 1px solid var(--line); }
.subjective-card-actions .button { min-height: 40px; padding: 6px 10px; font-size: .82rem; }
.subjective-card-actions .danger-text { color: var(--danger); }
.subjective-card-actions .danger-text:hover:not(:disabled) { background: var(--danger-soft); color: var(--danger); }
.subjective-dialog { width: min(900px, 100%); max-height: min(90vh, 900px); padding: 0; gap: 0; overflow: hidden; }
.subjective-dialog-head { padding: 20px 24px 14px; border-bottom: 1px solid var(--line); }
.subjective-dialog-head > div { min-width: 0; }
.subjective-dialog-close { display: grid; place-items: center; width: 40px; height: 40px; margin-left: auto; flex: none; border: 0; border-radius: 10px; background: transparent; color: var(--muted); }
.subjective-dialog-close:hover { background: var(--primary-faint); color: var(--ink); }
.subjective-dialog .app-dialog-body { padding: 18px 24px; overflow-y: auto; gap: 14px; }
.subjective-dialog .app-dialog-actions { padding: 14px 24px 18px; border-top: 1px solid var(--line); }
.subjective-form { display: grid; gap: 14px; }
.subjective-form-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 14px; align-items: start; }
.subjective-form-row.two { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.subjective-field { display: grid; gap: 6px; min-width: 0; }
.subjective-field > span { color: var(--muted); font-size: .77rem; line-height: 1.5; font-weight: 550; }
.subjective-field input, .subjective-field textarea { width: 100%; min-width: 0; border: 1px solid var(--line-strong); border-radius: 10px; background: var(--surface-raised); color: var(--ink); font: inherit; font-size: .88rem; line-height: 1.65; padding: 9px 11px; }
.subjective-field textarea { resize: vertical; min-height: 72px; }
.subjective-field input:focus, .subjective-field textarea:focus { outline: 2px solid var(--primary); outline-offset: 1px; border-color: var(--primary); }
.subjective-kind-switch { display: inline-flex; gap: 8px; }
.subjective-kind-switch .button { min-height: 44px; padding: 8px 20px; }
.subjective-image-box { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 12px; padding: 12px; border: 1px dashed var(--line-strong); border-radius: 12px; background: var(--surface); }
.subjective-image-preview { display: block; width: auto; max-width: min(100%, 300px); max-height: 190px; object-fit: contain; border-radius: 9px; border: 1px solid var(--line); }
.subjective-image-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; min-width: 0; font-size: .78rem; }
.subjective-hidden-input { position: absolute; width: 1px; height: 1px; opacity: 0; overflow: hidden; pointer-events: none; }
.subjective-form .error { margin: 0; color: var(--danger); font-size: .84rem; }
@media (max-width: 860px) {
  .subjective-grid { grid-template-columns: minmax(0, 1fr); }
  .subjective-form-row { grid-template-columns: minmax(0, 1fr); }
  .subjective-form-row.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
  .subjective-head-actions { width: 100%; }
  .subjective-head-actions .button { flex: 1 1 auto; justify-content: center; }
  .subjective-dialog-head { padding: 16px 16px 12px; }
  .subjective-dialog .app-dialog-body { padding: 14px 16px; }
  .subjective-dialog .app-dialog-actions { padding: 12px 16px 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .subjective-card { transition: none; }
}
</style>
