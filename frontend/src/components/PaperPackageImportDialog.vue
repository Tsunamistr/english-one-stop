<script setup lang="ts">
import { Download, FileArchive, FileUp, Info, PackageOpen, RotateCcw, Sparkles, X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import JSZip from 'jszip'
import { api, get, post } from '../api'
import { confirmDialog } from '../platform/dialogs'
import { apiErrorText } from '../services/apiErrorText'
import { useUiLanguage } from '../services/uiLanguage'
import { readSession, writeSession } from '../services/storageKeys'
import OptionSheet from './OptionSheet.vue'

const { t } = useUiLanguage()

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
  cloze: 'Cloze', '完形填空': 'Cloze',
  reading: 'Reading', '阅读理解': 'Reading',
  part_b: 'Part B',
  listening: 'Listening', '听力': 'Listening',
  word_bank: 'Word bank', '选词填空': 'Word bank',
  paragraph_matching: 'Paragraph matching', '长篇匹配': 'Paragraph matching', '段落匹配': 'Paragraph matching',
  writing: 'Writing', '作文': 'Writing', essay: 'Writing',
  translation: 'Translation', '翻译': 'Translation', translate: 'Translation',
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
const aiStarting = ref(false)
const aiCommandBusy = ref(false)
const lastReadyJob = ref<any>(null)
const updateExisting = ref(false)
let aiPollTimer: number | null = null
let aiTickTimer: number | null = null
let aiPolling = false
const aiRunning = computed(() => aiStarting.value || ['queued', 'processing'].includes(String(aiJob.value?.status || '')))
const aiFileNames = computed(() => aiFiles.value.map(file => file.name).join(', '))
const aiAnswerNames = computed(() => aiAnswerFiles.value.map(file => file.name).join(', '))

const paperOptions = computed(() => [
  { value: 0, label: 'Match an existing paper from the package metadata' },
  ...papers.value.map(paper => ({ value: paper.id, label: `${paper.title} · ${paper.subjective_count} subjective` })),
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

function startAiTick(job: any) {
  if (aiTickTimer !== null) window.clearInterval(aiTickTimer)
  aiElapsed.value = Math.max(0, Math.floor(Number(job?.elapsed_seconds) || 0))
  aiTickTimer = window.setInterval(() => { aiElapsed.value += 1 }, 1000)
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
  aiStarting.value = false
  aiCommandBusy.value = false
  updateExisting.value = false
  overridePaperId.value = 0
  aiFiles.value = []
  aiAnswerFiles.value = []
  aiJob.value = null
  aiElapsed.value = 0
  lastReadyJob.value = null
  if (fileInput.value) fileInput.value.value = ''
  if (aiFileInput.value) aiFileInput.value.value = ''
  if (aiAnswerInput.value) aiAnswerInput.value.value = ''
}

function switchMode(mode: 'ai' | 'package') {
  if (busy.value || aiRunning.value || importMode.value === mode) return
  importMode.value = mode
  resetState()
  if (mode === 'ai') void reconnectAiJob()
}

function chooseAiFiles(event: Event) {
  const input = event.target as HTMLInputElement
  aiFiles.value = Array.from(input.files || [])
  input.value = ''
  aiJob.value = null
  lastReadyJob.value = null
  error.value = ''
  parseWarnings.value = []
  validateResult.value = null
  updateExisting.value = false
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
  aiJob.value = job
  const extracted = job?.result
  if (!extracted?.manifest) {
    error.value = t('AI recognition returned no result. Try again.', 'AI 识别没有返回结果，请重试。')
    return
  }
  try {
    const normalized = await normalizeManifest(extracted.manifest)
    if (!normalized.previews.length) throw new Error(t('The recognition result has no importable sections', '识别结果中没有可导入的 section'))
    packageDraft.value = normalized.draft
    previewSections.value = normalized.previews
    updateExisting.value = false
    parseWarnings.value = Array.from(new Set<string>([
      ...(Array.isArray(extracted.warnings) ? extracted.warnings : []),
      ...normalized.warnings,
    ]))
    packageName.value = aiFileNames.value || (Array.isArray(job?.files) ? job.files.join(', ') : '') || t('AI result', 'AI 识别结果')
    validateResult.value = null
    result.value = null
    error.value = ''
    await validatePackage(false)
  } catch (cause) {
    packageDraft.value = null
    previewSections.value = []
    error.value = t(`Could not read the AI result: ${apiErrorText(cause)}`, `无法读取 AI 识别结果：${apiErrorText(cause)}`)
  }
}

async function refreshAiJob(jobId = aiJob.value?.id) {
  if (!jobId || aiPolling) return
  aiPolling = true
  try {
    const job: any = await get(`/paper-packages/extractions/${jobId}`)
    aiJob.value = job
    error.value = ''
    if (job.status === 'ready') {
      await finishAiJob(job)
    } else if (job.status === 'failed' || job.status === 'cancelled') {
      stopAiTimers()
    }
  } catch (cause) {
    if ((cause as any)?.code === 'extraction_not_found') {
      stopAiTimers()
      aiJob.value = null
      lastReadyJob.value = null
      error.value = apiErrorText(cause)
    } else {
      // Keep polling through temporary network blips; the job itself is persisted.
      error.value = apiErrorText(cause)
    }
  } finally {
    aiPolling = false
  }
}

function pollAiJob(jobId: string) {
  if (aiPollTimer !== null) window.clearInterval(aiPollTimer)
  aiPollTimer = window.setInterval(() => { void refreshAiJob(jobId) }, 2000)
  void refreshAiJob(jobId)
}

function beginActiveJob(job: any) {
  aiJob.value = job
  startAiTick(job)
  pollAiJob(job.id)
}

const CONSUMED_KEY = 'consumed-extraction-jobs'

function consumedExtractionIds(): Set<string> {
  try {
    const parsed = JSON.parse(readSession(CONSUMED_KEY) || '[]')
    return new Set(Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === 'string') : [])
  } catch {
    return new Set()
  }
}

function markExtractionConsumed(jobId: string) {
  if (!jobId) return
  try {
    const ids = consumedExtractionIds()
    ids.add(jobId)
    writeSession(CONSUMED_KEY, JSON.stringify([...ids].slice(-20)))
  } catch {
    // Private-mode storage failures only lose this small UI convenience.
  }
}

async function reconnectAiJob() {
  try {
    const payload: any = await get('/paper-packages/extractions?limit=6')
    const jobs: any[] = Array.isArray(payload?.jobs) ? payload.jobs : []
    if (packageDraft.value || aiJob.value) return
    const active = jobs.find(job => ['queued', 'processing'].includes(String(job.status || '')))
    if (active) {
      importMode.value = 'ai'
      beginActiveJob(active)
      return
    }
    const consumed = consumedExtractionIds()
    const ready = jobs.find(job => job.status === 'ready' && !consumed.has(String(job.id || '')))
    lastReadyJob.value = ready || null
    const stopped = jobs.find(job => ['failed', 'cancelled'].includes(String(job.status || '')) && !consumed.has(String(job.id || '')))
    if (stopped) aiJob.value = stopped
  } catch {
    // Reconnecting is best-effort; a fresh upload still works.
  }
}

async function loadReadyJob() {
  if (lastReadyJob.value) await finishAiJob(lastReadyJob.value)
}

async function startAiExtraction() {
  if (busy.value || aiRunning.value) return
  if (!aiFiles.value.length) {
    error.value = t('Choose a paper PDF or page images first', '请先选择试卷 PDF 或页面图片')
    return
  }
  error.value = ''
  result.value = null
  validateResult.value = null
  updateExisting.value = false
  lastReadyJob.value = null
  packageDraft.value = null
  previewSections.value = []
  parseWarnings.value = []
  aiJob.value = null
  aiElapsed.value = 0
  const form = new FormData()
  for (const file of aiFiles.value) form.append('files', file)
  for (const file of aiAnswerFiles.value) form.append('answer_files', file)
  aiStarting.value = true
  try {
    const started: any = await api('/paper-packages/extractions', { method: 'POST', body: form })
    aiStarting.value = false
    aiJob.value = started
    if (started.status === 'ready') await finishAiJob(started)
    else beginActiveJob(started)
  } catch (cause) {
    aiStarting.value = false
    stopAiTimers()
    error.value = apiErrorText(cause)
  }
}

async function retryAiJob() {
  if (!aiJob.value?.id || aiRunning.value || aiCommandBusy.value) return
  aiCommandBusy.value = true
  error.value = ''
  try {
    const retried: any = await post(`/paper-packages/extractions/${aiJob.value.id}/retry`, {})
    aiCommandBusy.value = false
    if (retried.status === 'ready') await finishAiJob(retried)
    else beginActiveJob(retried)
  } catch (cause) {
    aiCommandBusy.value = false
    error.value = apiErrorText(cause)
  }
}

async function cancelAiJob() {
  if (!aiJob.value?.id || !aiRunning.value || aiCommandBusy.value) return
  aiCommandBusy.value = true
  error.value = ''
  try {
    const updated: any = await post(`/paper-packages/extractions/${aiJob.value.id}/cancel`, {})
    aiJob.value = updated
    if (['cancelled', 'failed', 'ready'].includes(String(updated.status || ''))) stopAiTimers()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    aiCommandBusy.value = false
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
    void reconnectAiJob()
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
  if (!manifest || typeof manifest !== 'object') throw new Error('manifest must be a JSON object')
  if (!Array.isArray(manifest.sections) || !manifest.sections.length) throw new Error('manifest needs a non-empty sections array')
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
      warnings.push(t(`${title || 'Untitled question'}: image paths are only readable from a zip package`, `${title || '未命名题目'}：图片路径只能从 zip 整卷包读取`))
      return null
    }
    const entry = zip.file(path) || zip.file(path.replace(/^images\//, '')) || zipEntries.find((item: any) => item.name.toLowerCase() === path.toLowerCase() || item.name.split('/').pop() === path.split('/').pop())
    if (!entry) {
      warnings.push(t(`${title || 'Untitled question'}: image not found in the package: ${path}`, `${title || '未命名题目'}：整卷包中未找到图片：${path}`))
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
        kind: 'objective', type: rawType, label: TYPE_LABELS[rawType] || rawType || 'Objective',
        title: titleBase || TYPE_LABELS[rawType] || 'Objective', raw: normalized,
        questionCount: normalized.questions.length,
      })
    } else if (kind === 'subjective') {
      let imageDataUrl = await resolveImage(raw, titleBase || 'Subjective')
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
        kind: 'subjective', type: rawType, label: TYPE_LABELS[rawType] || (rawType || 'Subjective'),
        title: titleBase || TYPE_LABELS[rawType] || 'Subjective', raw: item,
        hasImage: Boolean(imageDataUrl || raw.image_note), imageDataUrl: imageDataUrl || undefined,
        hasReference: Boolean(String(raw.reference_answer || '').trim()),
        hasRubric: Boolean(String(raw.rubric || '').trim()),
        maxScore: raw.max_score ?? null,
      })
    } else {
      warnings.push(`Section ${index + 1}: could not tell objective from subjective. Set kind or a valid type.`)
      sections.push({ ...raw })
      previews.push({ kind: 'unknown', type: rawType, label: rawType || 'Unknown type', title: titleBase || 'Untitled section', raw })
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
      if (!manifestEntry) throw new Error('No manifest.json found in the zip')
      normalized = await normalizeManifest(JSON.parse(await manifestEntry.async('string')), zip)
    } else if (/\.json$/i.test(file.name)) {
      normalized = await normalizeManifest(JSON.parse(await file.text()))
    } else {
      throw new Error('Only .json and .zip packages are supported')
    }
    packageDraft.value = normalized.draft
    previewSections.value = normalized.previews
    parseWarnings.value = normalized.warnings
    if (!normalized.previews.length) throw new Error('The package has no importable sections')
  } catch (cause) {
    packageDraft.value = null
    previewSections.value = []
    error.value = `Could not read the package: ${String(cause)}`
  } finally {
    busy.value = false
  }
}

