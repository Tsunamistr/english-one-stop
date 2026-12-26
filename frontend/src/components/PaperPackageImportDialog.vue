<script setup lang="ts">
import { Download, FileArchive, FileUp, Info, PackageOpen, Sparkles, X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import JSZip from 'jszip'
import { api, get, post } from '../api'
import OptionSheet from './OptionSheet.vue'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ close: []; imported: [result: any] }>()

type PreviewSection = {
  kind: 'objective' | 'subjective' | 'unknown'
  type: string
  label: string
  title: string
  raw: Record<string, any>
  questionCount?: number
  hasImage?: boolean
  imageDataUrl?: string
  hasReference?: boolean
  hasRubric?: boolean
  maxScore?: number | null
}

const OBJECTIVE_TYPES = ['cloze', 'reading', 'part_b', 'listening', 'word_bank', 'paragraph_matching', '完形填空', '阅读理解', '听力', '选词填空', '长篇匹配', '段落匹配']
const SUBJECTIVE_TYPES = ['writing', 'translation', '作文', '翻译', 'essay', 'translate']
const TYPE_LABELS: Record<string, string> = {
  cloze: '完形填空', '完形填空': '完形填空',
  reading: '阅读理解', '阅读理解': '阅读理解',
  part_b: '阅读 Part B',
  listening: '听力', '听力': '听力',
  word_bank: '选词填空', '选词填空': '选词填空',
  paragraph_matching: '长篇匹配', '长篇匹配': '长篇匹配', '段落匹配': '长篇匹配',
  writing: '作文', '作文': '作文', essay: '作文',
  translation: '翻译', '翻译': '翻译', translate: '翻译',
}

const fileInput = ref<HTMLInputElement | null>(null)
const packageName = ref('')
const packageDraft = ref<{ paper_id?: number | null; paper?: Record<string, any> | null; sections: Record<string, any>[] } | null>(null)
const previewSections = ref<PreviewSection[]>([])
const parseWarnings = ref<string[]>([])
const validateResult = ref<any>(null)
const result = ref<any>(null)
const error = ref('')
const busy = ref(false)
const papers = ref<any[]>([])
const overridePaperId = ref(0)
const importMode = ref<'ai' | 'package'>('ai')
const aiFileInput = ref<HTMLInputElement | null>(null)
const aiAnswerInput = ref<HTMLInputElement | null>(null)
const aiFiles = ref<File[]>([])
const aiAnswerFiles = ref<File[]>([])
const aiJob = ref<any>(null)
const aiElapsed = ref(0)
let aiPollTimer: number | null = null
let aiTickTimer: number | null = null
let aiPolling = false
const aiRunning = computed(() => ['queued', 'processing'].includes(String(aiJob.value?.status || '')))
const aiFileNames = computed(() => aiFiles.value.map(file => file.name).join('、'))
const aiAnswerNames = computed(() => aiAnswerFiles.value.map(file => file.name).join('、'))

const paperOptions = computed(() => [
  { value: 0, label: '按格式包内 paper 信息自动匹配已有试卷' },
  ...papers.value.map(paper => ({ value: paper.id, label: `${paper.title} · 已有主观题 ${paper.subjective_count} 题` })),
])
const hasObjectiveSections = computed(() => previewSections.value.some(section => section.kind === 'objective'))
const totalPreview = computed(() => previewSections.value.length)

function stopAiTimers() {
  if (aiPollTimer !== null) {
    window.clearInterval(aiPollTimer)
    aiPollTimer = null
  }
  if (aiTickTimer !== null) {
    window.clearInterval(aiTickTimer)
    aiTickTimer = null
  }
  aiPolling = false
}

function resetState() {
  stopAiTimers()
  packageName.value = ''
  packageDraft.value = null
  previewSections.value = []
  parseWarnings.value = []
  validateResult.value = null
  result.value = null
  error.value = ''
  busy.value = false
  overridePaperId.value = 0
  aiFiles.value = []
  aiAnswerFiles.value = []
  aiJob.value = null
  aiElapsed.value = 0
  if (fileInput.value) fileInput.value.value = ''
  if (aiFileInput.value) aiFileInput.value.value = ''
  if (aiAnswerInput.value) aiAnswerInput.value.value = ''
}

function switchMode(mode: 'ai' | 'package') {
  if (busy.value || aiRunning.value || importMode.value === mode) return
  importMode.value = mode
  resetState()
}

function chooseAiFiles(event: Event) {
  const input = event.target as HTMLInputElement
  aiFiles.value = Array.from(input.files || [])
  input.value = ''
  aiJob.value = null
  error.value = ''
  parseWarnings.value = []
  validateResult.value = null
  result.value = null
  packageDraft.value = null
  previewSections.value = []
}

function chooseAiAnswers(event: Event) {
  const input = event.target as HTMLInputElement
  aiAnswerFiles.value = Array.from(input.files || [])
  input.value = ''
}

