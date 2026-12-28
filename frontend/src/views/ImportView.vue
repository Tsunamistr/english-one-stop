<script setup lang="ts">
import {
  ArrowLeft,
  AudioLines,
  History,
  Check,
  ChevronRight,
  Download,
  FileArchive,
  FileCheck2,
  FileKey2,
  FileUp,
  LibraryBig,
  Lock,
  PackageOpen,
  Paperclip,
  Pause,
  Play,
  RefreshCw,
  Save,
  Search,
  Settings,
  Sparkles,
  Trash2,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, onUnmounted, onActivated, onDeactivated, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, del, get, patch, post, put } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { confirmDialog, promptDialog } from '../platform/dialogs'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import PaperPackageImportDialog from '../components/PaperPackageImportDialog.vue'
import { loadQuestionBankProfiles, questionBankProfilesState } from '../services/questionBankProfiles'
import { useUiLanguage } from '../services/uiLanguage'
import {
  type LabelScope,
  type LabelStatus,
  loadQuestionLabelingStatus,
  pauseQuestionLabeling,
  questionLabelingState,
  startQuestionLabeling,
} from '../services/questionLabeling'

type QuestionLabel = {
  question_id: number
  number: number
  year: number
  unit_title: string
  content_review_required?: boolean | number
  primary_skill: string
  secondary_skills: string[]
  trap_types: string[]
  attention_points: string[]
  vocabulary_demand: 'low' | 'medium' | 'high'
  context_dependency: 'low' | 'medium' | 'high'
  grammar_dependency: 'low' | 'medium' | 'high'
  confidence: number
  locked: boolean
  user_edited: boolean
  model_name: string
  updated_at: string
}

const router = useRouter()
const route = useRoute()
const { t } = useUiLanguage()
type ImportSection = 'home' | 'document' | 'esq' | 'history' | 'labeling'
const sectionTitles = computed<Record<ImportSection, string>>(() => ({ home: t('Import', '导入题库'), document: t('Import from document', '从文档导入'), esq: t('Import ESQ bank', '导入 ESQ 题库'), history: t('Import history', '导入记录'), labeling: t('Smart labeling', '智能标注中心') }))
const sectionSubtitles = computed<Record<ImportSection, string>>(() => ({
  home: t('Bring in papers, ESQ packages or exports. Review everything before it joins your library.', '导入试卷、ESQ 题库包或导出包，所有内容在批准入库前都可以先校对。'),
  document: t('Upload a Word or PDF paper with optional answer key and listening audio, then review the structured draft.', '上传 Word 或 PDF 试卷，可附带答案与听力附件，解析完成后逐项校对结构化草稿。'),
  esq: t('Upload an ESQ package, check the preview and resolve year conflicts before publishing.', '上传 ESQ 题库包，先预览内容并处理年份冲突，再发布到本地题库。'),
  history: t('Reopen any import draft for editing, start smart labeling or remove drafts you no longer need.', '可重新打开任意导入草稿继续校对、开始智能标注，或删除不再需要的草稿。'),
  labeling: t('Run model labeling after a paper is published. Locked manual labels are never overwritten.', '题库批准入库后再启动模型标注；已锁定的人工标签不会被覆盖。'),
}))
const sectionIcons = { home: FileUp, document: FileUp, esq: FileArchive, history: History, labeling: Sparkles } as const
const section = computed<ImportSection>(() => {
  const value = String(route.query.section || '')
  return ['document', 'esq', 'history', 'labeling'].includes(value) ? value as ImportSection : 'home'
})
function goToSection(value: ImportSection) {
  if (busy.value) return
  const query = { ...route.query }
  delete query.esqImportId
  if (value === 'home') delete query.section
  else query.section = value
  void router.push({ path: route.path, query })
}
function openLabelingCenter() {
  if (busy.value) return
  if (!questionLabelingState.isRunning && !questionLabelingState.isPausing) labelScopeMode.value = 'all'
  goToSection('labeling')
}
watch(section, async value => {
  await nextTick()
  window.scrollTo({ top: 0, behavior: 'instant' })
  if (value === 'labeling') await loadSelectedLabelStatus()
})
const jobs = ref<any[]>([])
const current = ref<any>(null)
const selectedFile = ref<File | null>(null)
const selectedAnswerFiles = ref<File[]>([])
const selectedAudioFiles = ref<File[]>([])
const useModelAssist = ref(true)
const modelAssistRewrite = ref(false)
const importConfirmOpen = ref(false)
const assistDialogOpen = ref(false)
const assistError = ref('')
const assistBusy = ref(false)
const showModelSelector = ref(false)
const selectorModels = ref<any[]>([])
const selectedModelKey = ref('')
const bulkAnswers = ref<Record<string, string>>({})
const busy = ref(false)
const publishStage = ref('')
const publishSeconds = ref(0)
let publishTimer: ReturnType<typeof setInterval> | undefined
let uploadTimer: number | undefined
const uploadStage = ref('')
const uploadElapsedSeconds = ref(0)
const error = ref('')
const notice = ref('')
const packageImportOpen = ref(false)
function onPaperPackageImported(result: any) {
  const title = result?.paper?.title || t('Paper', '试卷')
  if (result?.mode === 'update') {
    const summary = result?.diff?.summary || {}
    notice.value = t(`Updated existing paper “${title}”: +${summary.questions_added ?? 0} added / ${summary.questions_updated ?? 0} updated / ${summary.questions_removed ?? 0} removed questions; subjective added ${result?.subjective_created ?? 0}, updated ${result?.subjective_updated ?? 0}.`, `已更新已有试卷「${title}」：题目新增 ${summary.questions_added ?? 0} / 更新 ${summary.questions_updated ?? 0} / 移除 ${summary.questions_removed ?? 0}；主观题新建 ${result?.subjective_created ?? 0} 题、更新 ${result?.subjective_updated ?? 0} 题。`)
    return
  }
  notice.value = t(`Whole paper “${title}” imported: ${result?.objective_units || 0} objective units / ${result?.objective_questions || 0} questions; ${result?.subjective_created ?? 0} subjective questions added${result?.subjective_updated ? `, ${result.subjective_updated} updated` : ''}.`, `整卷「${title}」导入完成：客观题 ${result?.objective_units || 0} 个单元 / ${result?.objective_questions || 0} 题；主观题新建 ${result?.subjective_created ?? 0} 题${result?.subjective_updated ? `，更新 ${result.subjective_updated} 题` : ''}。`)
}
const aiInstructions = ref('')
const aiSuggestion = ref<any>(null)
const expandedEditorUnits = ref<Record<string, boolean>>({})
const esqJobs = ref<any[]>([])
const stagedEsqTasks = ref<any[]>([])
const esqCurrent = ref<any>(null)
const selectedEsqFile = ref<File | null>(null)
const esqResolutions = ref<Record<string, 'keep_existing' | 'replace_with_imported'>>({})
const importDestinationOpen = ref(false)
const pendingImportKind = ref<'document' | 'esq'>('document')
const importDestinationMode = ref<'new_profile' | 'existing_profile'>('new_profile')
const importProfileName = ref('')
const existingProfileId = ref(0)
const importDestinationError = ref('')
const labelScopeMode = ref('all')
const importLabelScope = ref<LabelScope | null>(null)
const overwriteUnlocked = ref(false)
const labelManagerOpen = ref(false)
const labelRows = ref<QuestionLabel[]>([])
const labelSearch = ref('')
const editingLabel = ref<QuestionLabel | null>(null)
const labelBusyQuestionId = ref<number | null>(null)
const labelPromptOpen = ref(false)
const labelPromptScope = ref<LabelScope | null>(null)
const labelPromptStatus = ref<LabelStatus | null>(null)
const labelPromptModel = ref('')
const labelPromptHasModel = ref(false)
const labelPromptBusy = ref(false)
const labelPromptError = ref('')
const importPageActive = ref(true)
let importActivatedOnce = false
let deferredLabelScope: LabelScope | null = null
onDeactivated(() => { importPageActive.value = false })
const labelLaterButton = ref<HTMLButtonElement | null>(null)
const targetProfileId = ref(0)
const esqDestinationName = computed(() => questionBankProfilesState.items.find(profile => Number(profile.id) === Number(esqCurrent.value?.profile_id))?.name || t('Unrecognized bank', '未识别题库'))
async function refreshImports() {
  try { await Promise.all([loadJobs(), loadEsqJobs(), loadStagedEsqTasks()]) }
  catch (cause) { error.value = String(cause) }
}
const recentImports = computed(() => [
  ...jobs.value.map(job => ({ kind: 'document', job })),
  ...esqJobs.value.map(job => ({ kind: 'esq', job })),
].sort((a, b) => String(b.job.created_at || '').localeCompare(String(a.job.created_at || '')) || Number(b.job.id) - Number(a.job.id)))
function importStatusText(status: string) {
  if (status === 'published') return t('Published', '已入库')
  if (status === 'draft' || status === 'ready') return t('Needs review', '待校对')
  if (status === 'preview') return t('Ready to publish', '待发布')
  if (status === 'failed') return t('Failed', '失败')
  if (status === 'processing') return t('Processing', '处理中')
  return status || t('Needs review', '待校对')
}
const draftReadOnly = computed(() => busy.value || current.value?.status === 'published')
const answerUnits = computed(() => current.value?.draft?.units || [])
const answerProgress = computed(() => {
  const questions = answerUnits.value.flatMap((unit: any) => unit.questions || [])
  return {
    completed: questions.filter((question: any) => String(current.value?.draft?.answers?.[question.number] || '').trim()).length,
    total: questions.length,
  }
})


function answerSourceLabel(value: unknown) {
  const raw = String(value ?? '').trim()
  if (!raw) return t('Not set', '未设置')
  const labels: Record<string, [string, string]> = {
    '模型辅助': ['Model-assisted', '模型辅助'],
    '人工录入': ['Manual entry', '人工录入'],
    'manual': ['Manual entry', '人工录入'],
    '未提供': ['Not provided', '未提供'],
    '试卷 Word 内置答案': ['Built into the paper Word file', '试卷 Word 内置答案'],
    '自动识别': ['Auto-recognized', '自动识别'],
  }
  const pair = labels[raw]
  return pair ? t(pair[0], pair[1]) : raw
}

function answerStatusText(draft: any) {
  const status = draft?.answer_status?.status
  if (status === 'confirmed') return t('Standard answers are confirmed', '标准答案已确认')
  if (status === 'parsed') return t('Answers were recognized — review and confirm them below', '已识别答案，请在下方校对并确认')
  return t('No reliable standard answers yet — fill them in below', '尚未识别到可靠答案，请在下方校对并补全')
}

