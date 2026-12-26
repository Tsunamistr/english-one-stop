<script setup lang="ts">
import {
  Download, FileArchive, ImagePlus, Info, PenLine, Plus, Pencil, Trash2, Upload, X,
} from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import JSZip from 'jszip'
import { del, get, post, put } from '../api'
import { confirmDialog } from '../platform/dialogs'
import OptionSheet from '../components/OptionSheet.vue'
import { formatScore } from '../services/practiceFormat'

type QuestionItem = Record<string, any>
type ImportTab = 'questions' | 'answers' | 'full' | 'package'

const questions = ref<QuestionItem[]>([])
const papers = ref<any[]>([])
const loading = ref(true)
const error = ref('')
const notice = ref('')
const filter = ref<'all' | 'translation' | 'writing'>('all')

const tabs = computed(() => [
  { key: 'all' as const, label: '全部', count: questions.value.length },
  { key: 'translation' as const, label: '翻译', count: questions.value.filter(q => q.kind === 'translation').length },
  { key: 'writing' as const, label: '作文', count: questions.value.filter(q => q.kind === 'writing').length },
])
const filteredQuestions = computed(() =>
  filter.value === 'all' ? questions.value : questions.value.filter(q => q.kind === filter.value),
)

const paperOptions = computed(() => [
  { value: 0, label: '暂不绑定试卷' },
  ...papers.value.map(paper => ({
    value: paper.id,
    label: `${paper.title} · 含主观题 ${paper.subjective_count} 题`,
  })),
])

function wordsLabel(item: QuestionItem) {
  if (item.min_words == null && item.max_words == null) return ''
  if (item.min_words != null && item.max_words != null) return `${item.min_words}–${item.max_words} 词`
  return item.min_words != null ? `不少于 ${item.min_words} 词` : `不超过 ${item.max_words} 词`
}

function statusText(status?: string) {
  if (status === 'grading') return 'AI 评分中'
  if (status === 'failed') return '评分失败'
  if (status === 'submitted') return '已提交，待整卷交卷'
  if (status === 'draft') return '作答中'
  return '已评分'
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
    error.value = String(cause)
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
    error.value = String(cause)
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
    formError.value = '仅支持 PNG、JPG、WebP、GIF 图片'
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    formError.value = '单张图片不能超过 5 MB，请压缩后再试'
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
    formError.value = '请填写题目标题'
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
    flash(editingId.value ? '题目已更新' : '题目已新增')
  } catch (cause) {
    formError.value = String(cause)
  } finally {
    formBusy.value = false
  }
}

async function removeQuestion(item: QuestionItem) {
  const confirmed = await confirmDialog({
    title: `删除“${item.title}”？`,
    message: ['该题已有的作答与 AI 评分记录会一并删除，且不能恢复。'],
    confirmLabel: '删除题目',
    danger: true,
  })
  if (!confirmed) return
  try {
    await del(`/subjective/questions/${item.id}`)
    await load()
    flash('题目已删除')
  } catch (cause) {
    error.value = String(cause)
  }
}

// ---- import JSON (questions / answers / full) ------------------------------

const importOpen = ref(false)
const importTab = ref<ImportTab>('questions')
const importText = ref('')
const importFileName = ref('')
const importBusy = ref(false)
const importError = ref('')
const importResult = ref<any>(null)
const packageFileInput = ref<HTMLInputElement | null>(null)
const packageDraft = ref<any>(null)
const packageName = ref('')
const packageOverridePaper = ref(0)
const packageValidate = ref<any>(null)
const packageWarnings = ref<string[]>([])
const packageBusy = ref(false)

const importTabs: { key: ImportTab; label: string }[] = [
  { key: 'questions', label: '导入题目' },
  { key: 'answers', label: '导入答案 / 评分标准' },
  { key: 'full', label: '完整导入（题目+答案）' },
  { key: 'package', label: '整卷主观题格式包' },
]

function openImport(tab: ImportTab = 'questions') {
  importOpen.value = true
  selectImportTab(tab)
}

function selectImportTab(tab: ImportTab) {
  importTab.value = tab
  importError.value = ''
  importResult.value = null
  importFileName.value = ''
  importText.value = ''
  packageDraft.value = null
  packageName.value = ''
  packageValidate.value = null
  packageWarnings.value = []
  packageOverridePaper.value = 0
}