async function finishAiJob(job: any) {
  stopAiTimers()
  const extracted = job?.result
  if (!extracted?.manifest) {
    error.value = 'AI 识别结果为空，请重试'
    return
  }
  try {
    const normalized = await normalizeManifest(extracted.manifest)
    if (!normalized.previews.length) throw new Error('识别结果中没有可导入的 sections')
    packageDraft.value = normalized.draft
    previewSections.value = normalized.previews
    parseWarnings.value = Array.from(new Set<string>([
      ...(Array.isArray(extracted.warnings) ? extracted.warnings : []),
      ...normalized.warnings,
    ]))
    packageName.value = aiFileNames.value || 'AI 识别结果'
    validateResult.value = null
    result.value = null
    error.value = ''
    await validatePackage(false)
  } catch (cause) {
    packageDraft.value = null
    previewSections.value = []
    error.value = `AI 识别结果解析失败：${String(cause)}`
  }
}

function pollAiJob(jobId: string) {
  if (aiPollTimer !== null) window.clearInterval(aiPollTimer)
  aiPollTimer = window.setInterval(async () => {
    if (aiPolling) return
    aiPolling = true
    try {
      const job: any = await get(`/paper-packages/extractions/${jobId}`)
      aiJob.value = job
      if (job.status === 'ready') {
        await finishAiJob(job)
      } else if (job.status === 'failed') {
        stopAiTimers()
        error.value = `AI 识别失败：${job.error || '未知错误'}`
      }
    } catch (cause) {
      stopAiTimers()
      error.value = String(cause)
    } finally {
      aiPolling = false
    }
  }, 2000)
}

async function startAiExtraction() {
  if (busy.value || aiRunning.value) return
  if (!aiFiles.value.length) {
    error.value = '请先选择试卷 PDF 或页面图片'
    return
  }
  error.value = ''
  result.value = null
  validateResult.value = null
  packageDraft.value = null
  previewSections.value = []
  parseWarnings.value = []
  aiJob.value = null
  aiElapsed.value = 0
  const form = new FormData()
  for (const file of aiFiles.value) form.append('files', file)
  for (const file of aiAnswerFiles.value) form.append('answer_files', file)
  aiTickTimer = window.setInterval(() => { aiElapsed.value += 1 }, 1000)
  try {
    const started: any = await api('/paper-packages/extractions', { method: 'POST', body: form })
    aiJob.value = started
    if (started.status === 'ready') await finishAiJob(started)
    else pollAiJob(started.id)
  } catch (cause) {
    stopAiTimers()
    error.value = String(cause)
  }
}

onBeforeUnmount(stopAiTimers)

async function loadPapers() {
  try {
    const payload: any = await get('/subjective/papers')
    papers.value = payload.papers || []
  } catch {
    papers.value = []
  }
}

watch(() => props.visible, visible => {
  if (visible) {
    importMode.value = 'ai'
    resetState()
    void loadPapers()
  } else {
    stopAiTimers()
  }
})

function close() {
  if (busy.value) return
  stopAiTimers()
  emit('close')
}

function mimeFromPath(path: string) {
  const ext = path.split('.').pop()?.toLowerCase()
  if (ext === 'jpg' || ext === 'jpeg') return 'image/jpeg'
  if (ext === 'webp') return 'image/webp'
  if (ext === 'gif') return 'image/gif'
  return 'image/png'
}

function inferKind(raw: Record<string, any>) {
  const kind = String(raw.kind || '').trim().toLowerCase()
  if (kind === 'objective' || kind === '客观题') return 'objective'
  if (kind === 'subjective' || kind === '主观题') return 'subjective'
  const type = String(raw.type || raw.unit_type || '').trim().toLowerCase()
  if (OBJECTIVE_TYPES.includes(type)) return 'objective'
  if (SUBJECTIVE_TYPES.includes(type)) return 'subjective'
  return 'unknown'
}

function normalizeObjectiveRaw(raw: Record<string, any>) {
  const questions = Array.isArray(raw.questions) ? raw.questions.map((q: any) => ({
    number: q?.number,
    stem: q?.stem ?? q?.text ?? '',
    options: Array.isArray(q?.options) ? q.options : (Array.isArray(q?.choices) ? q.choices : undefined),
    answer: q?.answer ?? '',
    score: q?.score ?? null,
    metadata: q && typeof q.metadata === 'object' && q.metadata ? q.metadata : undefined,
  })) : []
  const sharedOptions = raw.options ?? raw.shared_options ?? raw.candidates
  return {
    kind: 'objective',
    type: raw.type ?? raw.unit_type ?? '',
    subtype: raw.subtype ?? '',
    title: raw.title ?? '',
    sequence: raw.sequence ?? null,
    passage: raw.passage ?? '',
    directions: raw.directions ?? '',
    shared_data: raw.shared_data && typeof raw.shared_data === 'object' ? raw.shared_data : undefined,
    options: Array.isArray(sharedOptions) ? sharedOptions : undefined,
    questions,
  }
}