async function loadJobs() { jobs.value = await get('/imports') }
function stagedTaskSize(bytes: number) {
  const value = Number(bytes || 0)
  if (value >= 1024 * 1024 * 1024) return (value / (1024 * 1024 * 1024)).toFixed(2) + ' GiB'
  if (value >= 1024 * 1024) return Math.round(value / (1024 * 1024)) + ' MiB'
  return Math.max(1, Math.round(value / 1024)) + ' KiB'
}
function stagedTaskPhase(task: any) {
  if (task.phase === 'incomplete') return t('Upload incomplete. Choose the original file again.', '上传未完成，请重新选择原文件')
  if (task.phase === 'parsing') return t('Parsing', '正在解析')
  if (task.phase === 'failed') return t('The previous parse failed and was not retried automatically.', '上次解析失败，未自动重试')
  if (task.ready) return t('Parsed successfully. You can continue creating the draft.', '已解析完成，可继续建立草稿')
  return t('Parsing incomplete', '解析未完成')
}
async function loadStagedEsqTasks() {
  try {
    const tasks = await get<any[]>('/question-banks/imports/staged')
    stagedEsqTasks.value = Array.isArray(tasks) ? tasks : []
  } catch { stagedEsqTasks.value = [] }
}
async function resumeStagedTask(task: any) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result: any = await post('/question-banks/imports/staged/resume', { stage_id: task.stage_id })
    await loadQuestionBankProfiles()
    esqCurrent.value = await get(`/question-banks/imports/${result.id}`)
    esqResolutions.value = {}
    notice.value = t('Continued parsing the bank package. Review the preview below before publishing.', '已继续解析该题库包，请在下方预览中确认发布')
    await Promise.all([loadEsqJobs(), loadStagedEsqTasks()])
  } catch (cause) { error.value = String(cause) }
  finally { busy.value = false }
}
async function discardStagedTask(task: any) {
  if (busy.value) return
  const confirmed = await confirmDialog({
    title: t(`Delete the incomplete staged task “${task.filename || ''}”?`, `删除未完成的暂存任务“${task.filename || ''}”？`),
    message: [
      t(`This removes the local staged copy of this bank package (${stagedTaskSize(task.archive_bytes)}).`, `将删除该题库包在本机的暂存副本（${stagedTaskSize(task.archive_bytes)}）。`),
      t('Already imported banks, vocabulary and practice history are unaffected.', '已经导入的题库、单词本和做题记录都不受影响。'),
    ],
    confirmLabel: t('Delete staged copy', '删除暂存副本'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  busy.value = true
  error.value = ''
  try {
    await post('/question-banks/imports/staged/discard', { stage_id: task.stage_id })
    notice.value = t('Staged copy deleted', '已删除该暂存副本')
    await loadStagedEsqTasks()
  } catch (cause) { error.value = String(cause) }
  finally { busy.value = false }
}

async function loadEsqJobs() { esqJobs.value = await get('/question-banks/imports') }

function allLabelScope(): LabelScope {
  return { kind: 'all', title: t('All question banks', '全部题库'), year: null, paperIds: [], questionBankProfileId: questionBankProfilesState.activeId }
}

function selectedLabelScope(): LabelScope {
  if (labelScopeMode.value === 'current' && importLabelScope.value) {
    return importLabelScope.value
  }
  if (labelScopeMode.value.startsWith('year:')) {
    const year = Number(labelScopeMode.value.slice(5))
    return { kind: 'year', title: t(`${year} question bank`, `${year} 年题库`), year, paperIds: [], questionBankProfileId: questionBankProfilesState.activeId }
  }
  return allLabelScope()
}

function labelScopeQuery(scope: LabelScope) {
  const query = new URLSearchParams()
  if (scope.questionBankProfileId > 0) query.set('question_bank_profile_id', String(scope.questionBankProfileId))
  if (scope.year !== null) query.set('year', String(scope.year))
  if (scope.paperIds.length) query.set('paper_ids', scope.paperIds.join(','))
  return query
}

async function loadSelectedLabelStatus() {
  try {
    await loadQuestionLabelingStatus(selectedLabelScope())
  } catch (cause) {
    questionLabelingState.error = t(`Could not load labeling progress: ${apiErrorText(cause)}`, `读取标注进度失败：${apiErrorText(cause)}`)
  }
}

function setImportLabelScope(scope: LabelScope) {
  importLabelScope.value = scope
  labelScopeMode.value = 'current'
}

async function prepareLabelPrompt(scope: LabelScope) {
  if (!importPageActive.value) { deferredLabelScope = scope; return }
  if (questionLabelingState.isRunning || questionLabelingState.isPausing) {
    notice.value = t(`“${questionLabelingState.scope?.title || 'current bank'}” is being labeled. Wait for it to finish or pause before starting another range.`, `“${questionLabelingState.scope?.title || '当前题库'}”正在智能标注，请等待完成或暂停后再启动其他范围。`)
    return
  }
  setImportLabelScope(scope)
  labelPromptScope.value = scope
  labelPromptOpen.value = true
  labelPromptBusy.value = true
  labelPromptError.value = ''
  labelPromptModel.value = ''
  labelPromptHasModel.value = false
  await nextTick()
  labelLaterButton.value?.focus()
  try {
    const [status, profiles] = await Promise.all([
      loadQuestionLabelingStatus(scope),
      get<any[]>('/ai/profiles'),
    ])
    const defaultProfile = profiles.find(profile => profile.is_default && profile.enabled)
    const defaultModel = String(defaultProfile?.default_model || '').trim()
    labelPromptStatus.value = status
    labelPromptHasModel.value = Boolean(defaultProfile && defaultModel)
    labelPromptModel.value = labelPromptHasModel.value
      ? `${defaultProfile.name} / ${defaultModel}`
      : ''
  } catch (cause) {
    labelPromptError.value = String(cause)
  } finally {
    labelPromptBusy.value = false
  }
}

async function beginPromptedLabeling() {
  const scope = labelPromptScope.value
  if (!scope) return
  if (!labelPromptHasModel.value) {
    labelPromptOpen.value = false
    await router.push('/settings/model')
    return
  }
  if (!labelPromptStatus.value?.remaining && !overwriteUnlocked.value) {
    labelPromptOpen.value = false
    notice.value = t(`${scope.title} already has complete smart labels; no need to call the model again.`, `${scope.title}已有完整智能标签，无需重复调用模型`)
    return
  }
  labelPromptOpen.value = false
  void startQuestionLabeling(scope, overwriteUnlocked.value)
}

function closeLabelPrompt() {
  labelPromptOpen.value = false
}

function paperIdsFromJob(job: any) {
  return (job?.published_paper_ids || [])
    .map((value: unknown) => Number(value))
    .filter((value: number) => Number.isInteger(value) && value > 0)
}

async function promptLabelingForJob(job: any) {
  const paperIds = paperIdsFromJob(job)
  if (!paperIds.length) return
  await prepareLabelPrompt({
    kind: 'papers',
    title: job.published_scope_title || job.filename || t('Imported question bank', '本次导入题库'),
    year: null,
    paperIds,
    questionBankProfileId: Number(job.profile_id || questionBankProfilesState.activeId),
  })
}

async function loadQuestionLabels() {
  const query = labelScopeQuery(selectedLabelScope())
  if (labelSearch.value.trim()) query.set('search', labelSearch.value.trim())
  query.set('limit', '120')
  try {
    labelRows.value = await get<QuestionLabel[]>(`/ai/question-labels?${query}`)
    labelManagerOpen.value = true
  } catch (cause) {
    questionLabelingState.error = String(cause)
  }
}

function editLabel(row: QuestionLabel) {
  editingLabel.value = {
    ...row,
    locked: true,
    secondary_skills: [...(row.secondary_skills || [])],
    trap_types: [...(row.trap_types || [])],
    attention_points: [...(row.attention_points || [])],
  }
}

function splitTags(value: string) {
  return value.split(/[，,；;\n]/).map(item => item.trim()).filter(Boolean)
}

async function saveQuestionLabel() {
  const row = editingLabel.value
  if (!row) return
  labelBusyQuestionId.value = row.question_id
  try {
    await put(`/ai/question-labels/${row.question_id}`, {
      primary_skill: row.primary_skill,
      secondary_skills: row.secondary_skills,
      trap_types: row.trap_types,
      attention_points: row.attention_points,
      vocabulary_demand: row.vocabulary_demand,
      context_dependency: row.context_dependency,
      grammar_dependency: row.grammar_dependency,
      confidence: row.confidence,
      locked: row.locked,
    })
    questionLabelingState.message = row.locked ? t(`Saved and locked the label for ${row.year} question ${row.number}`, `已保存并锁定 ${row.year} 年第 ${row.number} 题标签`) : t(`Saved and unlocked the label for ${row.year} question ${row.number}`, `已保存并解除锁定 ${row.year} 年第 ${row.number} 题标签`)
    editingLabel.value = null
    await Promise.all([loadQuestionLabels(), loadSelectedLabelStatus()])
  } catch (cause) {
    questionLabelingState.error = String(cause)
  } finally {
    labelBusyQuestionId.value = null
  }
}

onMounted(async () => {
  try {
    await loadQuestionBankProfiles()
    targetProfileId.value = questionBankProfilesState.activeId
    await Promise.all([loadJobs(), loadEsqJobs(), loadStagedEsqTasks()])
    const requestedEsqImportId = Number(route.query.esqImportId)
    if (Number.isInteger(requestedEsqImportId) && requestedEsqImportId > 0) {
      await openEsqJob(requestedEsqImportId)
    }
    if (questionLabelingState.scope?.kind === 'papers') {
      setImportLabelScope(questionLabelingState.scope)
    } else if (questionLabelingState.scope?.kind === 'year') {
      labelScopeMode.value = `year:${questionLabelingState.scope.year}`
    }
    if (!questionLabelingState.status) {
      await loadSelectedLabelStatus()
    }
  } catch (cause) {
    error.value = String(cause)
  }
})

onActivated(async () => {
  importPageActive.value = true
  if (!importActivatedOnce) { importActivatedOnce = true; return }
  if (deferredLabelScope) {
    const scope = deferredLabelScope; deferredLabelScope = null
    void prepareLabelPrompt(scope)
  }
  if (busy.value) return
  try {
    if (targetProfileId.value !== questionBankProfilesState.activeId) { await handleProfileChanged(); return }
    await Promise.all([loadJobs(), loadEsqJobs(), loadStagedEsqTasks()])
    const requested = Number(route.query.esqImportId)
    if (Number.isInteger(requested) && requested > 0) await openEsqJob(requested)
  } catch (cause) { error.value = String(cause) }
})
function protectRunningImport(event: BeforeUnloadEvent) {
  if (!busy.value) return
  event.preventDefault(); event.returnValue = ''
}
onMounted(() => window.addEventListener('beforeunload', protectRunningImport))
onUnmounted(() => window.removeEventListener('beforeunload', protectRunningImport))

async function handleProfileChanged() {
  labelManagerOpen.value = false
  editingLabel.value = null
  labelRows.value = []
  if (!questionLabelingState.isRunning && !questionLabelingState.isPausing) {
    importLabelScope.value = null
    labelScopeMode.value = 'all'
    await loadSelectedLabelStatus()
  }
  targetProfileId.value = questionBankProfilesState.activeId
  current.value = null
  esqCurrent.value = null
  await Promise.all([loadJobs(), loadEsqJobs(), loadStagedEsqTasks()])
}

function suggestedProfileName(file: File) {
  return file.name.replace(/\.[^.]+$/, '').trim().slice(0, 80) || t('New question bank', '新题库')
}

function chooseImportDestination(kind: 'document' | 'esq') {
  const file = kind === 'document' ? selectedFile.value : selectedEsqFile.value
  if (!file) return
  pendingImportKind.value = kind
  importDestinationMode.value = 'new_profile'
  importProfileName.value = suggestedProfileName(file)
  existingProfileId.value = targetProfileId.value || questionBankProfilesState.activeId
  importDestinationError.value = ''
  importDestinationOpen.value = true
}

async function confirmImportDestination() {
  importDestinationError.value = ''
  let profileId = existingProfileId.value
  if (importDestinationMode.value === 'new_profile') {
    const name = importProfileName.value.trim()
    if (!name) { importDestinationError.value = t('Enter a name for the new question-bank profile', '请输入新题库配置名称'); return }
    const duplicate = questionBankProfilesState.items.find(
      profile => String(profile.name).trim().toLocaleLowerCase() === name.toLocaleLowerCase(),
    )
    if (duplicate) {
      importDestinationError.value = t('A question-bank profile with this name already exists. Choose “Import into an existing profile” or change the name.', '已经存在同名题库配置，请选择“导入已有题库配置”或修改名称。')
      existingProfileId.value = Number(duplicate.id)
      return
    }
    try {
      const created: any = await post('/question-bank-profiles', { name })
      profileId = Number(created.id)
      await loadQuestionBankProfiles()
    } catch (cause) { importDestinationError.value = String(cause); return }
  }
  if (!questionBankProfilesState.items.some(profile => Number(profile.id) === profileId)) {
    importDestinationError.value = t('Choose an existing question-bank profile to import into', '请选择要导入的已有题库配置')
    return
  }
  targetProfileId.value = profileId
  importDestinationOpen.value = false
  if (pendingImportKind.value === 'document') importConfirmOpen.value = true
  else await performEsqUpload(profileId)
}

function upload() { chooseImportDestination('document') }

async function performDocumentUpload(profileId: number) {
  if (busy.value || !selectedFile.value) return
  importConfirmOpen.value = false
  busy.value = true; error.value = ''; notice.value = ''
  uploadStage.value = t('Uploading and parsing the Word file and answer attachments', '正在上传并解析 Word 与答案附件')
  uploadElapsedSeconds.value = 0
  uploadTimer = window.setInterval(() => { uploadElapsedSeconds.value += 1 }, 1000)
  const form = new FormData(); form.append('file', selectedFile.value)
  form.append('profile_id', String(profileId))
  selectedAnswerFiles.value.forEach(file => form.append('answer_files', file))
  selectedAudioFiles.value.forEach(file => form.append('audio_files', file))
  form.append('use_model_assist', useModelAssist.value ? 'true' : 'false')
  form.append('model_assist_correct_structure', modelAssistRewrite.value ? 'true' : 'false')
  form.append('defer_model_assist', useModelAssist.value ? 'true' : 'false')
  try {
    current.value = await api('/imports', { method: 'POST', body: form })
    const splitJobs: any[] = current.value.split_jobs?.length
      ? current.value.split_jobs : [current.value]
    let assist = current.value.model_assist
    if (useModelAssist.value) {
      let completed = 0
      for (const job of splitJobs) {
        if (job.has_objective_questions === false) continue
        uploadStage.value = splitJobs.length > 1
          ? t(`Split into ${splitJobs.length} papers; checking paper ${job.paper_index || completed + 1}`, `已拆分 ${splitJobs.length} 套，正在校对第 ${job.paper_index || completed + 1} 套`)
          : t('Local draft created; calling model-assisted checking', '本地草稿已建立，正在调用模型辅助校对')
        const result: any = await post(`/imports/${job.id}/model-assist`, {
          profile_id: null,
          model: '',
          correct_structure: modelAssistRewrite.value,
        })
        job.draft = result.draft
        job.warnings = result.warnings
        job.model_assist = result.model_assist
        completed += 1
        if (job.id === current.value.id) {
          current.value.draft = result.draft
          current.value.warnings = result.warnings
          current.value.model_assist = result.model_assist
          assist = result.model_assist
        }
      }
    }
    if (assist?.status === 'failed') {
      assistError.value = assist.error || t('Unknown error', '未知错误')
      assistDialogOpen.value = true
      showModelSelector.value = false
    } else if (assist?.status === 'applied') {
      const firstPaperNotice = current.value.ignored_paper_count > 0
        ? t(`The document contains ${current.value.detected_paper_count} papers. Only paper 1 is imported; the other ${current.value.ignored_paper_count} are ignored. `, `文档共检测到 ${current.value.detected_paper_count} 套，仅导入第 1 套，其余 ${current.value.ignored_paper_count} 套已忽略。`)
        : ''
      notice.value = t(`${firstPaperNotice}Model-assisted parsing finished: checked ${assist.applied_answers} answers and found ${assist.issue_count} structural issues. Review before publishing.`, `${firstPaperNotice}模型辅助解析完成：核对 ${assist.applied_answers} 道答案，发现 ${assist.issue_count} 个结构问题，请核对后发布`)
    } else {
      notice.value = current.value.ignored_paper_count > 0
        ? t(`The document contains ${current.value.detected_paper_count} papers; only a draft for paper 1 was created locally, and the other ${current.value.ignored_paper_count} were ignored.`, `文档共检测到 ${current.value.detected_paper_count} 套；本地仅生成第 1 套草稿，其余 ${current.value.ignored_paper_count} 套已忽略`)
        : t('Local parsing finished; no model-assisted checking was requested.', '本地解析完成；本次未请求模型辅助校对')
    }
    bulkAnswers.value = {}
    await loadJobs()
  } catch (e) { error.value = String(e) }
  finally {
    window.clearInterval(uploadTimer)
    uploadStage.value = ''
    busy.value = false
  }
}

async function openModelSelector() {
  assistBusy.value = true
  try {
    const result: any = await get('/ai/selector-models')
    selectorModels.value = result?.models || []
    selectedModelKey.value = ''
  } catch (e) { assistError.value = String(e) }
  finally { assistBusy.value = false }
}

async function retryAssist() {
  const [profileId, modelId] = String(selectedModelKey.value).split('|')
  if (!current.value?.id || !profileId || !modelId) return
  assistBusy.value = true
  error.value = ''
  try {
    const result: any = await post(`/imports/${current.value.id}/model-assist`, {
      profile_id: Number(profileId),
      model: modelId,
      correct_structure: modelAssistRewrite.value,
    })
    if (result.model_assist?.status === 'failed') {
      assistError.value = result.model_assist.error || t('Retry failed', '重试失败')
      return
    }
    current.value.draft = result.draft
    current.value.warnings = result.warnings
    assistDialogOpen.value = false
    notice.value = t(`Model-assisted parsing finished: applied ${result.model_assist.applied_answers} answers. Review before publishing.`, `模型辅助解析完成：应用 ${result.model_assist.applied_answers} 道答案，请核对后发布`)
  } catch (e) { error.value = String(e) }
  finally { assistBusy.value = false }
}

async function openJob(id: number) {
  goToSection('document')
  if (Number(current.value?.id) === id) return
  if (busy.value) return
  try {
    const job: any = await get(`/imports/${id}`)
    current.value = { ...job, draft: job.draft_data }
    bulkAnswers.value = {}
    aiSuggestion.value = null
  } catch (cause) { error.value = String(cause) }
}

// The caller holds busy while saving and performing any following action.
async function persistDraft(job: any) {
  const result: any = await put(`/imports/${job.id}`, { draft_data: job.draft, reason: '用户编辑' })
  if (!result?.draft) throw new Error(t('Could not save the draft: the server did not return a validated draft.', '保存草稿失败：服务器未返回校验后的草稿'))
  job.draft = result.draft
  job.warnings = result.warnings || result.draft.warnings || []
}

async function saveDraft() {
  if (!current.value?.draft || draftReadOnly.value) return
  busy.value = true; error.value = ''
  try {
    await persistDraft(current.value)
    notice.value = t('Draft saved', '草稿已保存')
  } catch (cause) { error.value = String(cause) }
  finally { busy.value = false }
}

function updateDraftJson(value: string) {
  try {
    const draft = JSON.parse(value)
    if (!draft || typeof draft !== 'object' || !Array.isArray(draft.units) || !draft.answers || typeof draft.answers !== 'object') {
      throw new Error(t('The draft needs a units array and an answers object', '草稿需要 units 数组和 answers 对象'))
    }
    current.value.draft = draft
    error.value = ''
  } catch (cause) { error.value = t(`Invalid JSON draft; the original draft was kept: ${apiErrorText(cause)}`, `JSON 草稿无效，已保留原草稿：${apiErrorText(cause)}`) }
}

function setAnswer(question: any, answer: string) {
  if (!current.value?.draft) return
  current.value.draft.answers ||= {}
  current.value.draft.answer_sources ||= {}
  current.value.draft.answers[String(question.number)] = answer
  question.answer = answer
  if (answer) current.value.draft.answer_sources[String(question.number)] = 'manual'
  else delete current.value.draft.answer_sources[String(question.number)]
}

function setDraftField(field: string, value: string) {
  if (!current.value?.draft) return
  current.value.draft[field] = field === 'year' ? (value ? Number(value) : null) : value
}

function setUnitField(unit: any, field: string, value: string) {
  if (field === 'directions') {
    unit.shared_data ||= {}
    unit.shared_data.directions = value
    return
  }
  unit[field] = value
}

function toggleEditorUnit(unit: any) {
  const key = String(unit.sequence || unit.title)
  expandedEditorUnits.value[key] = !expandedEditorUnits.value[key]
}

function isEditorUnitOpen(unit: any) {
  const key = String(unit.sequence || unit.title)
  return expandedEditorUnits.value[key] ?? false
}

function updateOption(question: any, option: any, value: string) {
  option.content = value
  if (current.value?.draft?.answers?.[question.number] === option.key) {
    question.answer = option.key
  }
}

function updateCandidate(unit: any, key: string, value: string) {
  unit.shared_data ||= {}
  unit.shared_data.candidates ||= {}
  unit.shared_data.candidates[key] = value
}

function applyBulkAnswers(unit: any) {
  const letters = String(bulkAnswers.value[unit.title] || '').toUpperCase().match(/[A-OT]/g) || []
  if (letters.length !== unit.questions.length) {
    error.value = t(`${unit.title} needs ${unit.questions.length} answers; ${letters.length} were found.`, `${unit.title} 需要输入 ${unit.questions.length} 个答案，当前识别到 ${letters.length} 个`)
    return
  }
  unit.questions.forEach((question: any, index: number) => setAnswer(question, letters[index]))
  error.value = ''
  notice.value = t(`Answers for ${unit.title} were filled into the draft. Click “Save answers” to apply them.`, `${unit.title} 的答案已填入草稿，点击“保存答案”后生效`)
}

async function saveAnswers() {
  if (!current.value?.draft || draftReadOnly.value) return
  busy.value = true; error.value = ''
  try {
    await persistDraft(current.value)
    const result: any = await patch(`/imports/${current.value.id}/answers`, {
      answers: current.value.draft.answers || {},
      reason: '答案校对面板人工录入',
    })
    current.value.draft = result.draft
    notice.value = t(`Standard answers saved (${answerProgress.value.completed}/${answerProgress.value.total})`, `标准答案已保存（${answerProgress.value.completed}/${answerProgress.value.total}）`)
  } catch (e) { error.value = String(e) }
  finally { busy.value = false }
}

async function askAi() {
  if (!current.value?.draft || draftReadOnly.value) return
  busy.value = true; error.value = ''
  try {
    await persistDraft(current.value)
    aiSuggestion.value = await post(`/ai/imports/${current.value.id}/suggest-correction`, { scope: 'all', instructions: aiInstructions.value })
  } catch (e) { error.value = String(e) } finally { busy.value = false }
}

async function acceptAi() {
  if (!aiSuggestion.value || draftReadOnly.value) return
  busy.value = true; error.value = ''
  try {
    if (aiSuggestion.value.requires_answer_confirmation) {
      const changes = aiSuggestion.value.answer_changes
        .map((change: any) => t(`Question ${change.number}: ${change.old} → ${change.new}`, `第 ${change.number} 题：${change.old} → ${change.new}`))
      const confirmationText = t('CONFIRM ANSWER CHANGES', '确认修改答案')
      const typed = await promptDialog({
        title: t('Confirm standard-answer changes', '确认修改标准答案'),
        message: [...changes, t(`Changing answers affects grading. Check each item, then type “${confirmationText}”.`, `答案修改会影响判分。逐项核对后，请输入“${confirmationText}”。`)],
        confirmLabel: t('Apply and save', '应用并保存'), cancelLabel: t('Cancel', '取消'), input: { label: t('Confirmation text', '确认文字'), required: true },
      })
      if (typed !== confirmationText) return
    }
    current.value.draft = aiSuggestion.value.suggested_draft
    await persistDraft(current.value)
    aiSuggestion.value = null
    notice.value = t('Correction suggestions saved to the draft', '校正建议已保存到草稿')
  } catch (cause) { error.value = String(cause) }
  finally { busy.value = false }
}

function beginPublishProgress(stage: string) {
  publishStage.value = stage
  publishSeconds.value = 0
  clearInterval(publishTimer)
  publishTimer = setInterval(() => { publishSeconds.value += 1 }, 1000)
}
function endPublishProgress() {
  clearInterval(publishTimer)
  publishStage.value = ''
}
onUnmounted(() => { clearInterval(uploadTimer); clearInterval(publishTimer) })

async function publish() {
  if (!current.value?.draft || draftReadOnly.value) return
  const job = current.value
  busy.value = true; error.value = ''
  try {
    await persistDraft(job)
    if (job.draft.warnings?.length || job.warnings?.length) {
      error.value = t('The draft was saved. Resolve validation issues before approving it into the bank.', '草稿已保存，请先处理校验问题后再批准入库。')
      return
    }
    if (!await confirmDialog({
      title: t('Approve into the question bank?', '批准题库入库'),
      message: t(`Publish the ${job.draft.year} question bank? After publishing, models cannot modify the official bank directly.`, `确认发布 ${job.draft.year} 年题库吗？发布后模型不能直接修改正式题库。`),
      confirmLabel: t('Approve', '批准入库'),
      cancelLabel: t('Cancel', '取消'),
    })) return
    beginPublishProgress(t('Publishing question bank', '正在发布题库'))
    const result: any = await post(`/imports/${job.id}/publish`)
    job.status = 'published'
    notice.value = t('The question bank is now published', '题库已正式发布')
    await loadJobs()
    const paperIds = result.paper_ids || (result.paper_id ? [result.paper_id] : [])
    job.published_paper_ids = paperIds
    if (paperIds.length) {
      await prepareLabelPrompt({
        kind: 'papers', title: result.scope_title || job.draft.title || t(`${job.draft.year} question bank`, `${job.draft.year} 年题库`),
        year: null, paperIds,
        questionBankProfileId: Number(job.profile_id || questionBankProfilesState.activeId),
      })
    }
  } catch (cause) { error.value = String(cause) }
  finally { endPublishProgress(); busy.value = false }
}

function uploadEsq() { chooseImportDestination('esq') }

async function performEsqUpload(profileId: number) {
  if (busy.value || !selectedEsqFile.value) return
  busy.value = true; error.value = ''
  const form = new FormData(); form.append('file', selectedEsqFile.value)
  form.append('profile_id', String(profileId))
  try {
    const result: any = await api('/question-banks/imports', { method: 'POST', body: form })
    esqCurrent.value = await get(`/question-banks/imports/${result.id}`)
    esqResolutions.value = {}
    await loadEsqJobs()
    notice.value = t('The ESQ bank package passed validation. Resolve conflicts, then publish.', 'ESQ 题库包已完成校验，请检查冲突后发布')
  } catch (e) { error.value = String(e) }
  finally { await loadStagedEsqTasks(); busy.value = false }
}

async function removeImportJob(job: any, esq = false) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    if (!await confirmDialog({ title: t('Delete import draft?', '删除导入草稿'), message: t(`Move the incomplete import “${job.filename}” and its original files to Trash?`, `将未完成导入“${job.filename}”及原始文件移入回收站？`), confirmLabel: t('Move to Trash', '移入回收站'), cancelLabel: t('Cancel', '取消'), danger: true })) return
    await del(`${esq ? '/question-banks/imports' : '/imports'}/${job.id}`)
    if (esq) {
      if (esqCurrent.value?.id === job.id) esqCurrent.value = null
      await loadEsqJobs()
    } else {
      if (current.value?.id === job.id) current.value = null
      await loadJobs()
    }
  } catch (cause) {
    error.value = String(cause)
  } finally { busy.value = false }
}

async function openEsqJob(id: number) {
  goToSection('esq')
  if (Number(esqCurrent.value?.id) === id) return
  if (busy.value) return
  try {
    const job = await get(`/question-banks/imports/${id}`)
    esqCurrent.value = job
    esqResolutions.value = {}
  } catch (cause) { error.value = String(cause) }
}

function closeEsqPreview() {
  if (busy.value) return
  esqCurrent.value = null
  esqResolutions.value = {}
}

function conflictAction(paperKey: string, action: 'keep_existing' | 'replace_with_imported') {
  esqResolutions.value = { ...esqResolutions.value, [paperKey]: action }
}

async function publishEsq() {
  if (busy.value || !esqCurrent.value || esqCurrent.value.status === 'published') return
  const conflicts = esqCurrent.value.preview?.conflicts?.filter((item: any) => item.existing) || []
  const missing = conflicts.filter((item: any) => !esqResolutions.value[item.paperKey])
  if (missing.length) {
    error.value = t(`Choose how to handle the conflicting papers first: ${missing.map((item: any) => item.year).join(', ')}`, `请先决定冲突题库的处理方式：${missing.map((item: any) => item.year).join('、')} 年`)
    return
  }
  busy.value = true; error.value = ''
  try {
    beginPublishProgress(t('Publishing ESQ bank package', '正在发布 ESQ 题库包'))
    const resolutions = Object.entries(esqResolutions.value).map(([paper_key, action]) => ({ paper_key, action }))
    const result: any = await post(`/question-banks/imports/${esqCurrent.value.id}/publish`, {
      resolutions,
      import_ai_labels: true,
    })
    notice.value = t(`ESQ bank published${result.subjectiveCreated || result.subjectiveUpdated ? `; subjective: ${result.subjectiveCreated || 0} added, ${result.subjectiveUpdated || 0} updated` : ''}`, `ESQ 题库已发布${result.subjectiveCreated || result.subjectiveUpdated ? `；主观题新建 ${result.subjectiveCreated || 0} 题、更新 ${result.subjectiveUpdated || 0} 题` : ''}`)
    esqCurrent.value.status = 'published'
    await loadEsqJobs()
    if (result.paperIds?.length) {
      await prepareLabelPrompt({
        kind: 'papers',
        title: result.scopeTitle || esqCurrent.value.preview?.title || t('This ESQ question bank', '本次 ESQ 题库'),
        year: null,
        paperIds: result.paperIds,
        questionBankProfileId: Number(
          esqCurrent.value.profile_id || questionBankProfilesState.activeId,
        ),
      })
    } else {
      notice.value = t('ESQ bank published. Kept papers do not need to be labeled again.', 'ESQ 题库已发布；本次选择保留的题库无需重新标注')
    }
  } catch (e) { error.value = String(e) }
  finally { endPublishProgress(); busy.value = false }
}

async function exportEsq(includeLabels = false) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const response = await fetch(`/api/question-banks/export?include_answers=true&include_labels=${includeLabels}`)
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'english-practice-question-bank.esq'
    anchor.click()
    URL.revokeObjectURL(url)
    notice.value = 'Question bank exported (including subjective questions and images when present)'
  } catch (e) { error.value = String(e) }
  finally { busy.value = false }
}
</script>