function closeImport() {
  if (importBusy.value || packageBusy.value) return
  importOpen.value = false
}

const templates: Record<Exclude<ImportTab, 'package'>, any> = {
  questions: {
    items: [{
      external_id: '2025-en1-translation',
      kind: 'translation',
      title: '2025 英语一 翻译',
      year: 2025,
      subject: '英语一',
      prompt: '英文原文……（可标注【1】…【5】画线句）',
      requirements: '将文中画线部分译成汉语，共 10 分。',
      max_score: 10,
      min_words: null,
      max_words: null,
      image_note: '',
      paper_year: 2025,
      paper_subject: '英语一',
    }],
  },
  answers: {
    items: [{
      external_id: '2025-en1-translation',
      reference_answer: '参考译文……',
      rubric: '按 5 个采分点：准确、完整、通顺，共 10 分。',
    }],
  },
  full: {
    items: [{
      external_id: '2025-en1-writing-a',
      kind: 'writing',
      title: '2025 英语一 小作文',
      year: 2025,
      subject: '英语一',
      prompt: 'Suppose you are ... write an email ...',
      requirements: '约 100 词，共 10 分。',
      max_score: 10,
      min_words: 80,
      max_words: 120,
      reference_answer: 'Dear ...',
      rubric: '内容完整、格式正确、语言准确。',
      image_note: '',
      paper_year: 2025,
      paper_subject: '英语一',
    }],
  },
}

function downloadJson(fileName: string, data: any) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.click()
  URL.revokeObjectURL(url)
}

function downloadImportTemplate() {
  if (importTab.value === 'package') {
    downloadJson('subjective-package-example.json', {
      schema_version: 1,
      paper: { year: 2025, subject: '英语一', title: '2025年考研英语一真题' },
      sections: [
        {
          kind: 'subjective', type: 'translation', subtype: '', title: '翻译',
          prompt: '英文原文……（可标注画线句）', requirements: '将画线部分译成汉语，共 10 分。',
          max_score: 10, min_words: null, max_words: null, sequence: 1,
          reference_answer: '参考译文……', rubric: '按采分点评分……', image: '', image_note: '',
        },
        {
          kind: 'subjective', type: 'writing', subtype: 'part_b', title: '大作文',
          prompt: 'Write an essay based on the picture...', requirements: '160–200 words.',
          max_score: 20, min_words: 160, max_words: 200, sequence: 3,
          reference_answer: '参考范文……', rubric: '内容、结构、语言、格式档次……',
          image: 'images/2025-writing-b.png', image_note: '图画说明（选填）',
        },
      ],
    })
    return
  }
  downloadJson(`subjective-${importTab.value}-template.json`, {
    mode: importTab.value,
    ...templates[importTab.value as Exclude<ImportTab, 'package'>],
  })
}

function chooseImportTextFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  importFileName.value = file.name
  const reader = new FileReader()
  reader.onload = () => { importText.value = String(reader.result || '') }
  reader.readAsText(file, 'utf-8')
}

async function submitJsonImport() {
  importError.value = ''
  importResult.value = null
  let parsed: any
  try {
    parsed = JSON.parse(importText.value.trim())
  } catch {
    importError.value = 'JSON 格式无法解析，请检查逗号、引号和括号是否完整'
    return
  }
  const items = Array.isArray(parsed) ? parsed : parsed?.items
  if (!Array.isArray(items) || !items.length) {
    importError.value = 'JSON 中需要包含非空的 items 数组'
    return
  }
  importBusy.value = true
  try {
    const result: any = await post('/subjective/import', {
      mode: importTab.value === 'full' ? 'full' : importTab.value,
      items,
    })
    importResult.value = result
    if (result.created || result.updated) await load()
    if (!result.failed?.length) importText.value = ''
  } catch (cause) {
    importError.value = String(cause)
  } finally {
    importBusy.value = false
  }
}

// ---- subjective package (manifest JSON or zip with images/) ----------------

function mimeFromPath(path: string) {
  const ext = path.split('.').pop()?.toLowerCase()
  if (ext === 'jpg' || ext === 'jpeg') return 'image/jpeg'
  if (ext === 'webp') return 'image/webp'
  if (ext === 'gif') return 'image/gif'
  return 'image/png'
}