async function normalizeManifest(manifest: any, zip?: JSZip) {
  if (!manifest || typeof manifest !== 'object') throw new Error('manifest 必须是一个 JSON 对象')
  if (!Array.isArray(manifest.sections) || !manifest.sections.length) throw new Error('manifest 中缺少非空的 sections 数组')
  const warnings: string[] = []
  const sections: Record<string, any>[] = []
  const previews: PreviewSection[] = []
  const zipEntries = zip ? Object.values(zip.files).filter((entry: any) => !entry.dir) : []
  async function resolveImage(raw: Record<string, any>, title: string): Promise<string | null> {
    if (typeof raw.image_data_url === 'string' && raw.image_data_url.startsWith('data:image/')) return raw.image_data_url
    if (typeof raw.image === 'string' && raw.image.startsWith('data:image/')) return raw.image
    const pathRaw = raw.image ?? raw.image_path ?? raw.image_file
    if (!pathRaw) return null
    const path = String(pathRaw).replace(/^\.?\//, '').replace(/^\/+/, '')
    if (!zip) {
      warnings.push(`${title || '未命名题目'}：image 路径需把图片一并打包为 zip 才能读取`)
      return null
    }
    const entry = zip.file(path) || zip.file(path.replace(/^images\//, '')) || zipEntries.find((item: any) => item.name.toLowerCase() === path.toLowerCase() || item.name.split('/').pop() === path.split('/').pop())
    if (!entry) {
      warnings.push(`${title || '未命名题目'}：压缩包中未找到图片 ${path}`)
      return null
    }
    return `data:${mimeFromPath(path)};base64,${await entry.async('base64')}`
  }

  for (let index = 0; index < manifest.sections.length; index++) {
    const raw = manifest.sections[index]
    if (!raw || typeof raw !== 'object') continue
    const kind = inferKind(raw)
    const rawType = String(raw.type || raw.unit_type || '').trim().toLowerCase()
    const titleBase = String(raw.title || '').trim()
    if (kind === 'objective') {
      const normalized = normalizeObjectiveRaw(raw)
      sections.push(normalized)
      previews.push({
        kind: 'objective', type: rawType, label: TYPE_LABELS[rawType] || rawType || '客观题',
        title: titleBase || TYPE_LABELS[rawType] || '客观题', raw: normalized,
        questionCount: normalized.questions.length,
      })
    } else if (kind === 'subjective') {
      let imageDataUrl = await resolveImage(raw, titleBase || '主观题')
      if (imageDataUrl) imageDataUrl = imageDataUrl
      const item: Record<string, any> = {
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
      }
      if (imageDataUrl) item.image_data_url = imageDataUrl
      sections.push(item)
      previews.push({
        kind: 'subjective', type: rawType, label: TYPE_LABELS[rawType] || (rawType || '主观题'),
        title: titleBase || TYPE_LABELS[rawType] || '主观题', raw: item,
        hasImage: Boolean(imageDataUrl || raw.image_note), imageDataUrl: imageDataUrl || undefined,
        hasReference: Boolean(String(raw.reference_answer || '').trim()),
        hasRubric: Boolean(String(raw.rubric || '').trim()),
        maxScore: raw.max_score ?? null,
      })
    } else {
      warnings.push(`第 ${index + 1} 个 section 无法判断是客观题还是主观题；请填写 kind 或正确的 type`)
      sections.push({ ...raw })
      previews.push({ kind: 'unknown', type: rawType, label: rawType || '未知题型', title: titleBase || '未命名 section', raw })
    }
  }
  return {
    draft: {
      paper_id: manifest.paper_id || manifest.paper?.paper_id || null,
      paper: manifest.paper && typeof manifest.paper === 'object' ? { ...manifest.paper } : null,
      sections,
    },
    previews,
    warnings,
  }
}

async function chooseFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  packageName.value = file.name
  error.value = ''
  validateResult.value = null
  result.value = null
  parseWarnings.value = []
  busy.value = true
  try {
    let normalized
    if (/\.zip$/i.test(file.name)) {
      const zip = await JSZip.loadAsync(file)
      const manifestEntry = zip.file('manifest.json') || zip.file(/manifest\.json$/i)[0] || zip.file(/(^|\/)[^/]+\.json$/)[0]
      if (!manifestEntry) throw new Error('zip 中没有 manifest.json')
      normalized = await normalizeManifest(JSON.parse(await manifestEntry.async('string')), zip)
    } else if (/\.json$/i.test(file.name)) {
      normalized = await normalizeManifest(JSON.parse(await file.text()))
    } else {
      throw new Error('仅支持 .json 或 .zip 格式包')
    }
    packageDraft.value = normalized.draft
    previewSections.value = normalized.previews
    parseWarnings.value = normalized.warnings
    if (!normalized.previews.length) throw new Error('格式包中没有可导入的 sections')
  } catch (cause) {
    packageDraft.value = null
    previewSections.value = []
    error.value = `格式包解析失败：${String(cause)}`
  } finally {
    busy.value = false
  }
}

function buildPayload() {
  const draft = packageDraft.value
  if (!draft) return null
  const payload: any = { schema_version: 1, paper: draft.paper, sections: draft.sections }
  if (overridePaperId.value && !hasObjectiveSections.value) payload.paper_id = Number(overridePaperId.value)
  else if (draft.paper_id) payload.paper_id = Number(draft.paper_id)
  return payload
}

async function validatePackage(showErrors = true) {
  const payload = buildPayload()
  if (!payload) {
    error.value = '请先选择整卷格式包'
    return null
  }
  if (busy.value) return null
  busy.value = true
  error.value = ''
  result.value = null
  try {
    const checked: any = await post('/paper-packages/validate', payload)
    validateResult.value = checked
    if (showErrors && checked.errors?.length) error.value = checked.errors[0]
    return checked
  } catch (cause) {
    validateResult.value = null
    error.value = String(cause)
    return null
  } finally {
    busy.value = false
  }
}

async function importPackage() {
  const checked = validateResult.value || await validatePackage(false)
  if (!checked) return
  if (checked.errors?.length) {
    error.value = checked.errors.join('；')
    return
  }
  busy.value = true
  error.value = ''
  try {
    const payload = buildPayload()
    const imported: any = await post('/paper-packages/import', payload)
    result.value = imported
    emit('imported', imported)
    validateResult.value = null
    packageDraft.value = null
    previewSections.value = []
    packageName.value = ''
  } catch (cause) {
    error.value = String(cause)
  } finally {
    busy.value = false
  }
}

function downloadExample() {
  const example = {
    schema_version: 1,
    paper: { year: 2025, subject: '英语一', title: '2025年考研英语一真题（示例）' },
    sections: [
      {
        kind: 'objective', type: 'cloze', subtype: '', title: '完形填空', sequence: 1,
        directions: 'Read the following text. Choose the best word(s) for each numbered blank.',
        passage: 'Advances in technology are changing our lives. __(1)__ people communicate has changed. __(2)__ the way we learn is different.',
        questions: [
          { number: 1, stem: '', score: 0.5, answer: 'A', options: [{ key: 'A', content: 'How' }, { key: 'B', content: 'What' }, { key: 'C', content: 'When' }, { key: 'D', content: 'Where' }] },
          { number: 2, stem: '', score: 0.5, answer: 'B', options: [{ key: 'A', content: 'Instead' }, { key: 'B', content: 'Likewise' }, { key: 'C', content: 'However' }, { key: 'D', content: 'Otherwise' }] },
        ],
      },
      {
        kind: 'subjective', type: 'translation', subtype: '', title: '翻译', sequence: 1,
        prompt: 'Translate the following passage into Chinese.', requirements: '将英文段落译成汉语。共 10 分。',
        max_score: 10, reference_answer: '参考译文（请替换为真实参考答案）', rubric: '准确、完整、通顺，按采分点给分。',
      },
      {
        kind: 'subjective', type: 'writing', subtype: 'part_b', title: '大作文', sequence: 2,
        prompt: 'Write an essay of 160-200 words based on the picture.', requirements: '160–200 words. 共 20 分。',
        max_score: 20, min_words: 160, max_words: 200,
        reference_answer: '参考范文（请替换为真实参考范文）', rubric: '按内容、结构、语言、格式分档给分。',
        image: 'images/writing.png', image_note: '图画说明（选填）',
      },
    ],
  }
  const blob = new Blob([JSON.stringify(example, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'whole-paper-package-example.json'
  link.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <section
    v-if="visible"
    class="app-overlay"
    role="dialog"
    aria-modal="true"
    aria-labelledby="whole-package-title"
    @click.self="close"
  >
    <div class="app-dialog whole-package-dialog">
      <header class="app-dialog-head whole-package-head">
        <span class="app-dialog-icon"><PackageOpen :size="23" /></span>
        <div><h2 id="whole-package-title">整卷导入</h2><p>AI 识图或直接导入格式包 · 一次预览、一次发布</p></div>
        <button class="whole-package-close" type="button" aria-label="关闭整卷导入" :disabled="busy" @click="close"><X :size="19" /></button>
      </header>

      <div class="app-dialog-body whole-package-body">
        <div class="whole-package-mode-switch" role="tablist" aria-label="整卷导入方式">
          <button
            class="whole-package-mode" :class="{ active: importMode === 'ai' }" type="button" role="tab"
            :aria-selected="importMode === 'ai'" :disabled="busy || aiRunning" @click="switchMode('ai')"
          >
            <Sparkles :size="18" />
            <span><strong>AI 识别导入</strong><small>PDF / 页面图片 → 识图生成格式包</small></span>
          </button>
          <button
            class="whole-package-mode" :class="{ active: importMode === 'package' }" type="button" role="tab"
            :aria-selected="importMode === 'package'" :disabled="busy || aiRunning" @click="switchMode('package')"
          >
            <FileArchive :size="18" />
            <span><strong>格式包直接导入</strong><small>AI 解析过的 JSON / zip 或项目导出文件</small></span>
          </button>
        </div>

        <p v-if="importMode === 'ai'" class="whole-package-note">
          上传试卷 <strong>PDF</strong> 或页面图片（可选答案文件）。AI 会在后台逐页识图并生成整卷格式包草稿，随后自动校验；你确认预览后再发布入库，识别结果不会直接写数据库。
        </p>
        <p v-else class="whole-package-note">
          上传视觉模型生成的 <strong>zip</strong>（<code>manifest.json</code> + <code>images/</code>）或 <strong>json</strong> 格式包。包里的 sections 可以同时包含
          <code>kind: "objective"</code>（完形、阅读、Part B 等）与 <code>kind: "subjective"</code>（翻译、作文）。整卷包一次发布新试卷；只含主观题的补全包可绑定到已有试卷。
        </p>

        <template v-if="importMode === 'ai' && !result">
          <div v-if="!packageDraft" class="whole-package-ai-upload">
            <div class="whole-package-ai-row">
              <input ref="aiFileInput" class="whole-package-hidden-input whole-package-ai-input" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,application/pdf,image/png,image/jpeg,image/webp,image/gif" @change="chooseAiFiles">
              <button class="button secondary" type="button" :disabled="busy || aiRunning" @click="aiFileInput?.click()"><FileUp :size="16" />选择试卷 PDF / 图片</button>
              <span class="whole-package-file-name">{{ aiFileNames || '尚未选择试卷文件' }}</span>
            </div>
            <div class="whole-package-ai-row">
              <input ref="aiAnswerInput" class="whole-package-hidden-input whole-package-ai-answer-input" type="file" multiple accept=".pdf,.doc,.docx,.txt,application/pdf,text/plain" @change="chooseAiAnswers">
              <button class="button ghost compact" type="button" :disabled="busy || aiRunning" @click="aiAnswerInput?.click()"><FileUp :size="15" />选择答案附件（可选）</button>
              <span class="whole-package-file-name">{{ aiAnswerNames || '未附答案文件：答案由 AI 推断，需重点核对' }}</span>
              <button class="button whole-package-ai-start" type="button" :disabled="!aiFiles.length || busy || aiRunning" @click="startAiExtraction"><Sparkles :size="16" />{{ aiRunning ? 'AI 识别中…' : (aiJob?.status === 'failed' ? '重新识别' : '开始 AI 识别') }}</button>
            </div>
            <p class="whole-package-ai-hint">支持文本型或扫描型 PDF 与页面图片，一次最多 30 页 / 80 MB；多张页面图片请按页码顺序选择。答案附件支持 PDF、DOC、DOCX、TXT。识别通常需要 1–5 分钟。</p>
          </div>
          <div v-if="aiRunning || (aiJob && aiJob.status === 'failed')" class="whole-package-ai-progress" :class="{ failed: aiJob?.status === 'failed' }" role="status" aria-live="polite">
            <template v-if="aiRunning">
              <span class="whole-package-ai-spinner" aria-hidden="true"></span>
              <div><strong>AI 正在识别：{{ aiJob?.stage || '准备中' }}</strong><small>已用时 {{ aiElapsed }} 秒 · {{ aiJob?.profile_name }} / {{ aiJob?.model_name }} · 请保持页面打开</small></div>
            </template>
            <template v-else>
              <div><strong>上次识别失败</strong><small>{{ aiJob?.error || '未知错误' }}</small></div>
            </template>
          </div>
        </template>
        <div v-if="importMode === 'package' && !result" class="whole-package-toolbar">
          <input ref="fileInput" class="whole-package-hidden-input whole-package-package-input" type="file" accept=".json,.zip,application/json,application/zip" @change="chooseFile">
          <button class="button secondary" type="button" :disabled="busy" @click="fileInput?.click()"><FileArchive :size="16" />选择 JSON / zip 格式包</button>
          <span class="whole-package-file-name">{{ packageName || '尚未选择格式包' }}</span>
          <button class="button ghost compact" type="button" :disabled="busy" @click="downloadExample"><Download :size="15" />下载格式示例</button>
        </div>

        <div v-if="parseWarnings.length" class="whole-package-warnings" role="status">
          <strong>解析提示</strong>
          <ul><li v-for="(item, index) in parseWarnings" :key="'pw' + index">{{ item }}</li></ul>
        </div>

        <template v-if="packageDraft && !result">
          <div class="whole-package-preview">
            <div class="whole-package-target">
              <span class="whole-package-target-label">格式包试卷</span>
              <span>{{ packageDraft.paper?.year ?? '—' }} · {{ packageDraft.paper?.subject ?? '—' }} · {{ packageDraft.paper?.title || '未填写标题（补全包按年份+科目匹配已有试卷）' }}</span>
            </div>
            <div v-if="!hasObjectiveSections" class="whole-package-paper-row">
              <span>绑定到已有试卷</span>
              <OptionSheet v-model="overridePaperId" :items="paperOptions" title="选择补全包要绑定的试卷" :disabled="busy" @update:model-value="validateResult = null" />
            </div>
            <p v-else class="whole-package-mode-hint">包含客观题 sections：将作为<strong>新试卷</strong>发布（客观题 + 主观题一次入库）；如只想给已有试卷补主观题，请移除客观题 sections。</p>

            <div class="whole-package-section-list">
              <div v-for="(section, index) in previewSections" :key="'sec' + index" class="whole-package-section-row">
                <img v-if="section.imageDataUrl" :src="section.imageDataUrl" alt="格式包配图预览">
                <span class="whole-package-kind" :class="section.kind">{{ section.kind === 'objective' ? '客观题' : section.kind === 'subjective' ? '主观题' : '未识别' }}</span>
                <strong>{{ section.title }}</strong>
                <small>
                  {{ section.label }}
                  <template v-if="section.kind === 'objective'"> · {{ section.questionCount ?? 0 }} 题</template>
                  <template v-else-if="section.kind === 'subjective'"> · 满分 {{ section.maxScore ?? '—' }} · {{ section.hasReference ? '有参考答案' : '缺参考答案' }} · {{ section.hasRubric ? '有评分标准' : '缺评分标准' }}{{ section.hasImage ? ' · 已带配图/说明' : ' · 无配图' }}</template>
                </small>
              </div>
            </div>

            <div v-if="validateResult" class="whole-package-validation" :class="{ 'has-errors': validateResult.errors?.length }" role="status">
              <template v-if="validateResult.errors?.length">
                <strong>校验未通过（{{ validateResult.errors.length }} 项）</strong>
                <ul><li v-for="(item, index) in validateResult.errors" :key="'err' + index">{{ item }}</li></ul>
              </template>
              <template v-else>
                <p class="whole-package-validation-title">
                  <strong>校验通过</strong> · {{ validateResult.summary.mode === 'new' ? '新试卷整卷导入' : '主观题补全到已有试卷' }}
                </p>
                <p v-if="validateResult.summary.paper" class="whole-package-validation-paper">
                  {{ validateResult.summary.paper.year }} · {{ validateResult.summary.paper.subject }} · {{ validateResult.summary.paper.title }}
                </p>
                <div class="whole-package-summary-grid">
                  <span><strong>{{ validateResult.summary.objective_units }}</strong> 个客观题单元 / <strong>{{ validateResult.summary.objective_questions }}</strong> 道客观题</span>
                  <span><strong>{{ validateResult.summary.subjective_total }}</strong> 道主观题（翻译 {{ validateResult.summary.translations }} · 作文 {{ validateResult.summary.writing }}）</span>
                  <span v-if="validateResult.summary.mode === 'attach'">主观题新建 {{ validateResult.summary.new_subjective }} · 更新 {{ validateResult.summary.update_subjective }}</span>
                </div>
              </template>
              <div v-if="validateResult.warnings?.length" class="whole-package-warnings">
                <strong>提示</strong>
                <ul><li v-for="(item, index) in validateResult.warnings" :key="'vw' + index">{{ item }}</li></ul>
              </div>
            </div>

            <div class="whole-package-actions">
              <button class="button secondary" type="button" :disabled="busy" @click="validatePackage(true)">{{ busy ? '校验中…' : '校验预览' }}</button>
              <button class="button" type="button" :disabled="busy || !validateResult || !!validateResult.errors?.length" @click="importPackage">
                {{ busy ? '正在导入…' : `确认导入${validateResult?.summary ? '（客观题 ' + validateResult.summary.objective_units + ' 单元 / 主观题 ' + validateResult.summary.subjective_total + ' 题）' : ''}` }}
              </button>
            </div>
          </div>
        </template>

        <div v-if="result" class="whole-package-result" role="status">
          <strong>导入完成：{{ result.paper?.title }}</strong>
          <p>
            {{ result.mode === 'new' ? '已新建整卷：' : '已补全到已有试卷：' }}
            <template v-if="result.objective_units || result.objective_questions">客观题 {{ result.objective_units }} 个单元 / {{ result.objective_questions }} 题；</template>
            主观题新建 {{ result.subjective_created ?? result.created ?? 0 }} 题<template v-if="result.subjective_updated ?? result.updated">，更新 {{ result.subjective_updated ?? result.updated }} 题</template>。
          </p>
          <ul v-if="result.warnings?.length" class="whole-package-warnings-list">
            <li v-for="(item, index) in result.warnings" :key="'rw' + index">{{ item }}</li>
          </ul>
          <div class="whole-package-result-actions">
            <button class="button secondary" type="button" @click="resetState()">继续导入</button>
            <button class="button" type="button" @click="close">完成</button>
          </div>
        </div>

        <p v-if="error" class="error whole-package-error" role="alert">{{ error }}</p>

        <details class="whole-package-help">
          <summary><Info :size="15" />格式说明</summary>
          <p>整卷包 <code>sections</code> 每项必填 <code>kind</code>（objective / subjective）和 <code>type</code>。客观题支持 <code>cloze / reading / part_b / word_bank / paragraph_matching / listening</code>，每题需要 <code>number</code>、<code>options</code>、<code>answer</code>、可选 <code>score</code>；共用候选题（如 Part B 排序/匹配）可在 section 级写 <code>options</code>。主观题 type 为 <code>writing / translation</code>，可包含 <code>prompt / requirements / reference_answer / rubric / max_score / min_words / max_words / image / image_note</code>。</p>
          <p>zip 示例：根目录 <code>manifest.json</code> + <code>images/</code>；主观题 section 的 <code>image</code> 填相对路径（如 <code>images/writing.png</code>）。参考答案和评分标准可先留空，之后再导入只含相同 <code>external_id</code> 或标题的主观题补全包更新。</p>
        </details>
      </div>

      <footer class="app-dialog-actions whole-package-footer">
        <button class="button secondary" type="button" :disabled="busy" @click="close">关闭</button>
      </footer>
    </div>
  </section>
</template>

<style scoped>
.whole-package-dialog { width: min(940px, 100%); max-height: min(92vh, 940px); padding: 0; gap: 0; overflow: hidden; }
.whole-package-head { padding: 20px 24px 14px; border-bottom: 1px solid var(--line); }
.whole-package-head > div { min-width: 0; }
.whole-package-head h2 { margin: 0; font-family: var(--font-display); font-size: 1.3rem; font-weight: 600; line-height: 1.4; }
.whole-package-head p { margin: 2px 0 0; color: var(--muted); font-size: .8rem; line-height: 1.5; }
.whole-package-close { display: grid; place-items: center; flex: none; width: 40px; height: 40px; margin-left: auto; border: 0; border-radius: 10px; background: transparent; color: var(--muted); }
.whole-package-close:hover:not(:disabled) { background: var(--primary-faint); color: var(--ink); }
.whole-package-body { padding: 18px 24px; overflow-y: auto; gap: 13px; }
.whole-package-mode-switch { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.whole-package-mode { display: flex; align-items: flex-start; gap: 10px; min-width: 0; padding: 11px 12px; border: 1px solid var(--line); border-radius: 11px; background: var(--surface); color: var(--ink-soft); text-align: left; transition: border-color .15s ease, background .15s ease, color .15s ease; }
.whole-package-mode:hover:not(:disabled) { border-color: var(--primary); }
.whole-package-mode.active { border-color: var(--primary); background: var(--primary-faint); color: var(--ink); }
.whole-package-mode:disabled { opacity: .68; cursor: not-allowed; }
.whole-package-mode > svg { flex: none; margin-top: 2px; color: var(--primary); }
.whole-package-mode > span { display: grid; gap: 2px; min-width: 0; }
.whole-package-mode strong { font-size: .86rem; font-weight: 600; line-height: 1.45; }
.whole-package-mode small { color: var(--muted); font-size: .74rem; line-height: 1.5; overflow-wrap: anywhere; }
.whole-package-ai-upload { display: grid; gap: 9px; }
.whole-package-ai-row { display: flex; flex-wrap: wrap; align-items: center; gap: 9px 12px; }
.whole-package-ai-row .button { min-height: 44px; padding: 8px 14px; font-size: .86rem; }
.whole-package-ai-row .button.compact { min-height: 40px; padding: 6px 10px; font-size: .82rem; }
.whole-package-ai-start { margin-left: auto; }
.whole-package-ai-hint { margin: 0; color: var(--muted); font-size: .78rem; line-height: 1.65; }
.whole-package-ai-progress { display: flex; align-items: flex-start; gap: 11px; padding: 12px 14px; border: 1px solid var(--line); border-radius: 11px; background: var(--surface-raised); color: var(--ink); font-size: .84rem; line-height: 1.6; }
.whole-package-ai-progress.failed { border-color: var(--danger); background: var(--danger-soft); }
.whole-package-ai-progress > div { display: grid; gap: 2px; min-width: 0; }
.whole-package-ai-progress strong { font-weight: 600; }
.whole-package-ai-progress small { color: var(--muted); font-size: .77rem; line-height: 1.55; overflow-wrap: anywhere; }
.whole-package-ai-spinner { flex: none; width: 18px; height: 18px; margin-top: 3px; border: 2px solid var(--line); border-top-color: var(--primary); border-radius: 50%; animation: whole-package-spin 1s linear infinite; }
@keyframes whole-package-spin { to { transform: rotate(360deg); } }
.whole-package-note { margin: 0; color: var(--muted); font-size: .84rem; line-height: 1.75; }
.whole-package-note code, .whole-package-help code { padding: 1px 5px; border-radius: 5px; background: var(--primary-faint); color: var(--ink-soft); font-size: .92em; }
.whole-package-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 9px 12px; }
.whole-package-toolbar .button { min-height: 44px; padding: 8px 14px; font-size: .86rem; }
.whole-package-toolbar .button.compact { min-height: 40px; padding: 6px 10px; font-size: .82rem; }
.whole-package-file-name { min-width: 0; color: var(--muted); font-size: .8rem; overflow-wrap: anywhere; }
.whole-package-hidden-input { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; overflow: hidden; }
.whole-package-warnings { display: grid; gap: 3px; padding: 10px 12px; border-radius: 10px; background: var(--gold-soft); color: var(--ink-soft); font-size: .82rem; line-height: 1.65; }
.whole-package-warnings ul, .whole-package-validation ul, .whole-package-warnings-list { margin: 3px 0 0; padding-left: 18px; }
.whole-package-preview { display: grid; gap: 12px; padding: 15px; border: 1px solid var(--line); border-radius: 13px; background: var(--surface); }
.whole-package-target { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 10px; font-size: .86rem; line-height: 1.6; color: var(--ink); }
.whole-package-target-label { color: var(--muted); font-size: .76rem; font-weight: 550; }
.whole-package-paper-row { display: grid; gap: 6px; }
.whole-package-paper-row > span { color: var(--muted); font-size: .78rem; font-weight: 550; }
.whole-package-mode-hint { margin: 0; color: var(--muted); font-size: .8rem; line-height: 1.65; }
.whole-package-mode-hint strong { color: var(--ink-soft); }
.whole-package-section-list { display: grid; gap: 7px; }
.whole-package-section-row { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 2px 10px; padding: 9px 11px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); font-size: .84rem; }
.whole-package-section-row img { grid-row: span 2; width: 58px; height: 42px; object-fit: cover; border: 1px solid var(--line); border-radius: 7px; }
.whole-package-section-row strong { min-width: 0; overflow-wrap: anywhere; font-weight: 600; }
.whole-package-section-row small { grid-column: 2; color: var(--muted); font-size: .77rem; line-height: 1.55; }
.whole-package-kind { justify-self: start; padding: 3px 9px; border-radius: 999px; background: var(--primary-faint); color: var(--primary); font-size: .72rem; font-weight: 600; white-space: nowrap; }
.whole-package-kind.objective { background: var(--apricot); color: #8a5f2e; }
.whole-package-kind.subjective { background: var(--primary-faint); color: var(--primary); }
.whole-package-kind.unknown { background: var(--danger-soft); color: var(--danger); }
.whole-package-validation { display: grid; gap: 6px; padding: 11px 13px; border-radius: 10px; background: var(--primary-faint); font-size: .84rem; line-height: 1.65; }
.whole-package-validation.has-errors { background: var(--danger-soft); }
.whole-package-validation-title { margin: 0; color: var(--ink); }
.whole-package-validation-paper { margin: 0; color: var(--ink-soft); }
.whole-package-summary-grid { display: flex; flex-wrap: wrap; gap: 5px 18px; color: var(--ink-soft); font-size: .82rem; }
.whole-package-summary-grid strong { color: var(--ink); }
.whole-package-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; }
.whole-package-actions .button { min-height: 44px; padding: 8px 16px; font-size: .86rem; }
.whole-package-result { display: grid; gap: 9px; padding: 16px; border: 1px solid var(--line); border-radius: 13px; background: var(--primary-faint); font-size: .86rem; line-height: 1.7; }
.whole-package-result > strong { color: var(--ink); font-family: var(--font-display); font-size: 1.08rem; font-weight: 600; }
.whole-package-result p { margin: 0; color: var(--ink-soft); }
.whole-package-warnings-list { color: var(--muted); font-size: .78rem; }
.whole-package-result-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; margin-top: 2px; }
.whole-package-result-actions .button { min-height: 42px; padding: 8px 15px; font-size: .84rem; }
.whole-package-error { margin: 0; color: var(--danger); font-size: .84rem; line-height: 1.65; }
.whole-package-help { padding-top: 3px; color: var(--muted); font-size: .8rem; line-height: 1.75; }
.whole-package-help summary { display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--ink-soft); font-weight: 550; }
.whole-package-help p { margin: 8px 0 0; overflow-wrap: anywhere; }
.whole-package-footer { padding: 13px 24px 16px; border-top: 1px solid var(--line); }
@media (max-width: 720px) {
  .whole-package-head { padding: 16px 16px 12px; }
  .whole-package-body { padding: 14px 16px; }
  .whole-package-footer { padding: 10px 16px 14px; }
  .whole-package-mode-switch { grid-template-columns: 1fr; }
  .whole-package-ai-start { margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .whole-package-toolbar .button, .whole-package-actions .button, .whole-package-result-actions .button { transition: none; }
  .whole-package-ai-spinner { animation: none; }
}
</style>