<template>
  <div class="page import-page">
    <PaperPackageImportDialog :visible="packageImportOpen" @close="packageImportOpen=false" @imported="onPaperPackageImported" />
    <header class="page-head settings-subpage-head import-page-head">
      <div class="settings-subpage-heading import-page-title">
        <RouterLink v-if="section === 'home'" class="settings-back-link import-section-back" to="/settings"><ArrowLeft :size="14" aria-hidden="true" /><span>{{ t('Settings', '设置') }}</span></RouterLink>
        <button v-else class="settings-back-link import-section-back" type="button" :disabled="busy" @click="goToSection('home')"><ArrowLeft :size="14" aria-hidden="true" /><span>{{ t('Import', '导入题库') }}</span></button>
        <div class="settings-title-row">
          <span class="settings-title-icon" aria-hidden="true"><component :is="sectionIcons[section]" :size="20" /></span>
          <h1>{{ sectionTitles[section] }}</h1>
        </div>
        <p class="settings-subtitle">{{ sectionSubtitles[section] }}</p>
      </div>
      <div class="settings-subpage-actions import-nav">
        <button v-if="section !== 'history'" class="button secondary" type="button" :disabled="busy" @click="goToSection('history')"><History :size="16" />{{ t('Import history', '导入记录') }}</button>
        <button v-if="section !== 'labeling'" class="button secondary" type="button" :disabled="busy" @click="openLabelingCenter"><Sparkles :size="16" />{{ t('Smart labeling', '智能标注中心') }}</button>
      </div>
    </header>
    <fieldset class="import-switcher" :disabled="busy"><QuestionBankSwitcher :show-management="false" @changed="handleProfileChanged" /></fieldset>
    <div v-if="publishStage" class="import-publish-progress card" role="status" aria-live="polite"><RefreshCw :size="17" /><span>{{ publishStage }} · {{ publishSeconds }}{{ t('s — you can switch pages while this continues in the background.', ' 秒，可切换页面，后台继续处理。') }}</span></div>
    <div v-if="error" class="warning" role="alert">{{ error }}</div><div v-if="notice" class="card" style="margin-bottom:16px;color:var(--success)">{{ notice }}</div>

    <section v-if="section === 'home'" class="import-home">
      <h2 class="import-section-title">{{ t('Import methods', '导入方式') }}</h2>
      <div class="import-entrances">
        <button class="import-entrance" type="button" :disabled="busy" @click="goToSection('document')">
          <span class="import-row-icon" aria-hidden="true"><FileUp :size="18" /></span>
          <span class="import-row-copy"><strong>{{ t('From a document', '从文档导入') }}</strong><small>{{ t('Paper · answer key · audio', '试卷 · 答案 · 听力附件') }}</small></span>
          <ChevronRight class="import-row-chevron" :size="18" aria-hidden="true" />
        </button>
        <button class="import-entrance" type="button" :disabled="busy" @click="goToSection('esq')">
          <span class="import-row-icon" aria-hidden="true"><FileArchive :size="18" /></span>
          <span class="import-row-copy"><strong>{{ t('Import ESQ bank', '导入 ESQ 题库') }}</strong><small>{{ t('Validated packages · year conflicts', '题库包校验 · 年份冲突处理') }}</small></span>
          <ChevronRight class="import-row-chevron" :size="18" aria-hidden="true" />
        </button>
        <button class="import-entrance" type="button" :disabled="busy" @click="packageImportOpen = true">
          <span class="import-row-icon" aria-hidden="true"><PackageOpen :size="18" /></span>
          <span class="import-row-copy"><strong>{{ t('Whole paper', '整卷导入') }}</strong><small>{{ t('AI recognition for PDFs · direct package import', 'AI 识图 PDF/图片 · 格式包直接导入') }}</small></span>
          <ChevronRight class="import-row-chevron" :size="18" aria-hidden="true" />
        </button>
      </div>
    </section>
    <section v-if="section === 'home' || section === 'history'" class="import-records-section" :class="{ 'is-empty': !recentImports.length }">
      <div class="import-section-head">
        <h2 class="import-section-title">{{ section === 'home' ? t('Recent imports', '最近导入') : t('All import drafts', '全部导入草稿') }}</h2>
        <button v-if="section === 'home' && recentImports.length" class="button ghost compact import-section-action" type="button" @click="goToSection('history')">{{ t('View all', '查看全部') }}<ChevronRight :size="14" /></button>
        <button v-else-if="section === 'history'" class="button ghost compact import-section-action" type="button" :disabled="busy" @click="refreshImports"><RefreshCw :size="14" />{{ t('Refresh', '刷新') }}</button>
      </div>
      <div class="card import-records" :class="{ 'is-empty': !recentImports.length }">
        <p v-if="!recentImports.length" class="lead import-records-empty">{{ section === 'home' ? t('No imports yet. Choose one of the options above to get started.', '暂无导入记录，先从上方选择一种方式开始导入。') : t('No import history yet.', '还没有导入记录。') }}</p>
        <div v-for="entry in (section === 'home' ? recentImports.slice(0, 4) : recentImports)" :key="entry.kind + entry.job.id" class="import-record-row">
          <button class="import-record-open" type="button" :disabled="busy" @click="entry.kind === 'esq' ? openEsqJob(entry.job.id) : openJob(entry.job.id)">
            <span class="import-row-icon" aria-hidden="true"><FileArchive v-if="entry.kind === 'esq'" :size="18" /><FileUp v-else :size="18" /></span>
            <span class="import-row-copy"><strong>{{ entry.job.display_name || entry.job.filename }}</strong><small>{{ entry.kind === 'esq' ? 'ESQ' : t('Document', '文档') }} · {{ importStatusText(entry.job.status) }}</small></span>
          </button>
          <button v-if="section === 'history' && entry.job.published_paper_ids?.length" class="button ghost compact" type="button" :disabled="busy" @click="promptLabelingForJob(entry.job)"><Sparkles :size="14" />{{ t('Smart labeling', '开始智能标注') }}</button>
          <button v-else-if="section === 'history'" class="button ghost danger compact" type="button" :disabled="busy" :aria-label="t('Delete draft: ', '删除草稿：') + entry.job.filename" @click="removeImportJob(entry.job, entry.kind === 'esq')"><Trash2 :size="16" /></button>
        </div>
      </div>
    </section>
    <section v-show="section === 'document' || section === 'esq'" class="import-source-grid">
        <div v-show="section === 'document'" class="card">
          <details :open="!current" class="document-upload-details"><summary><span class="source-heading"><FileUp :size="22" /><h2>{{ t('Word / PDF import', 'Word / PDF 辅助导入') }}</h2></span></summary><div class="document-upload-fields">
          <div class="import-doc-file" :class="{ selected: selectedFile }">
            <span class="import-doc-file-icon" aria-hidden="true"><FileUp :size="20" /></span>
            <div class="import-doc-file-copy">
              <strong>{{ selectedFile ? selectedFile.name : t('Choose the paper file', '选择试卷文件') }}</strong>
              <small>{{ t('DOC, DOCX or text-based PDF. Scanned or heavily watermarked PDFs fall back to manual entry.', 'DOC、DOCX 或文本型 PDF；扫描版或水印严重的 PDF 会回退到人工录入。') }}</small>
            </div>
            <label class="button secondary compact import-doc-file-button">
              <input class="sr-only" type="file" accept=".doc,.docx,.pdf" @change="selectedFile=($event.target as HTMLInputElement).files?.[0] || null">
              {{ selectedFile ? t('Change file', '更换文件') : t('Choose file', '选择文件') }}
            </label>
          </div>
          <details class="import-attachments"><summary><span class="source-heading"><Paperclip :size="22" /><h2>{{ t('Answer key & listening audio (optional)', '答案与听力附件（可选）') }}</h2><small v-if="selectedAnswerFiles.length || selectedAudioFiles.length" class="import-attachments-count">· {{ selectedAnswerFiles.length + selectedAudioFiles.length }} {{ t('files selected', '个文件已选') }}</small></span></summary><div class="document-upload-fields">
          <div class="import-doc-file" :class="{ selected: selectedAnswerFiles.length }">
            <span class="import-doc-file-icon" aria-hidden="true"><FileKey2 :size="20" /></span>
            <div class="import-doc-file-copy">
              <strong>{{ selectedAnswerFiles.length ? (selectedAnswerFiles.length === 1 ? selectedAnswerFiles[0].name : t(`${selectedAnswerFiles.length} answer files selected`, `已选择 ${selectedAnswerFiles.length} 份答案附件`)) : t('Choose answer files', '选择答案附件') }}</strong>
              <small>{{ t('DOC, DOCX or PDF; multiple files allowed.', '支持 DOC、DOCX 或 PDF，可多选。') }}</small>
            </div>
            <label class="button secondary compact import-doc-file-button">
              <input class="sr-only" type="file" accept=".doc,.docx,.pdf" multiple @change="selectedAnswerFiles=Array.from(($event.target as HTMLInputElement).files || [])">
              {{ selectedAnswerFiles.length ? t('Change files', '更换文件') : t('Choose files', '选择文件') }}
            </label>
          </div>
          <div class="import-doc-file" :class="{ selected: selectedAudioFiles.length }">
            <span class="import-doc-file-icon" aria-hidden="true"><AudioLines :size="20" /></span>
            <div class="import-doc-file-copy">
              <strong>{{ selectedAudioFiles.length ? (selectedAudioFiles.length === 1 ? selectedAudioFiles[0].name : t(`${selectedAudioFiles.length} audio files selected`, `已选择 ${selectedAudioFiles.length} 个音频文件`)) : t('Choose listening audio', '选择听力音频') }}</strong>
              <small>{{ t('MP3, M4A, WAV or OGG; multiple files allowed.', '支持 MP3 / M4A / WAV / OGG，可多选。') }}</small>
            </div>
            <label class="button secondary compact import-doc-file-button">
              <input class="sr-only" type="file" accept=".mp3,.m4a,.wav,.ogg,audio/mpeg,audio/mp4,audio/wav,audio/ogg" multiple @change="selectedAudioFiles=Array.from(($event.target as HTMLInputElement).files || [])">
              {{ selectedAudioFiles.length ? t('Change files', '更换文件') : t('Choose files', '选择文件') }}
            </label>
          </div>
          </div></details>
          <div class="import-assist-group" role="group" :aria-label="t('Model assistance', '模型辅助')">
            <p class="import-assist-title">{{ t('Model assistance', '模型辅助') }}</p>
            <label class="import-assist-option">
              <input v-model="useModelAssist" type="checkbox">
              <span>
                <strong>{{ t('Align questions and answers with the default model', '用默认模型辅助定位题目与对应答案') }}</strong>
                <small>{{ t('On by default. After local parsing the model checks answers and structure — this can take 30 seconds or more.', '默认开启。本地解析完成后由默认模型核对答案与结构，可能需要 30 秒以上。') }}</small>
              </span>
            </label>
            <label class="import-assist-option" :class="{ disabled: !useModelAssist }">
              <input v-model="modelAssistRewrite" type="checkbox" :disabled="!useModelAssist">
              <span>
                <strong>{{ t('Let the model rewrite question stems and option ownership', '允许模型直接修正题干与选项归属') }}</strong>
                <small>{{ t('Off by default — higher risk. Review the draft carefully if enabled.', '默认关闭，风险较高；开启后请仔细校对草稿。') }}</small>
              </span>
            </label>
          </div>
          <button class="button import-doc-submit" :disabled="!selectedFile || busy" @click="upload"><FileUp :size="16" />{{ busy ? t('Analysing…', '正在分析…') : t('Build structured draft', '生成结构化草稿') }}</button>
          <p v-if="busy && uploadStage" class="lead import-file-hint import-progress">{{ uploadStage }} · {{ uploadElapsedSeconds }}s</p>
          </div></details>
        </div>
        <div v-show="section === 'esq'" class="card">
          <details :open="!esqCurrent" class="document-upload-details"><summary><span class="source-heading"><FileArchive :size="22" /><h2>{{ t('ESQ question bank', 'ESQ 共享题库') }}</h2></span></summary><div class="document-upload-fields">
          <div class="import-doc-file" :class="{ selected: selectedEsqFile }">
            <span class="import-doc-file-icon" aria-hidden="true"><FileArchive :size="20" /></span>
            <div class="import-doc-file-copy">
              <strong>{{ selectedEsqFile ? selectedEsqFile.name : t('Choose an ESQ package', '选择 ESQ 题库包') }}</strong>
              <small>{{ t('ESQ or ZIP package. Packages are previewed first and never replace your library automatically.', '支持 .esq 或 .zip 格式；题库包会先进入预览，不会自动覆盖本地题库。') }}</small>
            </div>
            <label class="button secondary compact import-doc-file-button">
              <input class="sr-only" type="file" accept=".esq,.zip" @change="selectedEsqFile=($event.target as HTMLInputElement).files?.[0] || null">
              {{ selectedEsqFile ? t('Change file', '更换文件') : t('Choose file', '选择文件') }}
            </label>
          </div>
          <button class="button secondary" style="width:100%" :disabled="!selectedEsqFile || busy" @click="uploadEsq"><FileArchive :size="16" />{{ busy ? t('Validating…', '正在校验…') : t('Upload ESQ package', '上传 ESQ 题库包') }}</button>