function buildPayload() {
  const draft = packageDraft.value
  if (!draft) return null
  const payload: any = {
    schema_version: 1,
    paper: draft.paper,
    sections: draft.sections,
    update_existing: Boolean(updateExisting.value && hasObjectiveSections.value),
  }
  if (overridePaperId.value && !hasObjectiveSections.value) payload.paper_id = Number(overridePaperId.value)
  else if (draft.paper_id) payload.paper_id = Number(draft.paper_id)
  return payload
}

async function validatePackage(showErrors = true) {
  const payload = buildPayload()
  if (!payload) {
    error.value = t('Choose a paper pack first', '请先选择整卷包')
    return null
  }
  if (busy.value) return null
  busy.value = true
  error.value = ''
  result.value = null
  try {
    const checked: any = await post('/paper-packages/validate', payload)
    validateResult.value = checked
    if (showErrors && checked.errors?.length && !checked.conflict) error.value = checked.errors[0]
    return checked
  } catch (cause) {
    validateResult.value = null
    error.value = apiErrorText(cause)
    return null
  } finally {
    busy.value = false
  }
}

async function reviewUpdate() {
  updateExisting.value = true
  validateResult.value = null
  error.value = ''
  await validatePackage(false)
}

async function cancelUpdate() {
  updateExisting.value = false
  validateResult.value = null
  error.value = ''
  await validatePackage(false)
}