async function normalizePackageManifest(manifest: any, zip?: JSZip) {
  if (!manifest || typeof manifest !== 'object') throw new Error('manifest 必须是一个 JSON 对象')
  const rawSections = Array.isArray(manifest.sections) ? manifest.sections : []
  if (!rawSections.length) throw new Error('manifest 中没有 sections')
  const warnings: string[] = []
  const paper = manifest.paper && typeof manifest.paper === 'object' ? { ...manifest.paper } : null
  const sections: any[] = []
  for (const raw of rawSections) {
    if (!raw || typeof raw !== 'object') continue
    const kind = String(raw.kind || 'subjective').toLowerCase()
    if (kind !== 'subjective') {
      warnings.push('已跳过非主观题 section；客观题请继续使用原题库导入')
      continue
    }
    const item: any = {
      kind: 'subjective',
      type: raw.type || '',
      subtype: raw.subtype || '',
      title: raw.title || '',
      prompt: raw.prompt || '',
      requirements: raw.requirements || '',
      reference_answer: raw.reference_answer || '',
      rubric: raw.rubric || '',
      max_score: raw.max_score ?? null,
      min_words: raw.min_words ?? null,
      max_words: raw.max_words ?? null,
      sequence: raw.sequence ?? null,
      external_id: raw.external_id || '',
      image_note: raw.image_note || '',
      image_data_url: raw.image_data_url || null,
    }
    if (!item.image_data_url && raw.image) {
      const path = String(raw.image).replace(/^\.?\//, '')
      if (zip) {
        const entry = zip.file(path) || zip.file(path.replace(/^images\//, '')) || zip.file(path.split('/').pop() || '')
        if (entry) item.image_data_url = `data:${mimeFromPath(path)};base64,${await entry.async('base64')}`
        else warnings.push(`${item.title || '未命名题目'}：压缩包中未找到图片 ${path}`)
      } else {
        warnings.push(`${item.title || '未命名题目'}：JSON 中的 image 路径需要连同图片一起打包为 zip 才能读取`)
      }
    }
    sections.push(item)
  }
  return {
    payload: {
      paper_id: manifest.paper_id || manifest.paper?.paper_id || 0,
      paper,
      sections,
    },
    warnings,
  }
}

async function choosePackageFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  packageName.value = file.name
  importError.value = ''
  packageValidate.value = null
  packageWarnings.value = []
  try {
    let normalized
    if (/\.zip$/i.test(file.name)) {
      const zip = await JSZip.loadAsync(file)
      const manifestEntry = zip.file('manifest.json') || zip.file(/manifest\.json$/i)[0] || zip.file(/(^|\/)[^/]+\.json$/)[0]
      if (!manifestEntry) throw new Error('zip 中没有 manifest.json')
      const manifest = JSON.parse(await manifestEntry.async('string'))
      normalized = await normalizePackageManifest(manifest, zip)
    } else {
      const text = await file.text()
      normalized = await normalizePackageManifest(JSON.parse(text))
    }
    packageDraft.value = normalized.payload
    packageWarnings.value = normalized.warnings
    packageOverridePaper.value = 0
    if (!normalized.payload.sections.length) throw new Error('没有可导入的主观题')
  } catch (cause) {
    packageDraft.value = null
    importError.value = `格式包解析失败：${String(cause)}`
  }
}

function packagePayload() {
  const draft = packageDraft.value
  if (!draft) return null
  const payload = { ...draft }
  if (packageOverridePaper.value) payload.paper_id = Number(packageOverridePaper.value)
  return payload
}

async function validatePackage(showResult = true) {
  const payload = packagePayload()
  if (!payload) {
    importError.value = '请先选择格式包'
    return null
  }
  if (packageBusy.value) return null
  packageBusy.value = true
  importError.value = ''
  try {
    const result: any = await post('/subjective/package/validate', payload)
    packageValidate.value = result
    if (showResult && result.errors?.length) importError.value = result.errors.join('；')
    return result
  } catch (cause) {
    importError.value = String(cause)
    return null
  } finally {
    packageBusy.value = false
  }
}

async function importPackage() {
  const checked = packageValidate.value || await validatePackage(false)
  if (!checked) return
  if (checked.errors?.length) return
  packageBusy.value = true
  importError.value = ''
  try {
    const payload = packagePayload()
    const result: any = await post('/subjective/package/import', payload)
    importResult.value = {
      created: result.created,
      updated: result.updated,
      failed: [],
      package: true,
      paper: result.paper,
      warnings: result.warnings || [],
    }
    await load()
    packageDraft.value = null
    packageValidate.value = null
  } catch (cause) {
    importError.value = String(cause)
  } finally {
    packageBusy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page subjective-page">
    <header class="page-head">
      <div>
        <h1>主观题</h1>
        <p class="lead subjective-lead">管理作文与翻译题目、参考答案和评分标准，并绑定到现有客观题试卷。练习时会作为同一套试卷的一部分出现，由 AI 给出参考评分。</p>
      </div>
      <div class="subjective-head-actions">
        <button class="button secondary" type="button" @click="openImport('questions')"><Upload :size="17" />导入</button>
        <button class="button" type="button" @click="startCreate"><Plus :size="17" />新增题目</button>
      </div>
    </header>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="card subjective-notice" role="status">{{ notice }}</div>

    <div class="subjective-filter-row">
      <div class="subjective-tabs" role="group" aria-label="主观题题型筛选">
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
      <span class="subjective-filter-hint">未绑定试卷的主观题不会出现在整卷练习中</span>
    </div>

    <div v-if="loading" class="card empty">正在读取主观题…</div>

    <div v-else-if="!filteredQuestions.length" class="card empty subjective-empty">
      <span class="empty-icon" aria-hidden="true"><PenLine :size="24" /></span>
      <strong>{{ questions.length ? '当前筛选下没有主观题' : '还没有主观题' }}</strong>
      <p>可以手动新增一道作文或翻译题，或者导入题目 / 答案 / 视觉模型生成的整卷格式包。</p>
      <div class="subjective-empty-actions">
        <button class="button compact" type="button" @click="startCreate"><Plus :size="16" />新增题目</button>
        <button class="button secondary compact" type="button" @click="openImport('package')"><FileArchive :size="16" />导入格式包</button>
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
          <span class="subjective-kind" :class="item.kind">{{ item.kind_label }}</span>
          <span class="subjective-binding" :class="{ missing: !item.paper_id }">{{ item.paper_title || '未绑定试卷' }}</span>
          <span v-if="item.year" class="muted">{{ item.year }}<template v-if="item.subject"> · {{ item.subject }}</template></span>
        </div>
        <h2>{{ item.title }}</h2>
        <p class="subjective-card-prompt">{{ item.prompt ? item.prompt.slice(0, 150) + (item.prompt.length > 150 ? '…' : '') : '（未填写题干材料）' }}</p>
        <div class="subjective-card-meta">
          <span>满分 {{ formatScore(item.max_score) }}</span>
          <span v-if="wordsLabel(item)">{{ wordsLabel(item) }}</span>
          <span v-if="item.has_image">含配图</span>
          <span :class="{ 'is-missing': !item.has_reference }">参考答案{{ item.has_reference ? '已填写' : '缺失' }}</span>
          <span :class="{ 'is-missing': !item.has_rubric }">评分标准{{ item.has_rubric ? '已填写' : '缺失' }}</span>
          <span v-if="item.attempt_count">
            作答 {{ item.attempt_count }} 次
            <template v-if="item.latest_attempt?.status === 'graded'"> · 最近 {{ formatScore(item.latest_attempt.score) }}/{{ formatScore(item.latest_attempt.max_score) }}</template>
            <template v-else> · {{ statusText(item.latest_attempt?.status) }}</template>
          </span>
        </div>
        <div class="subjective-card-actions">
          <button class="button secondary compact" type="button" @click="editQuestion(item)"><Pencil :size="15" />编辑 / 绑定试卷</button>
          <button class="button ghost compact danger-text" type="button" @click="removeQuestion(item)"><Trash2 :size="15" />删除</button>
        </div>
      </article>
    </div>

    <!-- Create / edit dialog -->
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
          <div><h2 id="subjective-form-title">{{ editingId ? '编辑主观题' : '新增主观题' }}</h2></div>
          <button class="subjective-dialog-close" type="button" aria-label="关闭" @click="closeForm"><X :size="19" /></button>
        </header>
        <div class="app-dialog-body subjective-form">
          <div class="subjective-form-row">
            <div class="subjective-field">
              <span>题型</span>
              <div class="subjective-kind-switch" role="group" aria-label="题型">
                <button type="button" class="button compact" :class="form.kind === 'writing' ? '' : 'secondary'" @click="setKind('writing')">作文</button>
                <button type="button" class="button compact" :class="form.kind === 'translation' ? '' : 'secondary'" @click="setKind('translation')">翻译</button>
              </div>
            </div>
            <div class="subjective-field">
              <span>导入编号（选填，用于之后单独匹配答案或重复导入）</span>
              <input v-model.trim="form.external_id" maxlength="80" placeholder="例如 2025-en1-writing-b">
            </div>
          </div>

          <div class="subjective-form-row">
            <div class="subjective-field">
              <span>绑定试卷（绑定后会在该套卷子里一起作答）</span>
              <OptionSheet v-model="form.paper_id" :items="paperOptions" title="选择绑定的试卷" @update:model-value="applyPaperDefaults" />
            </div>
            <div class="subjective-form-row two">
              <label class="subjective-field">
                <span>顺序（数字小的先出现）</span>
                <input v-model.number="form.sequence" type="number" min="0" max="1000">
              </label>
              <label class="subjective-field">
                <span>年份（选填）</span>
                <input v-model.number="form.year" type="number" min="1990" max="2100" placeholder="例如 2025">
              </label>
            </div>
          </div>

          <label class="subjective-field">
            <span>标题 *</span>
            <input v-model="form.title" maxlength="200" placeholder="例如 2025 英语一 大作文">
          </label>

          <label class="subjective-field">
            <span>题目材料 / 题干 *</span>
            <textarea v-model="form.prompt" rows="5" maxlength="12000" placeholder="作文题目要求、材料或翻译原文……"></textarea>
          </label>

          <div class="subjective-form-row">
            <label class="subjective-field">
              <span>作答要求（词数、格式等）</span>
              <textarea v-model="form.requirements" rows="2" maxlength="4000" placeholder="例如 160–200 words；将画线部分译成汉语"></textarea>
            </label>
            <div class="subjective-form-row two">
              <label class="subjective-field">
                <span>满分 *</span>
                <input v-model.number="form.max_score" type="number" min="1" max="100" step="0.5">
              </label>
              <label class="subjective-field">
                <span>科目（选填）</span>
                <input v-model="form.subject" maxlength="60" placeholder="英语一">
              </label>
              <label class="subjective-field">
                <span>最少词数</span>
                <input v-model.number="form.min_words" type="number" min="0">
              </label>
              <label class="subjective-field">
                <span>最多词数</span>
                <input v-model.number="form.max_words" type="number" min="0">
              </label>
            </div>
          </div>

          <div class="subjective-field">
            <span>题目配图（选填；大作文的漫画 / 图表可以放在这里）</span>
            <div class="subjective-image-box">
              <img v-if="imagePreview" :src="imagePreview" alt="题目配图预览" class="subjective-image-preview">
              <div class="subjective-image-actions">
                <input ref="imageInput" class="subjective-hidden-input" type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="chooseImage">
                <button class="button secondary compact" type="button" @click="imageInput?.click()"><ImagePlus :size="16" />{{ imagePreview ? '更换图片' : '选择图片' }}</button>
                <button v-if="imagePreview" class="button ghost danger compact" type="button" @click="removeImage"><Trash2 :size="15" />移除图片</button>
                <span class="muted">PNG / JPG / WebP / GIF，不超过 5 MB</span>
              </div>
            </div>
          </div>

          <label class="subjective-field">
            <span>图片说明（选填，会写进 AI 判题 prompt，也帮助文字模型理解题目）</span>
            <input v-model="form.image_note" maxlength="2000" placeholder="例如：图画中一位年轻人站在岔路口……">
          </label>

          <label class="subjective-field">
            <span>参考答案 / 参考范文（会写进 AI 判题 prompt，作答时不会显示）</span>
            <textarea v-model="form.reference_answer" rows="4" maxlength="20000" placeholder="参考译文或参考范文……"></textarea>
          </label>

          <label class="subjective-field">
            <span>评分标准（会写进 AI 判题 prompt）</span>
            <textarea v-model="form.rubric" rows="4" maxlength="20000" placeholder="例如：满分 20 分，按内容、结构、语言、格式分档给分……"></textarea>
          </label>

          <p v-if="formError" class="error" role="alert">{{ formError }}</p>
        </div>
        <footer class="app-dialog-actions">
          <button class="button secondary" type="button" :disabled="formBusy" @click="closeForm">取消</button>
          <button class="button" type="button" :disabled="formBusy" @click="saveForm">{{ formBusy ? '正在保存…' : '保存题目' }}</button>
        </footer>
      </div>
    </section>

    <!-- Import dialog -->
    <section
      v-if="importOpen"
      class="app-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="subjective-import-title"
      @click.self="closeImport"
    >
      <div class="app-dialog subjective-dialog import-dialog">
        <header class="app-dialog-head subjective-dialog-head">
          <span class="app-dialog-icon"><Upload :size="22" /></span>
          <div><h2 id="subjective-import-title">导入主观题</h2></div>
          <button class="subjective-dialog-close" type="button" aria-label="关闭" @click="closeImport"><X :size="19" /></button>
        </header>
        <div class="app-dialog-body">
          <div class="import-tabs" role="tablist" aria-label="导入类型">
            <button
              v-for="item in importTabs"
              :key="item.key"
              type="button"
              role="tab"
              class="import-tab"
              :class="{ active: importTab === item.key }"
              :aria-selected="importTab === item.key"
              @click="selectImportTab(item.key)"
            >{{ item.label }}</button>
          </div>

          <template v-if="importTab !== 'package'">
            <p class="lead import-note">
              <template v-if="importTab === 'questions'">导入题目材料；参考答案和评分标准可以之后用「导入答案 / 评分标准」单独补充。可用 <code>external_id</code> 匹配，也可用 <code>paper_year + paper_subject</code> 绑定到已有试卷。</template>
              <template v-else-if="importTab === 'answers'">只更新已有题目的参考答案、评分标准或满分，按 <code>external_id</code> 或标题匹配。</template>
              <template v-else>题目、参考答案与评分标准一起导入。</template>
            </p>
            <div class="import-toolbar">
              <label class="button secondary compact import-file-button">
                <Upload :size="15" />选择 JSON 文件
                <input class="subjective-hidden-input" type="file" accept=".json,application/json,.txt" @change="chooseImportTextFile">
              </label>
              <span class="muted">{{ importFileName || '未选择文件，也可以直接粘贴 JSON' }}</span>
              <button class="button ghost compact" type="button" @click="downloadImportTemplate"><Download :size="15" />下载模板</button>
            </div>
            <textarea v-model="importText" class="import-json" rows="11" spellcheck="false" placeholder="粘贴 JSON，或点击上方选择 .json 文件"></textarea>
            <div v-if="importResult" class="import-result" role="status">
              <strong>新建 {{ importResult.created }} 题，更新 {{ importResult.updated }} 题</strong>
              <ul v-if="importResult.failed?.length" class="import-failed">
                <li v-for="failure in importResult.failed" :key="failure.index">第 {{ failure.index + 1 }} 项（{{ failure.external_id || failure.title || '未命名' }}）：{{ failure.error }}</li>
              </ul>
            </div>
            <p v-if="importError" class="error" role="alert">{{ importError }}</p>
          </template>

          <template v-else>
            <p class="lead import-note">上传视觉模型生成的 <strong>JSON</strong> 或 <strong>zip</strong>（<code>manifest.json</code> + <code>images/</code>）格式包。格式包会绑定到已有客观题试卷，作为该套试卷的主观题部分；先预览确认，再导入。</p>
            <div class="import-toolbar">
              <label class="button secondary compact import-file-button">
                <FileArchive :size="15" />选择 JSON / zip 格式包
                <input ref="packageFileInput" class="subjective-hidden-input" type="file" accept=".json,.zip,application/json,application/zip" @change="choosePackageFile">
              </label>
              <span class="muted">{{ packageName || '尚未选择格式包' }}</span>
              <button class="button ghost compact" type="button" @click="downloadImportTemplate"><Download :size="15" />下载示例</button>
            </div>
            <div v-if="packageWarnings.length" class="import-warnings" role="status">
              <strong>解析提示</strong>
              <ul><li v-for="(item, index) in packageWarnings" :key="'warn' + index">{{ item }}</li></ul>
            </div>
            <div v-if="packageDraft" class="package-preview">
              <div class="package-paper-row">
                <span>绑定到试卷</span>
                <OptionSheet v-model="packageOverridePaper" :items="paperOptions" title="选择要绑定的试卷（留空则按格式包内 paper 信息匹配）" @update:model-value="packageValidate = null" />
              </div>
              <p class="lead">格式包内试卷：{{ packageDraft.paper?.year || '—' }} · {{ packageDraft.paper?.subject || '—' }} · {{ packageDraft.paper?.title || '未填写标题（按年份+科目匹配）' }}</p>
              <div class="package-section-list">
                <div v-for="(section, index) in packageDraft.sections" :key="'sec' + index" class="package-section-row">
                  <img v-if="section.image_data_url" :src="section.image_data_url" alt="格式包配图预览">
                  <span class="subjective-kind" :class="section.type === 'translation' ? 'translation' : 'writing'">{{ section.type === 'translation' ? '翻译' : '作文' }}</span>
                  <strong>{{ section.title || '未命名题目' }}</strong>
                  <small class="muted">满分 {{ section.max_score ?? '—' }} · {{ section.reference_answer ? '有参考答案' : '缺参考答案' }} · {{ section.rubric ? '有评分标准' : '缺评分标准' }}{{ section.image_data_url ? ' · 已带配图' : '' }}</small>
                </div>
              </div>
              <div v-if="packageValidate" class="package-validated" role="status">
                <p><strong>校验通过</strong>：共 {{ packageValidate.summary.total }} 题，新建 {{ packageValidate.summary.new }} 题、更新 {{ packageValidate.summary.update }} 题；绑定试卷：{{ packageValidate.paper?.title }}。</p>
                <ul v-if="packageValidate.errors?.length" class="import-failed">
                  <li v-for="(item, index) in packageValidate.errors" :key="'err' + index">{{ item }}</li>
                </ul>
                <div v-if="packageValidate.warnings?.length" class="import-warnings">
                  <strong>提示</strong>
                  <ul><li v-for="(item, index) in packageValidate.warnings" :key="'pv' + index">{{ item }}</li></ul>
                </div>
              </div>
              <div class="package-actions">
                <button class="button secondary" type="button" :disabled="packageBusy" @click="validatePackage(true)">{{ packageBusy ? '校验中…' : '校验预览' }}</button>
                <button class="button" type="button" :disabled="packageBusy || !packageValidate || !!packageValidate.errors?.length" @click="importPackage">确认导入 {{ packageValidate?.summary?.total ?? '' }} 题</button>
              </div>
            </div>
            <div v-if="importResult?.package" class="import-result" role="status">
              <strong>已绑定到「{{ importResult.paper?.title }}」：新建 {{ importResult.created }} 题，更新 {{ importResult.updated }} 题。</strong>
              <ul v-if="importResult.warnings?.length" class="import-warnings"><li v-for="(item, index) in importResult.warnings" :key="'rw' + index">{{ item }}</li></ul>
            </div>
            <p v-if="importError" class="error" role="alert">{{ importError }}</p>
            <details class="import-help">
              <summary><Info :size="15" />格式包说明</summary>
              <p>JSON 示例：<code>{"schema_version":1,"paper":{"year":2025,"subject":"英语一","title":"2025年考研英语一真题"},"sections":[{"kind":"subjective","type":"writing","subtype":"part_b","title":"大作文","prompt":"...","requirements":"160–200 words","max_score":20,"reference_answer":"...","rubric":"...","sequence":3,"image":"images/writing-b.png","image_note":"..."}]}</code></p>
              <p>zip 示例：打包 <code>manifest.json</code> 与 <code>images/</code> 文件夹；section 的 <code>image</code> 填相对路径即可。当前格式包只接收主观题 sections，客观题请继续使用原有导入。</p>
            </details>
          </template>
        </div>
        <footer v-if="importTab !== 'package'" class="app-dialog-actions">
          <button class="button secondary" type="button" :disabled="importBusy" @click="closeImport">关闭</button>
          <button class="button" type="button" :disabled="importBusy || !importText.trim()" @click="submitJsonImport">{{ importBusy ? '导入中…' : '开始导入' }}</button>
        </footer>
        <footer v-else class="app-dialog-actions">
          <button class="button secondary" type="button" :disabled="packageBusy" @click="closeImport">关闭</button>
        </footer>
      </div>
    </section>
  </div>
</template>

<style scoped>
.subjective-lead { max-width: 760px; margin: 6px 0 0; color: var(--muted); font-size: .9rem; line-height: 1.7; }
.subjective-head-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.subjective-head-actions .button { min-height: 46px; padding: 9px 16px; gap: 7px; }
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
.subjective-empty p { max-width: 560px; margin: 0; color: var(--muted); font-size: .86rem; line-height: 1.75; }
.subjective-empty-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; }
.subjective-empty-actions .button { min-height: 44px; padding: 8px 16px; }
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
.import-dialog .app-dialog-body { gap: 12px; }
.import-tabs { display: flex; flex-wrap: wrap; gap: 2px 22px; border-bottom: 1px solid var(--line); }
.import-tab { position: relative; min-height: 42px; padding: 4px 0 10px; border: 0; background: transparent; color: var(--muted); font: inherit; font-size: .86rem; font-weight: 550; }
.import-tab.active { color: var(--primary); }
.import-tab.active::after { content: ""; position: absolute; right: 0; bottom: -1px; left: 0; height: 2px; background: var(--primary); }
.import-note { margin: 0; font-size: .82rem; line-height: 1.7; color: var(--muted); }
.import-note code, .import-help code { padding: 1px 5px; border-radius: 5px; background: var(--primary-faint); color: var(--ink-soft); font-size: .92em; overflow-wrap: anywhere; }
.import-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; font-size: .8rem; }
.import-file-button { position: relative; min-height: 44px; padding: 8px 14px; }
.import-toolbar .button { min-height: 40px; padding: 6px 12px; font-size: .82rem; }
.import-json { width: 100%; min-height: 200px; padding: 12px; border: 1px solid var(--line-strong); border-radius: 12px; background: var(--surface-raised); color: var(--ink); font-family: Consolas, "Cascadia Mono", monospace; font-size: .8rem; line-height: 1.6; resize: vertical; }
.import-json:focus { outline: 2px solid var(--primary); outline-offset: 1px; }
.import-result { display: grid; gap: 6px; padding: 10px 12px; border-radius: 10px; background: var(--primary-faint); color: var(--ink-soft); font-size: .84rem; line-height: 1.6; }
.import-failed, .import-warnings ul { margin: 4px 0 0; padding-left: 18px; color: var(--muted); font-size: .8rem; line-height: 1.65; }
.import-failed { color: var(--danger); }
.import-warnings { display: grid; gap: 3px; padding: 10px 12px; border-radius: 10px; background: var(--gold-soft); color: var(--ink-soft); font-size: .82rem; line-height: 1.6; }
.import-help { padding-top: 4px; color: var(--muted); font-size: .8rem; line-height: 1.7; }
.import-help summary { display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--ink-soft); font-weight: 550; }
.import-help p { margin: 8px 0 0; overflow-wrap: anywhere; }
.package-preview { display: grid; gap: 12px; padding: 14px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.package-paper-row { display: grid; gap: 6px; }
.package-paper-row > span { color: var(--muted); font-size: .78rem; font-weight: 550; }
.package-section-list { display: grid; gap: 8px; }
.package-section-row { display: grid; grid-template-columns: auto 1fr; align-items: center; gap: 3px 10px; padding: 9px 10px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); font-size: .82rem; }
.package-section-row img { grid-row: span 2; width: 56px; height: 44px; object-fit: cover; border-radius: 7px; border: 1px solid var(--line); }
.package-section-row strong { min-width: 0; overflow-wrap: anywhere; font-weight: 600; }
.package-section-row small { grid-column: 2; color: var(--muted); font-size: .76rem; }
.package-validated { display: grid; gap: 6px; padding: 10px 12px; border-radius: 10px; background: var(--primary-faint); font-size: .82rem; line-height: 1.65; }
.package-validated p { margin: 0; }
.package-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; }
.package-actions .button { min-height: 44px; padding: 8px 16px; font-size: .86rem; }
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
  .subjective-form-row.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (prefers-reduced-motion: reduce) {
  .subjective-card { transition: none; }
}
</style>