<div v-if="stagedEsqTasks.length" class="staged-tasks">
<div v-for="task in stagedEsqTasks" :key="task.stage_id" class="staged-task-row">
<span><b>{{ task.filename }}</b><small>{{ stagedTaskSize(task.archive_bytes) }} · {{ stagedTaskPhase(task) }}</small></span>
<div class="staged-task-actions"><button class="button secondary compact" :disabled="busy || !task.complete || task.phase === 'parsing'" @click="resumeStagedTask(task)">{{ t('Resume', '继续解析') }}</button><button class="button ghost danger compact" :disabled="busy || task.phase === 'parsing'" @click="discardStagedTask(task)">{{ t('Remove', '删除暂存') }}</button></div>
</div></div>
          </div></details>
        </div>
    </section>
    <section v-if="section === 'home' || section === 'esq'" class="import-export">
        <div class="card import-export-card">
          <div class="import-export-head">
            <span class="import-row-icon" aria-hidden="true"><Download :size="18" /></span>
            <span class="import-row-copy">
              <strong>{{ t('Export question bank', '题库包导出') }}</strong>
              <small>{{ t('Exports every published paper, answer key, subjective question and writing image. Practice history, vocabulary and API settings are not included.', '默认导出全部正式题库、标准答案、主观题及作文配图，不包含做题记录、单词本和 API 配置。') }}</small>
            </span>
          </div>
          <div class="import-export-actions">
            <button class="button secondary compact" :disabled="busy" @click="exportEsq(false)"><Download :size="15" />{{ t('Export bank', '导出题库') }}</button>
            <button class="button ghost compact" :disabled="busy" @click="exportEsq(true)"><Sparkles :size="15" />{{ t('Export with AI labels', '导出含 AI 标签题库包') }}</button>
          </div>
        </div>
    </section>
    <div class="import-review-grid">
      <section v-show="section === 'esq'" v-if="esqCurrent?.preview" class="grid">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div><span class="pill">ESQ {{ esqCurrent.draft_data?.manifest?.schemaVersion || '1.0' }}</span><h2 style="margin-top:12px">{{ esqCurrent.preview.title }}</h2><p class="lead" style="font-size:0.75rem;margin-top:7px">{{ t('Target bank', '导入目标题库') }}: {{ esqDestinationName }} · {{ t('Publisher', '发布者') }}: {{ esqCurrent.preview.publisher }} · {{ esqCurrent.preview.contentVersion }}</p></div>
            <button class="button" :disabled="busy || esqCurrent.status === 'published'" @click="publishEsq"><FileCheck2 :size="17" />{{ esqCurrent.status === 'published' ? t('Published', '已入库') : t('Publish package', '发布题库包') }}</button><button class="button secondary" :disabled="busy" @click="closeEsqPreview">{{ t('Close preview', '关闭预览') }}</button>
          </div>
          <div class="grid grid-5" style="margin-top:18px">
            <div class="stat-card card"><span class="stat-label">{{ t('Papers', '年份') }}</span><strong>{{ esqCurrent.preview.totals.papers }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Units', '篇目') }}</span><strong>{{ esqCurrent.preview.totals.units }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Questions', '题目') }}</span><strong>{{ esqCurrent.preview.totals.questions }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Assets', '资源') }}</span><strong>{{ esqCurrent.preview.totals.assets }}</strong></div>
        <div class="stat-card card"><span class="stat-label">{{ t('Subjective', '主观题') }}</span><strong>{{ esqCurrent.preview.totals.subjective ?? 0 }}</strong></div>
          </div>
        </div>
        <div class="card">
          <h3>{{ t('Resolve conflicts', '冲突处理') }}</h3>
          <p class="lead" style="font-size:0.75rem;margin:8px 0 14px">{{ t('Existing years need an explicit choice. Nothing is replaced automatically.', '本地已存在的年份必须明确选择，程序不会自动替换。') }}</p>
          <div v-for="item in esqCurrent.preview.conflicts" :key="item.paperKey" class="api-model-row">
            <div><strong>{{ item.year }}</strong><div class="lead" style="font-size:0.75rem">{{ item.title }}</div></div>
            <div v-if="item.existing" style="display:flex;gap:6px">
              <button class="button compact" :class="{secondary:esqResolutions[item.paperKey] !== 'replace_with_imported'}" @click="conflictAction(item.paperKey,'replace_with_imported')">{{ t('Replace', '替换') }}</button>
              <button class="button compact" :class="{secondary:esqResolutions[item.paperKey] !== 'keep_existing'}" @click="conflictAction(item.paperKey,'keep_existing')">{{ t('Keep local', '保留本地') }}</button>
            </div>
            <span v-else class="pill">{{ t('New', '新增') }}</span>
          </div>
        </div>
      </section>
      <section v-show="section === 'document'" v-if="current?.draft" class="grid">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center"><div><span class="pill">{{ current.draft.detected_format }}</span><h2 style="margin-top:12px">{{ current.draft.title }}</h2><p class="lead" style="font-size:0.75rem;margin-top:7px">{{ t('Paper source', '试卷来源') }}: {{ current.draft.source_file }} · {{ t('Answer source', '答案来源') }}: {{ answerSourceLabel(current.draft.answer_source) }}</p></div><button class="button" :disabled="draftReadOnly" @click="publish"><FileCheck2 :size="17" />{{ t('Approve into bank', '批准入库') }}</button></div>
          <div class="answer-status" :class="current.draft.answer_status?.status || 'missing'">
            <FileKey2 :size="18" />
            <div><strong>{{ t(`${answerProgress.completed}/${answerProgress.total} answers filled`, `${answerProgress.completed}/${answerProgress.total} 道答案已填写`) }}</strong><span>{{ answerStatusText(current.draft) }}</span></div>
          </div>
          <div v-if="current.draft.import_diagnostics" class="import-diagnostics">
            <span>{{ t('Parser', '解析器') }} {{ current.draft.import_diagnostics.pipeline_revision }}</span>
            <span>{{ t('Answer attachment: ', '答案附件：') }}{{ current.draft.import_diagnostics.answer_file_received ? t('Received', '已接收') : t('Not provided', '未提供') }}</span>
            <span>{{ t(`Local answers: ${current.draft.import_diagnostics.local_answer_count || 0}`, `本地答案 ${current.draft.import_diagnostics.local_answer_count || 0} 道`) }}</span>
            <span v-if="current.draft.import_diagnostics.model_call_status === 'completed'">{{ t('Model called', '模型已调用') }} · {{ current.draft.import_diagnostics.model_name || t('Default model', '默认模型') }} · {{ t(`${Math.round((current.draft.import_diagnostics.model_call_elapsed_ms || 0) / 1000)}s`, `${Math.round((current.draft.import_diagnostics.model_call_elapsed_ms || 0) / 1000)} 秒`) }}</span>
            <span v-else-if="current.draft.import_diagnostics.model_call_status === 'failed'">{{ t('Model call failed', '模型调用失败') }}</span>
            <span v-else-if="current.draft.import_diagnostics.model_call_status === 'deferred'">{{ t('Waiting for model review', '等待模型校对') }}</span>
            <span v-else>{{ t('No model was called', '本次未调用模型') }}</span>
          </div>
          <div v-if="current.draft.model_assist?.status === 'applied'" class="import-assist-banner">
            <Sparkles :size="17" />
            <div>
              <strong>{{ t('Model-assisted parsing applied', '模型辅助解析已应用') }}</strong>
              <span>{{ t(`Checked ${current.draft.model_assist.applied_answers} answers (marked “model-assisted”)`, `本次核对 ${current.draft.model_assist.applied_answers} 道答案（来源标注“模型辅助”）`) }}<template v-if="current.draft.model_assist.applied_number_fixes">{{ t(`, corrected ${current.draft.model_assist.applied_number_fixes} question numbers`, `，修正 ${current.draft.model_assist.applied_number_fixes} 个题号`) }}</template><template v-if="current.draft.model_assist.applied_fixes">{{ t(`, directly fixed ${current.draft.model_assist.applied_fixes} prompt/option fields`, `，直接修正 ${current.draft.model_assist.applied_fixes} 处题干/选项`) }}</template>{{ t(`; recognized ${current.draft.model_assist.answer_total} answers in total; found ${current.draft.model_assist.issue_count} structural issues (see warnings below). `, `，共识别 ${current.draft.model_assist.answer_total} 道；发现 ${current.draft.model_assist.issue_count} 个结构问题，见下方警告。`) }}{{ current.draft.model_assist.notes || '' }}</span>
            </div>
          </div>
          <div v-for="warning in current.draft.warnings" class="warning" :key="warning">{{ warning }}</div>
        </div>
        <fieldset class="import-draft-fields" :disabled="draftReadOnly">
        <div class="card answer-editor">
          <div class="answer-editor-head">
            <div><h3>{{ t('Answer review', '答案校对') }}</h3><p class="lead">{{ t('Auto-recognition only prefills answers. You can edit individual answers or paste a string of answers for a whole section.', '自动识别只负责预填。你可以修改单题答案，也可以按篇目粘贴答案串。') }}</p></div>
            <button class="button" :disabled="busy" @click="saveAnswers"><Check :size="16" />{{ t('Save answers', '保存答案') }}</button>
          </div>
          <details v-for="unit in answerUnits" :key="unit.title" class="answer-unit" open>
            <summary>
              <span>{{ unit.title }}</span>
              <small>{{ unit.questions.filter((question:any) => current.draft.answers?.[question.number]).length }}/{{ unit.questions.length }}</small>
            </summary>
            <div class="bulk-answer-row">
              <label :for="`bulk-${unit.sequence}`">{{ t('Paste answers', '批量粘贴') }}</label>
              <input :id="`bulk-${unit.sequence}`" v-model="bulkAnswers[unit.title]" :placeholder="t(`e.g. ${'A'.repeat(unit.questions.length)}`, `例如：${'A'.repeat(unit.questions.length)}`)" @keyup.enter="applyBulkAnswers(unit)" />
              <button class="button secondary compact" @click="applyBulkAnswers(unit)">{{ t('Fill this section', '填入本篇') }}</button>
            </div>
            <div class="answer-question-grid">
              <label v-for="question in unit.questions" :key="question.number" class="answer-question" :class="{missing:!current.draft.answers?.[question.number]}">
                <span>{{ question.number }}</span>
                <select :value="current.draft.answers?.[question.number] || ''" @change="setAnswer(question, ($event.target as HTMLSelectElement).value)">
                  <option value="">{{ t('Not filled', '未填') }}</option>
                  <option v-for="option in question.options" :key="option.key" :value="option.key">{{ option.key }}</option>
                </select>
              </label>
            </div>
          </details>
        </div>
        <div class="card">
          <h3>{{ t('Model-assisted correction', '模型辅助校正') }}</h3><p class="lead">{{ t('The model only suggests changes. You confirm before anything is applied, and answer changes are highlighted.', '模型只生成建议；正式应用前由你确认，答案变化会特别提示。') }}</p>
          <div class="field" style="margin-top:15px"><textarea rows="3" v-model="aiInstructions" :placeholder="t('e.g. focus on page-break line wraps and the 2024 reading option grouping', '例如：重点检查跨页断行和2024年阅读选项归属')"></textarea></div>
          <button class="button secondary" :disabled="busy" @click="askAi"><Sparkles :size="16" />{{ t('Generate correction suggestions', '生成校正建议') }}</button>
          <div v-if="aiSuggestion" style="margin-top:17px">
            <div class="lead">{{ aiSuggestion.summary }}</div>
            <div v-for="change in aiSuggestion.answer_changes" :key="change.number" class="warning">{{ t(`Question ${change.number} answer: `, `第 ${change.number} 题答案：`) }}{{ change.old }} → {{ change.new }}。{{ change.reason }}</div>
            <button class="button" @click="acceptAi">{{ t('Accept suggestions and save draft', '接受建议并保存草稿') }}</button>
          </div>
        </div>
        <div class="card visual-draft-editor">
          <div class="visual-editor-head">
            <div>
              <span class="eyebrow">FIELD-BY-FIELD REVIEW</span>
              <h3>{{ t('Structured draft editor', '结构化草稿校对器') }}</h3>
              <p class="lead">{{ t('Review the paper, sections, questions and options field by field. Changes go straight into the current draft; click “Save edits” when finished.', '按试卷、篇目、题目和选项逐项检查。修改会直接写入当前草稿，最后点击“保存人工校正”。') }}</p>
            </div>
            <button class="button" :disabled="busy" @click="saveDraft"><Check :size="16" />{{ t('Save edits', '保存校正') }}</button>
          </div>
          <div class="draft-field-grid">
            <label class="field"><span>{{ t('Year', '年份') }}</span><input :value="current.draft.year || ''" @input="setDraftField('year', ($event.target as HTMLInputElement).value)" /></label>
            <label class="field"><span>{{ t('Subject', '科目') }}</span><input :value="current.draft.subject || ''" @input="setDraftField('subject', ($event.target as HTMLInputElement).value)" /></label>
            <label class="field draft-field-wide"><span>{{ t('Paper title', '试卷标题') }}</span><input :value="current.draft.title || ''" @input="setDraftField('title', ($event.target as HTMLInputElement).value)" /></label>
          </div>
          <div v-for="unit in answerUnits" :key="`editor-${unit.sequence}`" class="draft-unit">
            <button type="button" class="draft-unit-head" @click="toggleEditorUnit(unit)">
              <span><strong>{{ unit.title }}</strong><small>{{ unit.unit_type }} · {{ t(`${unit.questions.length} questions`, `${unit.questions.length} 题`) }}</small></span>
              <span class="draft-unit-progress">{{ t(`${unit.questions.filter((question:any) => question.stem || question.options?.some((option:any) => option.content)).length}/${unit.questions.length} checked`, `${unit.questions.filter((question:any) => question.stem || question.options?.some((option:any) => option.content)).length}/${unit.questions.length} 已检查`) }}</span>
            </button>
            <div v-if="isEditorUnitOpen(unit)" class="draft-unit-body">
              <label class="field"><span>{{ t('Section directions', '篇目说明 / 方向') }}</span><textarea :value="unit.shared_data?.directions || ''" @input="setUnitField(unit, 'directions', ($event.target as HTMLTextAreaElement).value)" rows="2" :placeholder="t('Optional: section instructions or answer requirements', '可选：填写题型说明或答题要求')"></textarea></label>
              <label class="field" v-if="unit.unit_type !== 'part_b' || unit.subtype === 'true_false'"><span>{{ t('Passage text', '文章正文') }}</span><textarea :value="unit.passage || ''" @input="setUnitField(unit, 'passage', ($event.target as HTMLTextAreaElement).value)" rows="6" :placeholder="t('Check paragraphs, blanks and line breaks', '检查段落、空位和断行')"></textarea></label>
              <div v-if="unit.unit_type === 'part_b' && unit.subtype !== 'true_false'" class="draft-candidates">
                <span class="field-label">{{ t('Part B candidates', 'Part B 候选项') }}</span>
                <label v-for="(candidate, key) in (unit.shared_data?.candidates || {})" :key="`candidate-${unit.sequence}-${key}`" class="field"><span>{{ t(`${key} candidate paragraph`, `${key} 候选段落`) }}</span><textarea :value="candidate" rows="3" @input="updateCandidate(unit, String(key), ($event.target as HTMLTextAreaElement).value)"></textarea></label>
              </div>
              <div v-for="question in unit.questions" :key="`editor-question-${question.number}`" class="draft-question">
                <div class="draft-question-head"><span class="draft-number">{{ question.number }}</span><span class="draft-answer-source">{{ t('Answer source', '答案来源') }}: {{ answerSourceLabel(current.draft.answer_sources?.[question.number]) }}</span></div>
                <label class="field"><span>{{ t('Prompt', '题干') }}</span><textarea v-model="question.stem" rows="2" :placeholder="t('Check the prompt and question number', '检查题干和题号归属')"></textarea></label>
                <div class="draft-options-grid">
                  <label v-for="option in question.options" :key="`${question.number}-${option.key}`" class="field draft-option-field">
                    <span>{{ t(`${option.key} option`, `${option.key} 选项`) }}</span><textarea :value="option.content" rows="2" @input="updateOption(question, option, ($event.target as HTMLTextAreaElement).value)"></textarea>
                  </label>
                </div>
                <label class="field draft-answer-field"><span>{{ t('Standard answer', '标准答案') }}</span><select :value="current.draft.answers?.[question.number] || ''" @change="setAnswer(question, ($event.target as HTMLSelectElement).value)"><option value="">{{ t('Not set', '未设置') }}</option><option v-for="option in question.options" :key="`answer-${question.number}-${option.key}`" :value="option.key">{{ option.key }}</option></select></label>
              </div>
            </div>
          </div>
          <details class="advanced-json-editor">
            <summary>{{ t('Advanced JSON editor (bulk repairs only)', '高级 JSON 入口（仅用于批量修复）') }}</summary>
            <p class="lead">{{ t('Use the field editor above for normal review. The JSON editor is for users familiar with the ESQ structure.', '普通校对建议使用上方字段编辑器；JSON 入口保留给熟悉 ESQ 结构的用户。') }}</p>
            <textarea :value="JSON.stringify(current.draft,null,2)" @change="updateDraftJson(($event.target as HTMLTextAreaElement).value)"></textarea>
          </details>
        </div>
        </fieldset>
      </section>
      <div v-if="(section === 'document' && !current?.draft) || (section === 'esq' && !esqCurrent?.preview)" class="card empty import-waiting-empty">
        <span class="import-waiting-icon" aria-hidden="true"><FileUp :size="22" /></span>
        <strong>{{ t('Waiting for a new paper', '等待一份新试卷') }}</strong>
        <p>{{ t('Upload a paper or select an import record to review it here.', '上传或选择一条导入记录后，在这里校对题库。') }}</p>
      </div>
    </div>

    <section v-show="section === 'labeling'" class="question-label-workspace card" aria-labelledby="question-label-title">
      <div class="question-label-heading">
        <span class="api-profile-icon"><LibraryBig :size="21" /></span>
        <div>
          <span class="eyebrow">QUESTION INTELLIGENCE</span>
          <h2 id="question-label-title">{{ t('Smart question labeling', '题库智能标注') }}</h2>
          <p>{{ t('Start model labeling after the question bank is approved, so drafts do not spend tokens early. By default only the paper just imported is processed, and locked manual labels are never overwritten.', '题库批准入库后再启动模型标注，避免草稿被提前消费 Token。默认只处理刚刚入库的试卷，已锁定的人工标签不会被覆盖。') }}</p>
        </div>
      </div>
      <div class="question-label-controls import-label-controls">
        <div class="field">
          <label for="label-scope">{{ t('Labeling range', '标注范围') }}</label>
          <select id="label-scope" v-model="labelScopeMode" :disabled="questionLabelingState.isRunning" @change="loadSelectedLabelStatus">
            <option value="all">{{ t('All unlabeled questions', '全部未标注题目') }}</option>
            <option v-if="importLabelScope" value="current">{{ t('This import: ', '本次入库：') }}{{ importLabelScope.title }}</option>
            <option v-for="year in questionLabelingState.status?.years || []" :key="year" :value="`year:${year}`">{{ t(`${year} unlabeled questions`, `${year} 年未标注题目`) }}</option>
          </select>
        </div>
        <label class="default-profile-check label-overwrite">
          <input v-model="overwriteUnlocked" type="checkbox" :disabled="questionLabelingState.isRunning">
          {{ t('Relabel unlocked questions', '重新标注未锁定题目') }}
        </label>
        <div class="question-label-actions">
          <button v-if="!questionLabelingState.isRunning" class="button" type="button" @click="prepareLabelPrompt(selectedLabelScope())">
            <Play :size="16" />{{ t('Start labeling', '开始标注') }}
          </button>
          <button v-else class="button secondary" type="button" :disabled="questionLabelingState.isPausing" @click="pauseQuestionLabeling">
            <Pause :size="16" />{{ questionLabelingState.isPausing ? t('Pausing…', '正在暂停…') : t('Pause', '暂停') }}
          </button>
          <button class="button secondary" type="button" :disabled="questionLabelingState.isRunning" @click="loadQuestionLabels">
            <Search :size="16" />{{ t('View and edit', '查看与校正') }}
          </button>
        </div>
      </div>
      <div v-if="questionLabelingState.status" class="question-label-progress">
        <div>
          <span>{{ t(`Labeled ${questionLabelingState.status.labeled} / ${questionLabelingState.status.total}`, `已标注 ${questionLabelingState.status.labeled} / ${questionLabelingState.status.total} 道`) }}</span>
          <strong>{{ questionLabelingState.status.percentage }}%</strong>
        </div>
        <div class="question-label-track" role="progressbar" :aria-valuenow="questionLabelingState.status.percentage" aria-valuemin="0" aria-valuemax="100">
          <span :style="{ width: `${questionLabelingState.status.percentage}%` }" />
        </div>
        <small>{{ t(`${questionLabelingState.status.locked} labels are locked. Successful model labels and manual edits are locked automatically; they can only be relabeled after you explicitly unlock them.`, `${questionLabelingState.status.locked} 道标签已锁定；模型成功标注和人工校正结果都会自动锁定，只有明确解除锁定后才允许重新标注。`) }}</small>
      </div>
      <p v-if="questionLabelingState.message" class="api-profile-notice" role="status">{{ questionLabelingState.message }}</p>
      <p v-if="questionLabelingState.error" class="warning" role="alert">{{ questionLabelingState.error }}</p>
      <div v-if="labelManagerOpen" class="question-label-manager">
        <div class="question-label-filter">
          <div class="field">
            <label for="label-search">{{ t('Search labels', '搜索标签') }}</label>
            <input id="label-search" v-model="labelSearch" :placeholder="t('Section, question number or main skill', '篇目、题号或主要考点')" @keyup.enter="loadQuestionLabels">
          </div>
          <button class="button secondary compact" type="button" @click="loadQuestionLabels"><Search :size="15" />{{ t('Search', '搜索') }}</button>
        </div>
        <div v-if="labelRows.length" class="question-label-list">
          <button v-for="row in labelRows" :key="row.question_id" type="button" class="question-label-row" :class="{ unlabeled: !row.primary_skill }" @click="editLabel(row)">
            <span><strong>{{ row.year }} · {{ row.unit_title }}</strong><small>{{ t(`Question ${row.number}`, `第 ${row.number} 题`) }}</small></span>
            <span>{{ row.primary_skill || t('Not labeled yet', '尚未标注') }}{{ row.content_review_required ? t(' · prompt corrected, label needs review', ' · 题面已修正，标签待复核') : '' }}</span>
            <span class="question-label-state"><Lock v-if="row.locked" :size="13" />{{ row.locked ? t('Locked', '已锁定') : t('Can update', '可更新') }}</span>
          </button>
        </div>
        <div v-else class="api-model-empty">{{ t('No questions match the current range.', '当前范围没有符合条件的题目。') }}</div>
      </div>
    </section>

    <div v-if="labelPromptOpen" class="label-editor-overlay" role="dialog" aria-modal="true" aria-labelledby="label-prompt-title">
      <section class="label-editor label-prompt card">
        <header>
          <div><span class="eyebrow">POST-PUBLISH OPTION</span><h2 id="label-prompt-title">{{ t('Run smart labeling now?', '是否立即进行智能标注？') }}</h2></div>
          <button class="button ghost compact" type="button" :aria-label="t('Handle later', '稍后处理')" @click="closeLabelPrompt">{{ t('Later', '稍后') }}</button>
        </header>
        <div class="label-prompt-summary">
          <strong>{{ labelPromptScope?.title }}</strong>
          <span v-if="labelPromptBusy">{{ t('Reading the number of questions to label…', '正在读取待标注数量…') }}</span>
          <span v-else>{{ t(`There are ${labelPromptStatus?.remaining || 0} questions waiting and ${labelPromptStatus?.labeled || 0} already labeled.`, `当前有 ${labelPromptStatus?.remaining || 0} 道题待标注，已标注 ${labelPromptStatus?.labeled || 0} 道`) }}</span>
        </div>
        <ul class="label-prompt-notes">
          <li>{{ t('Only the paper just imported is processed; other years are untouched.', '本次只处理刚刚入库的试卷，不会影响其他年份。') }}</li>
          <li>{{ t('Default API will be used: ', '将使用默认 API：') }}{{ labelPromptModel || t('No model configured', '尚未配置可用模型') }}{{ t(', which consumes tokens.', '，会产生 Token 消耗。') }}</li>
          <li>{{ t('Locked manual labels are not overwritten; the job continues in the background.', '人工锁定的标签不会被覆盖；任务可在后台继续运行。') }}</li>
        </ul>
        <p v-if="labelPromptError" class="warning" role="alert">{{ labelPromptError }}</p>
        <p v-if="!labelPromptBusy && !labelPromptHasModel" class="api-profile-notice">{{ t('No enabled API with a default model was found. The main button opens Models & API.', '未检测到已启用且填写默认模型的 API，点击主按钮将前往“模型与 API”配置。') }}</p>
        <footer>
          <button ref="labelLaterButton" class="button ghost" type="button" @click="closeLabelPrompt">{{ t('Not now', '稍后再说') }}</button>
          <button class="button" type="button" :disabled="labelPromptBusy || Boolean(labelPromptError)" @click="beginPromptedLabeling"><Settings v-if="!labelPromptHasModel" :size="16" /><Sparkles v-else :size="16" />{{ labelPromptHasModel ? t('Label now', '立即智能标注') : t('Open Models & API', '前往模型与 API') }}</button>
        </footer>
      </section>
    </div>

    <div v-if="editingLabel" class="label-editor-overlay" role="presentation" @click.self="editingLabel=null">
      <section class="label-editor card" role="dialog" aria-modal="true" aria-labelledby="label-editor-title">
        <header>
          <div><span class="eyebrow">MANUAL REVIEW</span><h2 id="label-editor-title">{{ t(`${editingLabel.year} · Question ${editingLabel.number}`, `${editingLabel.year} 年第 ${editingLabel.number} 题`) }}</h2></div>
          <button class="button ghost compact" type="button" @click="editingLabel=null">{{ t('Cancel', '取消') }}</button>
        </header>
        <div class="field"><label>{{ t('Primary skill', '主要考点') }}</label><input v-model.trim="editingLabel.primary_skill"></div>
        <div class="field"><label>{{ t('Secondary skills (comma-separated)', '次要考点（逗号分隔）') }}</label><input :value="editingLabel.secondary_skills.join(t(',', '，'))" @input="editingLabel.secondary_skills=splitTags(($event.target as HTMLInputElement).value)"></div>
        <div class="field"><label>{{ t('Common traps (comma-separated)', '常见陷阱（逗号分隔）') }}</label><textarea :value="editingLabel.trap_types.join(t(',', '，'))" rows="2" @input="editingLabel.trap_types=splitTags(($event.target as HTMLTextAreaElement).value)"></textarea></div>
        <div class="field"><label>{{ t('Notes to watch (comma or newline separated)', '注意事项（每条用逗号或换行分隔）') }}</label><textarea :value="editingLabel.attention_points.join('\n')" rows="3" @input="editingLabel.attention_points=splitTags(($event.target as HTMLTextAreaElement).value)"></textarea></div>
        <div class="grid grid-3">
          <div class="field"><label>{{ t('Vocabulary dependency', '词汇依赖') }}</label><select v-model="editingLabel.vocabulary_demand"><option value="low">{{ t('Low', '低') }}</option><option value="medium">{{ t('Medium', '中') }}</option><option value="high">{{ t('High', '高') }}</option></select></div>
          <div class="field"><label>{{ t('Context dependency', '上下文依赖') }}</label><select v-model="editingLabel.context_dependency"><option value="low">{{ t('Low', '低') }}</option><option value="medium">{{ t('Medium', '中') }}</option><option value="high">{{ t('High', '高') }}</option></select></div>
          <div class="field"><label>{{ t('Grammar dependency', '语法依赖') }}</label><select v-model="editingLabel.grammar_dependency"><option value="low">{{ t('Low', '低') }}</option><option value="medium">{{ t('Medium', '中') }}</option><option value="high">{{ t('High', '高') }}</option></select></div>
        </div>
        <label class="default-profile-check"><input v-model="editingLabel.locked" type="checkbox">{{ t('Lock after saving so later batch labeling does not overwrite it', '保存后锁定，后续批量标注不会覆盖') }}</label>
        <footer><small>{{ t('Manually saved content is marked “manual correction”; keeping it locked is recommended.', '人工保存的内容会标记为“人工校正”，默认建议保持锁定。') }}</small><button class="button" type="button" :disabled="labelBusyQuestionId === editingLabel.question_id || !editingLabel.primary_skill.trim()" @click="saveQuestionLabel"><Save :size="16" />{{ t('Save label', '保存标签') }}</button></footer>
      </section>
    </div>

    <div v-if="assistDialogOpen" class="review-overlay" role="dialog" aria-modal="true" :aria-label="t('Model assistance unavailable', '模型辅助不可用')">
      <div class="review-card import-assist-dialog">
        <h3 style="margin-bottom:10px">{{ t('Model assistance unavailable', '模型辅助不可用') }}</h3>
        <p class="lead" style="font-size:0.8125rem;line-height:1.7">{{ t('Local parsing is complete and the draft is kept, so you can review it manually. Reason: ', '本地解析已完成，草稿已保留，可以直接人工审查。原因：') }}{{ assistError }}</p>
        <div v-if="!showModelSelector" style="display:flex;gap:10px;margin-top:20px;justify-content:center">
          <button class="button ghost" @click="assistDialogOpen=false">{{ t('Review manually', '人工审查') }}</button>
          <button class="button" @click="showModelSelector=true;openModelSelector()">{{ t('Choose another model and retry', '选择其他模型重试') }}</button>
        </div>
        <div v-else style="margin-top:16px">
          <label class="field"><span>{{ t('Choose a model', '选择模型') }}</span>
            <select v-model="selectedModelKey" :disabled="assistBusy">
              <option value="" disabled>{{ t('Choose a configured and enabled model', '请选择已配置且启用的模型') }}</option>
              <option v-for="model in selectorModels" :key="`${model.profile_id}|${model.model_id}`" :value="`${model.profile_id}|${model.model_id}`">{{ model.profile_name }} / {{ model.model_id }}</option>
            </select>
          </label>
          <p v-if="!selectorModels.length && !assistBusy" class="lead" style="font-size:0.75rem;margin-top:8px">{{ t('No model is available. Configure and enable an API in Models & API first.', '没有可用模型，请先在“模型设置”中配置并启用 API。') }}</p>
          <div style="display:flex;gap:10px;margin-top:16px;justify-content:center">
            <button class="button ghost" @click="showModelSelector=false">{{ t('Back', '返回') }}</button>
            <button class="button" :disabled="!selectedModelKey || assistBusy" @click="retryAssist">{{ assistBusy ? t('Parsing…', '正在解析…') : t('Retry with this model', '使用该模型重试') }}</button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="importConfirmOpen" class="review-overlay" role="dialog" aria-modal="true" aria-labelledby="single-import-title">
      <div class="review-card import-assist-dialog">
        <h3 id="single-import-title" style="margin-bottom:10px">{{ t('Confirm import', '确认开始导入') }}</h3>
        <p class="lead" style="font-size:0.8125rem;line-height:1.7">
          {{ t('Only one paper can be imported at a time. If one Word / PDF file contains multiple papers, the app generates and imports only the first one by default and ignores the rest.', '当前一次只允许导入一套题目。同一个 Word / PDF 文件如果包含多套真题，系统只会默认生成并导入第 1 套，其余套次会被忽略。') }}
        </p>
        <div style="display:flex;gap:10px;margin-top:20px;justify-content:center">
          <button class="button ghost" type="button" @click="importConfirmOpen=false">{{ t('Cancel', '取消') }}</button>
          <button class="button" type="button" @click="performDocumentUpload(targetProfileId)">{{ t('Import paper 1', '确认导入第 1 套') }}</button>
        </div>
      </div>
    </div>

    <div v-if="importDestinationOpen" class="review-overlay" role="dialog" aria-modal="true" aria-labelledby="import-destination-title">
      <div class="review-card import-assist-dialog">
        <h3 id="import-destination-title">{{ t('Choose import destination', '选择导入位置') }}</h3>
        <p class="lead">{{ t('Detected bank package: ', '检测到题库包：') }}{{ pendingImportKind === 'document' ? selectedFile?.name : selectedEsqFile?.name }}</p>
        <label class="import-assist-toggle"><input v-model="importDestinationMode" type="radio" value="new_profile"><span>{{ t('Create a new profile from the package name (recommended)', '按题库包名称创建新题库配置（推荐）') }}</span></label>
        <p v-if="importDestinationMode === 'new_profile'" class="lead import-file-hint">{{ t('Best for a different exam or subject; it does not switch the current study bank.', '适合导入不同考试或科目的新题库，不会切换当前学习题库。') }}</p>
        <label v-if="importDestinationMode === 'new_profile'" class="field"><span>{{ t('New profile name', '新题库配置名称') }}</span><input v-model.trim="importProfileName" maxlength="80" @keyup.enter="confirmImportDestination"></label>
        <label class="import-assist-toggle"><input v-model="importDestinationMode" type="radio" value="existing_profile"><span>{{ t('Import into an existing profile', '导入已有题库配置') }}</span></label>
        <label v-if="importDestinationMode === 'existing_profile'" class="field"><span>{{ t('Existing profile', '已有题库配置') }}</span><select v-model.number="existingProfileId"><option v-for="profile in questionBankProfilesState.items" :key="profile.id" :value="profile.id">{{ profile.name }}</option></select></label>
        <p v-if="importDestinationError" class="warning" role="alert">{{ importDestinationError }}</p>
        <div style="display:flex;gap:10px;margin-top:20px;justify-content:center"><button class="button ghost" type="button" @click="importDestinationOpen=false">{{ t('Cancel', '取消') }}</button><button class="button" type="button" @click="confirmImportDestination">{{ t('Continue import', '继续导入') }}</button></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.staged-tasks{display:grid;gap:10px;margin-top:12px}.staged-task-row{display:flex;gap:12px;justify-content:space-between;align-items:center;flex-wrap:wrap}.staged-task-row>span{display:grid;gap:4px;min-width:0;overflow-wrap:anywhere}.staged-task-actions{display:flex;gap:8px;flex-wrap:wrap}.staged-task-row small{color:var(--muted)}

.import-source-grid { display:grid; grid-template-columns:minmax(0,1.6fr) minmax(0,1fr) minmax(0,1fr); gap:18px; margin-bottom:24px; align-items:start }
.import-review-grid { display:grid; grid-template-columns:280px minmax(0,1fr); gap:22px; align-items:start; margin-bottom:24px }
.import-source-grid > *, .import-review-grid > * { min-width:0 }
.import-switcher, .import-draft-fields { min-width:0; padding:0; margin:0; border:0 }
.import-draft-fields { display:grid; gap:18px }
.import-page :deep(input[type=file]) { max-width:100%; min-width:0 }
.import-page :deep(.card) { overflow-wrap:anywhere }
.import-page :deep(.import-history-open) { min-width:0; width:100%; text-align:left }
.import-page :deep(.import-history-open > span) { min-width:0 }
.import-page :deep(.import-history-open small) { white-space:normal; overflow-wrap:anywhere }
.import-page :deep(.card > div[style*='justify-content']) { gap:12px; flex-wrap:wrap }
.import-publish-progress { display:flex; gap:10px; align-items:center; position:sticky; top:8px; z-index:5; border-color:var(--primary) }
.import-page :deep(.question-label-workspace) { margin-top:24px }
@media(max-width:1100px) { .import-source-grid { grid-template-columns:repeat(2,minmax(0,1fr)) } .import-source-grid > :first-child { grid-row:span 2 } .import-review-grid { grid-template-columns:240px minmax(0,1fr) } }
@media(max-width:760px) { .import-source-grid, .import-review-grid { grid-template-columns:minmax(0,1fr) } .import-source-grid > :first-child { grid-row:auto } }
</style>

<style scoped>
.staged-tasks{display:grid;gap:10px;margin-top:12px}.staged-task-row{display:flex;gap:12px;justify-content:space-between;align-items:center;flex-wrap:wrap}.staged-task-row>span{display:grid;gap:4px;min-width:0;overflow-wrap:anywhere}.staged-task-actions{display:flex;gap:8px;flex-wrap:wrap}.staged-task-row small{color:var(--muted)}

.import-page{container-type:inline-size}
.import-page>.import-page-head{align-items:flex-end}
.import-page-title{flex-basis:100%;min-width:0}
.import-section-back{border:0;background:transparent;cursor:pointer}
.import-section-back:hover:not(:disabled){color:var(--primary);background:var(--primary-faint)}
.import-section-back:disabled{opacity:.5;cursor:not-allowed}
.import-nav{display:flex;justify-content:flex-end;align-items:center;flex-wrap:wrap;gap:8px;margin:0}
.import-nav .button{white-space:nowrap}
.import-home,.import-records-section{margin-bottom:24px}
.import-export{margin-bottom:24px}
.import-section-title{display:flex;align-items:center;gap:12px;flex:1 1 auto;min-width:0;margin:0 0 10px;color:var(--ink-soft);font-family:var(--font-editorial);font-size:1rem;font-style:italic;font-weight:500;letter-spacing:.01em;line-height:1.4}
.import-section-title::after{content:"";flex:1 1 auto;height:1px;background:var(--line)}
.import-section-head{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.import-section-head .import-section-title{margin:0}
.import-section-action{flex:none;color:var(--muted);gap:4px !important;padding-inline:8px !important}
.import-section-action:hover:not(:disabled){color:var(--primary);background:transparent}
.import-entrances{display:grid;gap:0;overflow:hidden;border:1px solid var(--line-strong);border-radius:8px;background:var(--surface);box-shadow:0 1px 0 color-mix(in srgb,var(--ink) 5%,transparent)}
.import-entrance{display:grid;grid-template-columns:36px minmax(0,1fr) 20px;align-items:center;gap:12px;width:100%;min-height:64px;padding:10px 14px;border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;color:var(--ink);font:inherit;text-align:left;cursor:pointer;transition:background-color .16s ease}
.import-entrance:last-child{border-bottom:0}
.import-entrance:hover:not(:disabled),.import-entrance:focus-visible{background:var(--marker-faint)}
.import-entrance:focus-visible{outline:2px solid var(--primary);outline-offset:-2px}
.import-entrance:disabled{opacity:.5;cursor:not-allowed}
.import-row-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:5px;background:var(--primary-soft);color:var(--primary);transition:background-color .16s ease,color .16s ease}
.import-row-icon>svg{width:18px;height:18px;stroke-width:1.8}
.import-row-copy{display:grid;gap:2px;min-width:0}
.import-row-copy strong{color:var(--ink);font-family:var(--font-display);font-size:1rem;font-weight:560;letter-spacing:-.005em;line-height:1.35;overflow-wrap:anywhere}
.import-row-copy small{color:var(--muted);font-family:var(--font-ui);font-size:.79rem;line-height:1.45;overflow-wrap:anywhere;text-wrap:pretty}
.import-row-chevron{justify-self:end;color:var(--muted);transition:transform .16s ease,color .16s ease}
.import-entrance:hover:not(:disabled) .import-row-icon,.import-entrance:focus-visible .import-row-icon{background:var(--ink);color:var(--surface)}
.import-entrance:hover:not(:disabled) .import-row-chevron,.import-entrance:focus-visible .import-row-chevron{color:var(--primary);transform:translateX(2px)}
.import-records{overflow:hidden;border:1px solid var(--line-strong);border-radius:8px;background:var(--surface);box-shadow:0 1px 0 color-mix(in srgb,var(--ink) 5%,transparent)}
.import-records.is-empty{padding:14px 16px}
.import-records-empty{margin:0;color:var(--muted);font-size:.84rem;line-height:1.55}
.import-record-row{display:flex;align-items:center;gap:8px;min-width:0;min-height:58px;padding:0 10px 0 14px;border-bottom:1px solid var(--line);transition:background-color .16s ease}
.import-record-row:last-child{border-bottom:0}
.import-record-row:hover{background:var(--marker-faint)}
.import-record-open{display:flex;align-items:center;gap:12px;flex:1 1 auto;min-width:0;padding:10px 0;border:0;border-radius:5px;background:transparent;color:var(--ink);font:inherit;text-align:left;cursor:pointer}
.import-record-open:focus-visible{outline:2px solid var(--primary);outline-offset:-2px}
.import-record-open:disabled{opacity:.5;cursor:not-allowed}
.import-record-row:hover .import-row-icon{background:var(--ink);color:var(--surface)}
.import-export-card{overflow:hidden}
.import-export-head{display:grid;grid-template-columns:36px minmax(0,1fr);align-items:start;gap:12px;padding:14px 16px}
.import-export-actions{display:flex;flex-wrap:wrap;gap:8px;padding:11px 16px;border-top:1px solid var(--line)}
.source-heading{display:flex;align-items:center;gap:12px;min-width:0}.source-heading>svg{box-sizing:content-box;width:18px;height:18px;padding:9px;border-radius:5px;background:var(--primary-soft);color:var(--primary);flex:0 0 auto}.source-heading h2,.source-heading h3{margin:0;color:var(--ink);font-family:var(--font-display);font-size:1rem;font-weight:600;letter-spacing:-.01em;line-height:1.35}
.import-page .import-source-grid,.import-page .import-review-grid{grid-template-columns:minmax(0,1fr)}.import-page .import-source-grid>:first-child{grid-row:auto}
.document-upload-details summary,.import-attachments summary{cursor:pointer;font-weight:650;min-height:44px;align-content:center}.document-upload-details summary>.source-heading,.import-attachments summary>.source-heading{display:inline-flex;vertical-align:middle}.import-attachments-count{margin-left:-4px;color:var(--muted);font-family:var(--font-ui);font-size:.76rem;font-weight:500;line-height:1.4;white-space:nowrap}.document-upload-fields{display:grid;gap:14px;padding-top:12px}
.import-page .question-label-workspace{margin-top:0}
.import-waiting-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:7px;min-height:220px;padding:32px 24px;border-style:dashed;text-align:center}
.import-waiting-icon{width:44px;height:44px;margin-bottom:4px;display:grid;place-items:center;border:1px solid var(--line);border-radius:11px;background:var(--bg-soft);color:var(--muted)}
.import-waiting-empty strong{color:var(--ink);font-family:var(--font-display);font-size:.98rem;font-weight:650;letter-spacing:-.015em}
.import-waiting-empty p{margin:0;max-width:430px;color:var(--muted);font-family:var(--font-ui);font-size:.82rem;line-height:1.6}
.import-page :deep(.api-model-row){flex-wrap:wrap;gap:12px}.import-page :deep(.api-model-row>span){min-width:0;overflow-wrap:anywhere}.import-page :deep(.draft-unit-head){flex-wrap:wrap}
.import-doc-file{display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;gap:12px;padding:12px 14px;border:1px dashed var(--line-strong);border-radius:8px;background:var(--surface);transition:border-color .18s ease,background-color .18s ease}
.import-doc-file.selected{border-style:solid;border-color:color-mix(in srgb,var(--primary) 34%,var(--line));background:var(--primary-faint)}
.import-doc-file-icon{display:grid;place-items:center;width:36px;height:36px;border-radius:5px;background:var(--primary-soft);color:var(--primary)}.import-doc-file-icon>svg{width:18px;height:18px;stroke-width:1.8}
.import-doc-file-copy{display:grid;gap:2px;min-width:0}
.import-doc-file-copy strong{color:var(--ink);font-size:.88rem;font-weight:600;line-height:1.4;overflow-wrap:anywhere}
.import-doc-file-copy small{color:var(--muted);font-size:.76rem;line-height:1.5;text-wrap:pretty}
.import-doc-file-button{position:relative;cursor:pointer}
.import-doc-file-button:focus-within{outline:2px solid var(--primary);outline-offset:2px}
.import-assist-group{display:grid;gap:8px}
.import-assist-title{margin:0;color:var(--muted);font-size:.72rem;font-weight:650;letter-spacing:.06em;text-transform:uppercase}
.import-assist-option{display:grid;grid-template-columns:18px minmax(0,1fr);gap:10px;align-items:start;padding:11px 13px;border:1px solid var(--line);border-radius:8px;background:var(--surface);cursor:pointer}
.import-assist-option input{margin:2px 0 0;accent-color:var(--primary)}
.import-assist-option span{display:grid;gap:2px;min-width:0}
.import-assist-option strong{color:var(--ink);font-size:.84rem;font-weight:600;line-height:1.45;text-wrap:pretty}
.import-assist-option small{color:var(--muted);font-size:.75rem;line-height:1.5;text-wrap:pretty}
.import-assist-option.disabled{opacity:.55;cursor:not-allowed}
.import-doc-submit{width:100%}
@media (max-width:560px){.import-doc-file{grid-template-columns:40px minmax(0,1fr)}.import-doc-file-button{grid-column:1 / -1;justify-self:start}}
@container(max-width:700px){.import-page :deep(.import-label-controls){grid-template-columns:1fr}.import-page :deep(.draft-field-grid),.import-page :deep(.draft-options-grid){grid-template-columns:1fr}}
@container(max-width:600px){.import-nav{margin-left:auto;max-width:100%;gap:8px;flex-wrap:wrap}.import-nav .button{max-width:100%;white-space:normal}.import-record-row{flex-wrap:wrap;padding-block:4px}.import-section-head{flex-wrap:wrap}}
</style>