async function importPackage() {
  const checked = validateResult.value || await validatePackage(false)
  if (!checked) return
  if (checked.errors?.length) {
    error.value = checked.errors.join(t('; ', '；'))
    return
  }
  if (updateExisting.value && checked.summary?.mode === 'update') {
    const summary = checked.diff?.summary
    const detail = summary
      ? t(
          `Units: +${summary.units_added} added, ${summary.units_updated} updated, ${summary.units_removed} removed. Questions: +${summary.questions_added} added, ${summary.questions_updated} updated, ${summary.questions_removed} removed.`,
          `单元：新增 ${summary.units_added}、更新 ${summary.units_updated}、移除 ${summary.units_removed}；题目：新增 ${summary.questions_added}、更新 ${summary.questions_updated}、移除 ${summary.questions_removed}。`,
        )
      : ''
    const confirmed = await confirmDialog({
      title: t('Update this existing paper?', '更新这套已有试卷？'),
      message: [
        t(`“${checked.summary.paper?.title || ''}” already exists in the current question bank.`, `当前题库中已存在「${checked.summary.paper?.title || ''}」。`),
        detail,
        t('Matching units and questions keep their internal IDs and practice history. Removed questions lose their practice and mistake records.', '匹配的单元与题目会保留内部 ID 与练习记录；被移除的题目会连同练习与错题记录一并删除。'),
        t('A safety snapshot is saved to Local snapshots before the update so you can restore the previous state.', '更新前会自动在「本地快照」保存一份安全快照，可随时恢复更新前的状态。'),
      ],
      confirmLabel: t('Update existing paper', '更新已有试卷'),
      cancelLabel: t('Cancel', '取消'),
      danger: true,
    })
    if (!confirmed) return
  }
  busy.value = true
  error.value = ''
  try {
    const payload = buildPayload()
    const imported: any = await post('/paper-packages/import', payload)
    if (aiJob.value?.id && ['ready', 'failed', 'cancelled'].includes(String(aiJob.value.status || ''))) {
      markExtractionConsumed(String(aiJob.value.id))
    }
    result.value = imported
    emit('imported', imported)
    validateResult.value = null
    packageDraft.value = null
    previewSections.value = []
    packageName.value = ''
    updateExisting.value = false
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    busy.value = false
  }
}

function downloadExample() {
  const example = {
    schema_version: 1,
    paper: { year: 2025, subject: 'English I', title: '2025 Postgraduate English I (example)' },
    sections: [
      {
        kind: 'objective', type: 'cloze', subtype: '', title: 'Cloze', sequence: 1,
        directions: 'Read the following text. Choose the best word(s) for each numbered blank.',
        passage: 'Advances in technology are changing our lives. __(1)__ people communicate has changed. __(2)__ the way we learn is different.',
        questions: [
          { number: 1, stem: '', score: 0.5, answer: 'A', options: [{ key: 'A', content: 'How' }, { key: 'B', content: 'What' }, { key: 'C', content: 'When' }, { key: 'D', content: 'Where' }] },
          { number: 2, stem: '', score: 0.5, answer: 'B', options: [{ key: 'A', content: 'Instead' }, { key: 'B', content: 'Likewise' }, { key: 'C', content: 'However' }, { key: 'D', content: 'Otherwise' }] },
        ],
      },
      {
        kind: 'subjective', type: 'translation', subtype: '', title: 'Translation', sequence: 1,
        prompt: 'Translate the following passage into Chinese.', requirements: 'Translate the passage into Chinese. 10 points.',
        max_score: 10, reference_answer: 'Reference translation (replace with the real key).', rubric: 'Award marks for accuracy, completeness and fluency.',
      },
      {
        kind: 'subjective', type: 'writing', subtype: 'part_b', title: 'Writing B', sequence: 2,
        prompt: 'Write an essay of 160-200 words based on the picture.', requirements: '160–200 words. 20 points.',
        max_score: 20, min_words: 160, max_words: 200,
        reference_answer: 'Sample essay (replace with a real reference).', rubric: 'Band marks by content, structure, language and format.',
        image: 'images/writing.png', image_note: 'Image description (optional)',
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
        <div><h2 id="whole-package-title">{{ t('Import a paper pack', '导入整卷包') }}</h2><p>{{ t('AI recognition or direct package import — one preview, one publish', 'AI 识图识别或整卷包直接导入，统一预览与确认发布') }}</p></div>
        <button class="whole-package-close" type="button" :aria-label="t('Close paper pack import', '关闭整卷包导入')" :disabled="busy" @click="close"><X :size="19" /></button>
      </header>

      <div class="app-dialog-body whole-package-body">
        <div class="whole-package-mode-switch" role="tablist" :aria-label="t('Import method', '导入方式')">
          <button
            class="whole-package-mode" :class="{ active: importMode === 'ai' }" type="button" role="tab"
            :aria-selected="importMode === 'ai'" :disabled="busy || aiRunning" @click="switchMode('ai')"
          >
            <Sparkles :size="18" />
            <span><strong>{{ t('AI recognition', 'AI 识图识别') }}</strong><small>{{ t('PDF / page images → model reads the paper', 'PDF / 页面图片 → 模型识别整卷') }}</small></span>
          </button>
          <button
            class="whole-package-mode" :class="{ active: importMode === 'package' }" type="button" role="tab"
            :aria-selected="importMode === 'package'" :disabled="busy || aiRunning" @click="switchMode('package')"
          >
            <FileArchive :size="18" />
            <span><strong>{{ t('Direct package import', '整卷包直接导入') }}</strong><small>{{ t('Parsed JSON / zip or a project export', 'JSON / zip 或项目导出的整卷包') }}</small></span>
          </button>
        </div>

        <ol class="whole-package-steps" :aria-label="t('Import steps', '导入步骤')">
          <li>
            <span class="whole-package-step-number">1</span>
            <div>
              <strong>{{ importMode === 'ai' ? t('Add paper pages', '添加试卷页面') : t('Choose a package', '选择整卷包') }}</strong>
              <small>{{ importMode === 'ai' ? t('PDF or images · up to 30 pages / 80 MB', 'PDF 或图片 · 最多 30 页 / 80 MB') : t('JSON or zip · project export', 'JSON / zip · 项目导出包') }}</small>
            </div>
          </li>
          <li>
            <span class="whole-package-step-number">2</span>
            <div>
              <strong>{{ importMode === 'ai' ? t('AI reads the paper', 'AI 识别整卷') : t('Parse sections', '解析 sections') }}</strong>
              <small>{{ importMode === 'ai' ? t('Answers optional · usually 1–5 minutes', '答案可选 · 通常 1–5 分钟') : t('Objective and subjective content', '客观题与主观题内容') }}</small>
            </div>
          </li>
          <li>
            <span class="whole-package-step-number">3</span>
            <div>
              <strong>{{ t('Review & publish', '预览并发布') }}</strong>
              <small>{{ t('Nothing is saved before you confirm', '确认前不会写入正式题库') }}</small>
            </div>
          </li>
        </ol>

        <template v-if="importMode === 'ai' && !result">
          <div v-if="!packageDraft" class="whole-package-ai-upload">
            <div class="whole-package-upload-grid">
              <div class="whole-package-dropzone" :class="{ selected: aiFiles.length > 0 }">
                <span class="whole-package-drop-icon" aria-hidden="true"><FileUp :size="22" /></span>
                <div class="whole-package-drop-copy">
                  <strong>{{ aiFiles.length ? t(`${aiFiles.length} paper file${aiFiles.length === 1 ? '' : 's'} selected`, `已选择 ${aiFiles.length} 个试卷文件`) : t('Paper PDF or page images', '试卷 PDF 或页面图片') }}</strong>
                  <small>{{ aiFileNames || t('Text or scanned PDF, PNG, JPG, WEBP · images in page order', '文字型/扫描版 PDF、PNG、JPG、WEBP，多图按页序') }}</small>
                </div>
                <input ref="aiFileInput" class="whole-package-hidden-input whole-package-ai-input" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,application/pdf,image/png,image/jpeg,image/webp,image/gif" @change="chooseAiFiles">
                <button class="button secondary compact" type="button" :disabled="busy || aiRunning" @click="aiFileInput?.click()"><FileUp :size="15" />{{ aiFiles.length ? t('Change files', '更换文件') : t('Choose files', '选择文件') }}</button>
              </div>
              <div class="whole-package-answer-box" :class="{ selected: aiAnswerFiles.length > 0 }">
                <div class="whole-package-answer-copy">
                  <strong>{{ t('Answer files', '答案文件') }} <span>{{ t('Optional', '可选') }}</span></strong>
                  <small>{{ aiAnswerNames || t('Without answers, AI infers them — review carefully', '未提供时答案由 AI 推断，请重点核对') }}</small>
                </div>
                <input ref="aiAnswerInput" class="whole-package-hidden-input whole-package-ai-answer-input" type="file" multiple accept=".pdf,.doc,.docx,.txt,application/pdf,text/plain" @change="chooseAiAnswers">
                <button class="button ghost compact" type="button" :disabled="busy || aiRunning" @click="aiAnswerInput?.click()"><FileUp :size="15" />{{ aiAnswerFiles.length ? t('Change answers', '更换答案') : t('Add answers', '添加答案') }}</button>
              </div>
            </div>
            <div class="whole-package-ai-cta">
              <div class="whole-package-chips">
                <span>{{ t('Usually 1–5 min', '通常 1–5 分钟') }}</span>
                <span>{{ t('Progress saved on this device', '进度保存在本机') }}</span>
                <span>{{ t('Reconnects after refresh', '刷新后可重连') }}</span>
              </div>
              <button class="button whole-package-ai-start" type="button" :disabled="!aiFiles.length || busy || aiRunning" @click="startAiExtraction"><Sparkles :size="16" />{{ aiRunning ? t('Recognising…', '识别中…') : t('Start AI recognition', '开始 AI 识别') }}</button>
            </div>
          </div>

          <div v-if="lastReadyJob && !aiJob && !packageDraft" class="whole-package-ai-resume" role="status">
            <div>
              <strong>{{ t('A saved recognition result is ready', '有一份已保存的识别结果可用') }}</strong>
              <small>{{ t(`${(lastReadyJob.files || []).join(', ') || 'Saved job'} · ${lastReadyJob.model_name || ''} · ${lastReadyJob.stage || ''}`, `${(lastReadyJob.files || []).join('、') || '已保存任务'} · ${lastReadyJob.model_name || ''} · ${lastReadyJob.stage || ''}`) }}</small>
            </div>
            <div class="whole-package-ai-progress-actions">
              <button class="button secondary compact" type="button" :disabled="busy" @click="loadReadyJob"><RotateCcw :size="15" />{{ t('Load result', '载入结果') }}</button>
            </div>
          </div>

          <div v-if="aiRunning || ['failed', 'cancelled'].includes(String(aiJob?.status || ''))" class="whole-package-ai-progress" :class="{ failed: aiJob?.status === 'failed', cancelled: aiJob?.status === 'cancelled' }" role="status" aria-live="polite">
            <template v-if="aiRunning">
              <span class="whole-package-ai-spinner" aria-hidden="true"></span>
              <div>
                <strong>{{ aiJob?.cancel_requested ? t('Cancelling…', '正在取消…') : t(`AI is reading: ${aiJob?.stage || t('Preparing', '准备中')}`, `AI 正在识别：${aiJob?.stage || '准备中'}`) }}</strong>
                <small>{{ t(`${aiElapsed}s elapsed · ${aiJob?.profile_name || ''} / ${aiJob?.model_name || ''} · ${aiJob?.cancel_requested ? 'Finishing the current request before stopping.' : 'Progress is saved; you can refresh or reopen this dialog and reconnect.'}`, `已用 ${aiElapsed} 秒 · ${aiJob?.profile_name || ''} / ${aiJob?.model_name || ''} · ${aiJob?.cancel_requested ? '正在等待当前请求结束' : '进度已保存，可刷新或重新打开窗口继续连接'}`) }}</small>
              </div>
              <div class="whole-package-ai-progress-actions">
                <button class="button secondary compact" type="button" :disabled="aiCommandBusy || aiJob?.cancel_requested" @click="cancelAiJob"><X :size="15" />{{ aiJob?.cancel_requested ? t('Cancelling…', '正在取消…') : t('Cancel recognition', '取消识别') }}</button>
              </div>
            </template>
            <template v-else>
              <div>
                <strong>{{ aiJob?.status === 'cancelled' ? t('Recognition cancelled', '识别已取消') : t('Last recognition failed', '上一次识别失败') }}</strong>
                <small>{{ aiJob?.error || t('Unknown error', '未知错误') }}</small>
              </div>
              <div class="whole-package-ai-progress-actions">
                <button class="button secondary compact" type="button" :disabled="aiCommandBusy || busy" @click="retryAiJob"><RotateCcw :size="15" />{{ t('Retry recognition', '重新识别') }}</button>
              </div>
            </template>
          </div>
        </template>

        <div v-if="importMode === 'package' && !result" class="whole-package-package-upload">
          <div class="whole-package-dropzone" :class="{ selected: Boolean(packageName) }">
            <span class="whole-package-drop-icon" aria-hidden="true"><FileArchive :size="22" /></span>
            <div class="whole-package-drop-copy">
              <strong>{{ packageName || t('JSON / zip package', 'JSON / zip 整卷包') }}</strong>
              <small>{{ packageName ? t('Ready to parse and preview', '可开始解析并预览') : t('manifest.json + images/, or a project export', 'manifest.json + images/，或项目导出的整卷包') }}</small>
            </div>
            <input ref="fileInput" class="whole-package-hidden-input whole-package-package-input" type="file" accept=".json,.zip,application/json,application/zip" @change="chooseFile">
            <div class="whole-package-drop-actions">
              <button class="button secondary compact" type="button" :disabled="busy" @click="fileInput?.click()"><FileArchive :size="15" />{{ packageName ? t('Change package', '更换整卷包') : t('Choose package', '选择整卷包') }}</button>
              <button class="button ghost compact" type="button" :disabled="busy" @click="downloadExample"><Download :size="15" />{{ t('Example', '下载示例') }}</button>
            </div>
          </div>
          <div class="whole-package-chips">
            <span>{{ t('JSON / ZIP', 'JSON / ZIP') }}</span>
            <span>{{ t('Objective + subjective', '客观题 + 主观题') }}</span>
            <span>{{ t('Preview before import', '校验预览后再导入') }}</span>
          </div>
        </div>

        <div v-if="parseWarnings.length" class="whole-package-warnings" role="status">
          <strong>{{ t('Notes', '说明') }}</strong>
          <ul><li v-for="(item, index) in parseWarnings" :key="'pw' + index">{{ item }}</li></ul>
        </div>

        <template v-if="packageDraft && !result">
          <div class="whole-package-preview">
            <div class="whole-package-target">
              <span class="whole-package-target-label">{{ t('Package paper', '整卷包试卷') }}</span>
              <span>{{ packageDraft.paper?.year ?? '—' }} · {{ packageDraft.paper?.subject ?? '—' }} · {{ packageDraft.paper?.title || t('No title (subjective-only packages match by year + subject)', '未填写标题（仅主观题包按年份 + 科目匹配）') }}</span>
            </div>
            <div v-if="!hasObjectiveSections" class="whole-package-paper-row">
              <span>{{ t('Attach to an existing paper', '绑定已有试卷') }}</span>
              <OptionSheet v-model="overridePaperId" :items="paperOptions" :title="t('Choose the paper for this subjective package', '选择该主观题包绑定的试卷')" :disabled="busy" @update:model-value="validateResult = null" />
            </div>
            <div v-else class="whole-package-mode-hint-row">
              <p class="whole-package-mode-hint">
                {{ updateExisting
                  ? t('Review the changes below. Updating keeps matching unit and question IDs and preserves their practice history; removed items are deleted.', '请查看下方变更。更新会保留匹配单元与题目的内部 ID 及练习记录；被移除的条目会删除。')
                  : t('Contains objective sections: by default this publishes as a new paper (objective + subjective in one import). If a matching paper already exists, you can review an explicit update instead.', '包含客观题 section：默认作为新试卷发布（客观题与主观题一次导入）。如果已存在相同试卷，可在校验后明确选择更新已有试卷。') }}
              </p>
              <button v-if="updateExisting" class="button ghost compact" type="button" :disabled="busy" @click="cancelUpdate">{{ t('Cancel update', '取消更新') }}</button>
            </div>

            <div class="whole-package-section-list">
              <div v-for="(section, index) in previewSections" :key="'sec' + index" class="whole-package-section-row">
                <img v-if="section.imageDataUrl" :src="section.imageDataUrl" :alt="t('Package image preview', '整卷包图片预览')">
                <span class="whole-package-kind" :class="section.kind">{{ section.kind === 'objective' ? t('Objective', '客观题') : section.kind === 'subjective' ? t('Subjective', '主观题') : t('Unknown', '未知') }}</span>
                <strong>{{ section.title }}</strong>
                <small>
                  {{ section.label }}
                  <template v-if="section.kind === 'objective'"> · {{ t(`${section.questionCount ?? 0} questions`, `${section.questionCount ?? 0} 题`) }}</template>
                  <template v-else-if="section.kind === 'subjective'"> · {{ section.maxScore ?? '—' }} {{ t('pts', '分') }} · {{ section.hasReference ? t('reference answer', '有参考答案') : t('no reference answer', '无参考答案') }} · {{ section.hasRubric ? t('rubric', '有评分标准') : t('no rubric', '无评分标准') }}{{ section.hasImage ? t(' · image / note', ' · 有配图/说明') : t(' · no image', ' · 无配图') }}</template>
                </small>
              </div>
            </div>

            <div v-if="validateResult?.conflict && validateResult.errors?.length && !updateExisting" class="whole-package-conflict" role="status">
              <div>
                <strong>{{ t('This paper already exists', '该试卷已存在') }}</strong>
                <p>{{ validateResult.conflict.existing?.year }} · {{ validateResult.conflict.existing?.subject }} · {{ validateResult.conflict.existing?.title }}</p>
                <small>{{ t('Review the differences and update it explicitly; matching question IDs and practice history are preserved. Importing as a new paper requires a different paper title in the package.', '可查看差异并明确更新已有试卷，匹配的题目 ID 与练习记录会保留。如需作为新试卷导入，请在整卷包中修改 paper.title。') }}</small>
              </div>
              <button class="button secondary" type="button" :disabled="busy || !validateResult.conflict.can_update" @click="reviewUpdate">{{ t('Review update', '查看更新差异') }}</button>
            </div>

            <div v-if="validateResult" class="whole-package-validation" :class="{ 'has-errors': validateResult.errors?.length }" role="status">
              <template v-if="validateResult.errors?.length">
                <strong>{{ t(`Validation failed (${validateResult.errors.length})`, `校验未通过（${validateResult.errors.length}）`) }}</strong>
                <ul><li v-for="(item, index) in validateResult.errors" :key="'err' + index">{{ item }}</li></ul>
              </template>
              <template v-else>
                <p class="whole-package-validation-title">
                  <strong>{{ t('Validation passed', '校验通过') }}</strong> · {{ validateResult.summary.mode === 'update' ? t('Update the existing paper', '更新已有试卷') : validateResult.summary.mode === 'new' ? t('New whole-paper import', '新试卷整卷导入') : t('Subjective questions attached to an existing paper', '主观题绑定到已有试卷') }}
                </p>
                <p v-if="validateResult.summary.paper" class="whole-package-validation-paper">
                  {{ validateResult.summary.paper.year }} · {{ validateResult.summary.paper.subject }} · {{ validateResult.summary.paper.title }}
                </p>
                <div class="whole-package-summary-grid">
                  <span><strong>{{ validateResult.summary.objective_units }}</strong> {{ t('objective units', '个客观题单元') }} / <strong>{{ validateResult.summary.objective_questions }}</strong> {{ t('objective questions', '道客观题') }}</span>
                  <span><strong>{{ validateResult.summary.subjective_total }}</strong> {{ t(`subjective (${validateResult.summary.translations} translation · ${validateResult.summary.writing} writing)`, `道主观题（翻译 ${validateResult.summary.translations} · 作文 ${validateResult.summary.writing}）`) }}</span>
                  <span v-if="validateResult.summary.mode === 'attach'">{{ t(`Subjective: ${validateResult.summary.new_subjective} new · ${validateResult.summary.update_subjective} updated`, `主观题：新增 ${validateResult.summary.new_subjective} · 更新 ${validateResult.summary.update_subjective}`) }}</span>
                  <span v-if="validateResult.summary.mode === 'update'">{{ t(`Subjective: +${validateResult.summary.new_subjective} · updated ${validateResult.summary.update_subjective}`, `主观题：新增 ${validateResult.summary.new_subjective} · 更新 ${validateResult.summary.update_subjective}`) }}</span>
                </div>
              </template>
              <div v-if="validateResult.warnings?.length" class="whole-package-warnings">
                <strong>{{ t('Notes', '说明') }}</strong>
                <ul><li v-for="(item, index) in validateResult.warnings" :key="'vw' + index">{{ item }}</li></ul>
              </div>
            </div>

            <div v-if="validateResult?.diff" class="whole-package-diff" role="status">
              <div class="whole-package-diff-head">
                <strong>{{ t('Changes to the existing paper', '已有试卷的变更') }}</strong>
                <span class="whole-package-diff-state" :class="{ changed: validateResult.diff.has_changes }">{{ validateResult.diff.has_changes ? t('Changes detected', '检测到变更') : t('No content changes', '内容无变化') }}</span>
              </div>
              <p v-if="!validateResult.diff.has_changes" class="whole-package-diff-empty">{{ t('The package matches the current paper. Importing will update timestamps only.', '整卷包内容与当前试卷一致，导入只会刷新更新时间。') }}</p>
              <template v-else>
                <p class="whole-package-diff-summary">
                  {{ t(`Units: +${validateResult.diff.summary.units_added} / updated ${validateResult.diff.summary.units_updated} / removed ${validateResult.diff.summary.units_removed} · Questions: +${validateResult.diff.summary.questions_added} / updated ${validateResult.diff.summary.questions_updated} / removed ${validateResult.diff.summary.questions_removed} · Subjective: +${validateResult.diff.subjective.new} / updated ${validateResult.diff.subjective.updated}`, `单元：新增 ${validateResult.diff.summary.units_added} / 更新 ${validateResult.diff.summary.units_updated} / 移除 ${validateResult.diff.summary.units_removed} · 题目：新增 ${validateResult.diff.summary.questions_added} / 更新 ${validateResult.diff.summary.questions_updated} / 移除 ${validateResult.diff.summary.questions_removed} · 主观题：新增 ${validateResult.diff.subjective.new} / 更新 ${validateResult.diff.subjective.updated}`) }}
                </p>
                <div class="whole-package-diff-units">
                  <div v-for="unit in validateResult.diff.units" :key="'du' + unit.sequence" class="whole-package-diff-unit" :class="`change-${unit.change}`">
                    <span class="whole-package-diff-badge">{{ unit.change === 'added' ? t('Added', '新增') : unit.change === 'removed' ? t('Removed', '移除') : unit.change === 'updated' ? t('Updated', '更新') : t('Unchanged', '未变化') }}</span>
                    <strong>{{ unit.sequence }}. {{ unit.title }}</strong>
                    <small v-if="unit.change !== 'unchanged'">
                      {{ t(`Questions: +${unit.questions.added} / updated ${unit.questions.updated} / removed ${unit.questions.removed}`, `题目：新增 ${unit.questions.added} / 更新 ${unit.questions.updated} / 移除 ${unit.questions.removed}`) }}
                      <template v-if="unit.fields.length"> · {{ t('changed fields', '变化字段') }}: {{ unit.fields.join(', ') }}</template>
                    </small>
                  </div>
                </div>
              </template>
            </div>

            <div class="whole-package-actions">
              <button class="button secondary" type="button" :disabled="busy" @click="validatePackage(true)">{{ busy ? t('Validating…', '校验中…') : t('Validate preview', '校验预览') }}</button>
              <button class="button" type="button" :disabled="busy || !validateResult || !!validateResult.errors?.length" @click="importPackage">
                {{ busy ? t('Importing…', '导入中…') : validateResult?.summary?.mode === 'update' ? t('Update existing paper', '更新已有试卷') : t(`Confirm import${validateResult?.summary ? ' (' + validateResult.summary.objective_units + ' objective units / ' + validateResult.summary.subjective_total + ' subjective)' : ''}`, `确认导入${validateResult?.summary ? '（客观题 ' + validateResult.summary.objective_units + ' 个单元 / 主观题 ' + validateResult.summary.subjective_total + ' 道）' : ''}`) }}
              </button>
            </div>
          </div>
        </template>

        <div v-if="result" class="whole-package-result" role="status">
          <strong>{{ result.mode === 'update' ? t(`Updated: ${result.paper?.title}`, `已更新：${result.paper?.title}`) : t(`Imported: ${result.paper?.title}`, `已导入：${result.paper?.title}`) }}</strong>
          <p v-if="result.mode === 'update'">
            {{ t(`Updated the existing paper in place. Questions: +${result.diff?.summary?.questions_added ?? 0} added / ${result.diff?.summary?.questions_updated ?? 0} updated / ${result.diff?.summary?.questions_removed ?? 0} removed. Subjective added: ${result.subjective_created ?? 0}, updated: ${result.subjective_updated ?? 0}.`, `已原地更新现有试卷。题目：新增 ${result.diff?.summary?.questions_added ?? 0} / 更新 ${result.diff?.summary?.questions_updated ?? 0} / 移除 ${result.diff?.summary?.questions_removed ?? 0}。主观题新增 ${result.subjective_created ?? 0} 道，更新 ${result.subjective_updated ?? 0} 道。`) }}
          </p>
          <p v-else>
            {{ result.mode === 'new' ? t('Created a new paper: ', '已新建试卷：') : t('Attached to the existing paper: ', '已绑定到已有试卷：') }}
            <template v-if="result.objective_units || result.objective_questions">{{ t(`objective ${result.objective_units} units / ${result.objective_questions} questions; `, `客观题 ${result.objective_units} 个单元 / ${result.objective_questions} 道题；`) }}</template>
            {{ t(`Subjective added: ${result.subjective_created ?? result.created ?? 0}`, `主观题新增：${result.subjective_created ?? result.created ?? 0}`) }}<template v-if="result.subjective_updated ?? result.updated">{{ t(`, updated ${result.subjective_updated ?? result.updated}`, `，更新 ${result.subjective_updated ?? result.updated}`) }}</template>{{ t('.', '。') }}
          </p>
          <p v-if="result.safety_backup" class="whole-package-safety">
            {{ t(`Safety snapshot saved as ${result.safety_backup}.`, `安全快照已保存为 ${result.safety_backup}。`) }}
          </p>
          <ul v-if="result.warnings?.length" class="whole-package-warnings-list">
            <li v-for="(item, index) in result.warnings" :key="'rw' + index">{{ item }}</li>
          </ul>
          <div class="whole-package-result-actions">
            <button class="button secondary" type="button" @click="resetState()">{{ t('Import another', '继续导入') }}</button>
            <button class="button" type="button" @click="close">{{ t('Done', '完成') }}</button>
          </div>
        </div>

        <p v-if="error" class="error whole-package-error" role="alert">{{ error }}</p>

        <details class="whole-package-help">
          <summary><Info :size="15" />{{ t('How it works & format guide', '使用说明与格式说明') }}</summary>
          <p>{{ t('AI recognition reads every page in the background, builds a standard draft and validates it. Progress is stored on this computer, so refreshing or restarting can reconnect. Nothing is published before you confirm the preview.', 'AI 识图会在后台读取每一页、生成标准草稿并校验。进度保存在本机，刷新或重启后可重新连接。确认预览前不会写入正式题库。') }}</p>
          <p>{{ t('A structured package is a zip (root manifest.json + images/) or a JSON file. Sections can mix objective types (Cloze, Reading, Part B…) and subjective types (Translation, Writing). By default a whole-paper package creates a new paper; after validation you can review an explicit update to an existing paper. A subjective-only package attaches to an existing paper.', '整卷包是 zip（根目录 manifest.json + images/）或 JSON 文件。sections 可同时包含客观题（完形、阅读、Part B 等）与主观题（翻译、作文）。整卷默认新建试卷，校验后可明确选择更新已有试卷；仅含主观题的包会绑定已有试卷。') }}</p>
          <p>{{ t('Each item in sections needs kind (objective / subjective) and type. Objective types: cloze / reading / part_b / word_bank / paragraph_matching / listening; each question needs number, options, answer and optional score. Shared-candidate sections (e.g. Part B ordering/matching) put options at section level. Subjective types are writing / translation and may include prompt / requirements / reference_answer / rubric / max_score / min_words / max_words / image / image_note.', 'sections 中每一项都需要 kind（objective / subjective）与 type。客观题类型：cloze / reading / part_b / word_bank / paragraph_matching / listening；每题需要 number、options、answer，可选 score。共享候选题型（如 Part B 排序/匹配）把 options 放在 section 级。主观题类型为 writing / translation，可包含 prompt / requirements / reference_answer / rubric / max_score / min_words / max_words / image / image_note。') }}</p>
          <p>{{ t('Subjective image is a relative path such as images/writing.png. Reference answers and rubrics may be left blank and updated later with a subjective-only package using the same external_id or title.', '主观题 image 使用相对路径（如 images/writing.png）。参考答案与评分标准可留空，之后用以相同 external_id 或标题的主观题包更新。') }}</p>
        </details>
      </div>

      <footer class="app-dialog-actions whole-package-footer">
        <button class="button secondary" type="button" :disabled="busy" @click="close">{{ t('Close', '关闭') }}</button>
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
.whole-package-safety { padding: 7px 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink-soft); font-size: .78rem; overflow-wrap: anywhere; }
.whole-package-result-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; margin-top: 2px; }
.whole-package-result-actions .button { min-height: 42px; padding: 8px 15px; font-size: .84rem; }
.whole-package-error { margin: 0; color: var(--danger); font-size: .84rem; line-height: 1.65; }
.whole-package-help { padding-top: 3px; color: var(--muted); font-size: .8rem; line-height: 1.75; }
.whole-package-help summary { display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--ink-soft); font-weight: 550; }
.whole-package-help p { margin: 8px 0 0; overflow-wrap: anywhere; }
.whole-package-footer { padding: 13px 24px 16px; border-top: 1px solid var(--line); }
.whole-package-steps { display: flex; margin: 0; padding: 0; list-style: none; overflow: hidden; border: 1px solid var(--line); border-radius: 11px; background: var(--surface); }
.whole-package-steps > li { flex: 1 1 0; min-width: 0; display: flex; align-items: center; gap: 9px; padding: 9px 11px; border-right: 1px solid var(--line); }
.whole-package-steps > li:last-child { border-right: 0; }
.whole-package-step-number { display: inline-flex; align-items: center; justify-content: center; flex: 0 0 22px; width: 22px; height: 22px; border: 1px solid color-mix(in srgb, var(--primary) 26%, var(--line)); border-radius: 50%; background: var(--primary-faint); color: var(--primary); font-family: var(--font-ui); font-size: .7rem; font-weight: 700; font-variant-numeric: tabular-nums lining-nums; font-feature-settings: "tnum" 1, "lnum" 1; line-height: 1; text-align: center; }
.whole-package-steps > li > div { display: grid; gap: 1px; min-width: 0; }
.whole-package-steps strong { color: var(--ink); font-size: .79rem; font-weight: 600; line-height: 1.35; }
.whole-package-steps small { color: var(--muted); font-size: .71rem; line-height: 1.4; overflow-wrap: anywhere; }
.whole-package-upload-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 10px; align-items: stretch; }
.whole-package-package-upload { display: grid; gap: 9px; }
.whole-package-dropzone { display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; align-items: center; gap: 12px; min-width: 0; padding: 14px; border: 1px dashed var(--line-strong); border-radius: 13px; background: var(--surface); transition: border-color .18s ease, background-color .18s ease; }
.whole-package-dropzone:hover { border-color: color-mix(in srgb, var(--primary) 45%, var(--line-strong)); background: var(--primary-faint); }
.whole-package-dropzone.selected { border-style: solid; border-color: color-mix(in srgb, var(--primary) 34%, var(--line)); background: var(--primary-faint); }
.whole-package-drop-icon { width: 44px; height: 44px; display: grid; place-items: center; border-radius: 11px; background: var(--primary-soft); color: var(--primary); }
.whole-package-drop-copy { display: grid; gap: 3px; min-width: 0; }
.whole-package-drop-copy strong { color: var(--ink); font-family: var(--font-display); font-size: .88rem; font-weight: 600; line-height: 1.35; overflow-wrap: anywhere; }
.whole-package-drop-copy small { color: var(--muted); font-size: .76rem; line-height: 1.45; overflow-wrap: anywhere; }
.whole-package-drop-actions { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
.whole-package-dropzone .button.compact, .whole-package-answer-box .button.compact { min-height: 34px; padding: 6px 10px; font-size: .78rem; }
.whole-package-answer-box { display: flex; flex-direction: column; justify-content: space-between; gap: 10px; min-width: 0; padding: 13px 14px; border: 1px solid var(--line); border-radius: 13px; background: var(--bg-soft); }
.whole-package-answer-box.selected { border-color: color-mix(in srgb, var(--primary) 28%, var(--line)); background: var(--primary-faint); }
.whole-package-answer-copy { display: grid; gap: 4px; min-width: 0; }
.whole-package-answer-copy strong { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; color: var(--ink); font-size: .84rem; font-weight: 600; line-height: 1.35; }
.whole-package-answer-copy strong span { padding: 1px 6px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--muted); font-size: .67rem; font-weight: 550; line-height: 1.35; }
.whole-package-answer-copy small { color: var(--muted); font-size: .76rem; line-height: 1.5; overflow-wrap: anywhere; }
.whole-package-answer-box .button { align-self: flex-start; }
.whole-package-ai-cta { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px 14px; margin-top: 11px; }
.whole-package-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.whole-package-chips > span { padding: 4px 9px; border-radius: 999px; background: var(--bg-soft); color: var(--muted); font-size: .72rem; font-weight: 500; line-height: 1.4; }
.whole-package-ai-cta .whole-package-ai-start { margin-left: 0; min-height: 42px; padding: 8px 16px; font-size: .85rem; }
.whole-package-help { padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--bg-soft); color: var(--muted); font-size: .79rem; line-height: 1.7; }
.whole-package-help[open] { background: var(--surface); }
.whole-package-help summary { color: var(--ink-soft); font-weight: 600; }
.whole-package-help p { max-width: 72ch; text-wrap: pretty; }
@media (max-width: 720px) {
  .whole-package-head { padding: 16px 16px 12px; }
  .whole-package-body { padding: 14px 16px; }
  .whole-package-footer { padding: 10px 16px 14px; }
  .whole-package-mode-switch { grid-template-columns: 1fr; }
  .whole-package-steps { display: grid; grid-template-columns: 1fr; }
  .whole-package-steps > li { border-right: 0; border-bottom: 1px solid var(--line); }
  .whole-package-steps > li:last-child { border-bottom: 0; }
  .whole-package-upload-grid { grid-template-columns: 1fr; }
  .whole-package-dropzone { grid-template-columns: 40px minmax(0, 1fr); }
  .whole-package-dropzone > .button,
  .whole-package-dropzone > .whole-package-drop-actions { grid-column: 1 / -1; justify-content: flex-start; justify-self: start; }
  .whole-package-ai-start { margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .whole-package-toolbar .button, .whole-package-actions .button, .whole-package-result-actions .button { transition: none; }
  .whole-package-ai-spinner { animation: none; }
}

.whole-package-ai-resume { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 12px; padding: 11px 14px; border: 1px solid var(--line); border-radius: 11px; background: var(--primary-faint); font-size: .84rem; line-height: 1.55; }
.whole-package-ai-resume > div:first-child { flex: 1 1 280px; min-width: 0; display: grid; gap: 2px; }
.whole-package-ai-resume strong { color: var(--ink); font-weight: 600; }
.whole-package-ai-resume small { color: var(--muted); font-size: .77rem; overflow-wrap: anywhere; }
.whole-package-ai-progress { align-items: center; flex-wrap: wrap; }
.whole-package-ai-progress.cancelled { border-color: var(--line-strong); background: var(--bg-soft); }
.whole-package-ai-progress-actions { display: flex; align-items: center; gap: 8px; margin-left: auto; flex-wrap: wrap; }
.whole-package-ai-progress .button.compact { min-height: 36px; padding: 6px 11px; font-size: .8rem; }
.whole-package-ai-progress.failed .button.secondary { color: var(--ink); background: var(--surface); border-color: var(--line-strong); }
.whole-package-mode-hint-row { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 8px 12px; }
.whole-package-mode-hint-row .whole-package-mode-hint { flex: 1 1 320px; }
.whole-package-mode-hint-row .button { flex: none; min-height: 32px; padding: 5px 9px; font-size: .78rem; }
.whole-package-conflict { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px 14px; padding: 12px 13px; border: 1px solid color-mix(in srgb, var(--danger) 32%, var(--line)); border-radius: 10px; background: var(--danger-soft); font-size: .84rem; line-height: 1.55; }
.whole-package-conflict > div { flex: 1 1 360px; min-width: 0; display: grid; gap: 3px; }
.whole-package-conflict strong { color: var(--ink); font-weight: 600; }
.whole-package-conflict p { margin: 0; color: var(--ink-soft); font-weight: 550; overflow-wrap: anywhere; }
.whole-package-conflict small { color: var(--muted); font-size: .78rem; line-height: 1.55; }
.whole-package-conflict .button { flex: none; min-height: 36px; padding: 7px 12px; font-size: .8rem; }
.whole-package-diff { display: grid; gap: 9px; padding: 12px 13px; border: 1px solid var(--line); border-radius: 10px; background: var(--bg-soft); font-size: .84rem; line-height: 1.55; }
.whole-package-diff-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px 12px; }
.whole-package-diff-head strong { color: var(--ink); font-weight: 600; }
.whole-package-diff-state { padding: 3px 9px; border-radius: 999px; background: var(--surface); border: 1px solid var(--line); color: var(--muted); font-size: .72rem; font-weight: 600; white-space: nowrap; }
.whole-package-diff-state.changed { background: var(--primary-faint); border-color: color-mix(in srgb, var(--primary) 24%, var(--line)); color: var(--primary); }
.whole-package-diff-empty, .whole-package-diff-summary { margin: 0; color: var(--ink-soft); font-size: .8rem; overflow-wrap: anywhere; }
.whole-package-diff-units { display: grid; gap: 6px; }
.whole-package-diff-unit { display: flex; flex-wrap: wrap; align-items: center; gap: 5px 9px; padding: 9px 10px; border: 1px solid var(--line); border-radius: 9px; background: var(--surface); }
.whole-package-diff-unit > strong { color: var(--ink); font-size: .82rem; font-weight: 600; }
.whole-package-diff-unit > small { flex-basis: 100%; color: var(--muted); font-size: .75rem; line-height: 1.5; overflow-wrap: anywhere; }
.whole-package-diff-badge { padding: 2px 8px; border-radius: 999px; background: var(--bg-soft); color: var(--muted); font-size: .7rem; font-weight: 600; white-space: nowrap; }
.whole-package-diff-unit.change-added .whole-package-diff-badge { background: color-mix(in srgb, var(--success) 12%, transparent); color: var(--success); }
.whole-package-diff-unit.change-updated .whole-package-diff-badge { background: var(--primary-faint); color: var(--primary); }
.whole-package-diff-unit.change-removed .whole-package-diff-badge { background: var(--danger-soft); color: var(--danger); }
.whole-package-diff-unit.change-removed > strong { color: var(--muted); text-decoration: line-through; }
</style>
