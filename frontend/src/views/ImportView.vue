<script setup lang="ts">
import {
  ArrowLeft,
  ChevronRight,
  Download,
  FileArchive,
  FileCheck2,
  FileUp,
  History,
  PackageOpen,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, onUnmounted, onActivated, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, del, get, post } from '../api'
import { confirmDialog } from '../platform/dialogs'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import PaperPackageImportDialog from '../components/PaperPackageImportDialog.vue'
import { loadQuestionBankProfiles, questionBankProfilesState } from '../services/questionBankProfiles'
import { useUiLanguage } from '../services/uiLanguage'

const router = useRouter()
const route = useRoute()
const { t } = useUiLanguage()
type ImportSection = 'home' | 'pack' | 'history'
const sectionTitles = computed<Record<ImportSection, string>>(() => ({
  home: t('Import', '导入题库'),
  pack: t('Import bank package', '导入题库包'),
  history: t('Import history', '导入记录'),
}))
const sectionSubtitles = computed<Record<ImportSection, string>>(() => ({
  home: t('Bring in papers and bank packages. Review everything before it joins your library.', '导入试卷或题库包，所有内容在批准入库前都可以先校对。'),
  pack: t('Upload a .zip bank package, check the preview and resolve year conflicts before publishing.', '上传 .zip 题库包，先预览内容并处理年份冲突，再发布到本地题库。'),
  history: t('Reopen a bank package draft to review it, or remove drafts you no longer need.', '可重新打开题库包草稿继续校对，或删除不再需要的草稿。'),
}))
const section = computed<ImportSection>(() => {
  const value = String(route.query.section || '')
  if (value === 'esq') return 'pack'
  return ['pack', 'history'].includes(value) ? value as ImportSection : 'home'
})
function goToSection(value: ImportSection) {
  if (busy.value) return
  const query = { ...route.query }
  delete query.packImportId
  delete query.esqImportId
  if (value === 'home') delete query.section
  else query.section = value
  void router.push({ path: route.path, query })
}
watch(section, async () => {
  await nextTick()
  window.scrollTo({ top: 0, behavior: 'instant' })
})

const busy = ref(false)
const publishStage = ref('')
const publishSeconds = ref(0)
let publishTimer: ReturnType<typeof setInterval> | undefined
const error = ref('')
const notice = ref('')
const packageImportOpen = ref(false)
const packJobs = ref<any[]>([])
const stagedPackTasks = ref<any[]>([])
const packCurrent = ref<any>(null)
const selectedPackFile = ref<File | null>(null)
const packResolutions = ref<Record<string, 'keep_existing' | 'replace_with_imported'>>({})
const importDestinationOpen = ref(false)
const importDestinationMode = ref<'new_profile' | 'existing_profile'>('new_profile')
const importProfileName = ref('')
const existingProfileId = ref(0)
const importDestinationError = ref('')
const targetProfileId = ref(0)
let importActivatedOnce = false
const packDestinationName = computed(() => questionBankProfilesState.items.find(profile => Number(profile.id) === Number(packCurrent.value?.profile_id))?.name || t('Unrecognized bank', '未识别题库'))

function onPaperPackageImported(result: any) {
  const title = result?.paper?.title || t('Paper', '试卷')
  if (result?.mode === 'update') {
    const summary = result?.diff?.summary || {}
    notice.value = t(`Updated existing paper “${title}”: +${summary.questions_added ?? 0} added / ${summary.questions_updated ?? 0} updated / ${summary.questions_removed ?? 0} removed questions; subjective added ${result?.subjective_created ?? 0}, updated ${result?.subjective_updated ?? 0}.`, `已更新已有试卷「${title}」：题目新增 ${summary.questions_added ?? 0} / 更新 ${summary.questions_updated ?? 0} / 移除 ${summary.questions_removed ?? 0}；主观题新建 ${result?.subjective_created ?? 0} 题、更新 ${result?.subjective_updated ?? 0} 题。`)
    return
  }
  notice.value = t(`Whole paper “${title}” imported: ${result?.objective_units || 0} objective units / ${result?.objective_questions || 0} questions; ${result?.subjective_created ?? 0} subjective questions added${result?.subjective_updated ? `, ${result.subjective_updated} updated` : ''}.`, `整卷「${title}」导入完成：客观题 ${result?.objective_units || 0} 个单元 / ${result?.objective_questions || 0} 题；主观题新建 ${result?.subjective_created ?? 0} 题${result?.subjective_updated ? `，更新 ${result.subjective_updated} 题` : ''}。`)
}

async function refreshImports() {
  try { await Promise.all([loadPackJobs(), loadStagedPackTasks()]) }
  catch (cause) { error.value = String(cause) }
}
const recentImports = computed(() => [...packJobs.value].sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')) || Number(b.id) - Number(a.id)))
function importStatusText(status: string) {
  if (status === 'published') return t('Published', '已入库')
  if (status === 'draft' || status === 'ready') return t('Needs review', '待校对')
  if (status === 'preview') return t('Ready to publish', '待发布')
  if (status === 'failed') return t('Failed', '失败')
  if (status === 'processing') return t('Processing', '处理中')
  return status || t('Needs review', '待校对')
}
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
async function loadStagedPackTasks() {
  try {
    const tasks = await get<any[]>('/question-banks/imports/staged')
    stagedPackTasks.value = Array.isArray(tasks) ? tasks : []
  } catch { stagedPackTasks.value = [] }
}
async function resumeStagedTask(task: any) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result: any = await post('/question-banks/imports/staged/resume', { stage_id: task.stage_id })
    await loadQuestionBankProfiles()
    packCurrent.value = await get(`/question-banks/imports/${result.id}`)
    packResolutions.value = {}
    notice.value = t('Continued parsing the bank package. Review the preview below before publishing.', '已继续解析该题库包，请在下方预览中确认发布')
    await loadPackJobs()
    await loadStagedPackTasks()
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
    await loadStagedPackTasks()
  } catch (cause) { error.value = String(cause) }
  finally { busy.value = false }
}

async function loadPackJobs() { packJobs.value = await get('/question-banks/imports') }

async function handleProfileChanged() {
  targetProfileId.value = questionBankProfilesState.activeId
  packCurrent.value = null
  await refreshImports()
}

onMounted(async () => {
  try {
    await loadQuestionBankProfiles()
    targetProfileId.value = questionBankProfilesState.activeId
    await refreshImports()
    const requestedPackImportId = Number(route.query.packImportId ?? route.query.esqImportId)
    if (Number.isInteger(requestedPackImportId) && requestedPackImportId > 0) {
      await openPackJob(requestedPackImportId)
    }
  } catch (cause) {
    error.value = String(cause)
  }
})

onActivated(async () => {
  if (!importActivatedOnce) { importActivatedOnce = true; return }
  if (busy.value) return
  try {
    if (targetProfileId.value !== questionBankProfilesState.activeId) { await handleProfileChanged(); return }
    await refreshImports()
    const requested = Number(route.query.packImportId ?? route.query.esqImportId)
    if (Number.isInteger(requested) && requested > 0) await openPackJob(requested)
  } catch (cause) { error.value = String(cause) }
})
function protectRunningImport(event: BeforeUnloadEvent) {
  if (!busy.value) return
  event.preventDefault(); event.returnValue = ''
}
onMounted(() => window.addEventListener('beforeunload', protectRunningImport))
onUnmounted(() => window.removeEventListener('beforeunload', protectRunningImport))

function suggestedProfileName(file: File) {
  return file.name.replace(/\.[^.]+$/, '').trim().slice(0, 80) || t('New question bank', '新题库')
}

function uploadPack() {
  if (busy.value || !selectedPackFile.value) return
  importDestinationMode.value = 'new_profile'
  importProfileName.value = suggestedProfileName(selectedPackFile.value)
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
  await performPackUpload(profileId)
}

async function performPackUpload(profileId: number) {
  if (busy.value || !selectedPackFile.value) return
  busy.value = true; error.value = ''
  const form = new FormData(); form.append('file', selectedPackFile.value)
  form.append('profile_id', String(profileId))
  try {
    const result: any = await api('/question-banks/imports', { method: 'POST', body: form })
    packCurrent.value = await get(`/question-banks/imports/${result.id}`)
    packResolutions.value = {}
    await loadPackJobs()
    notice.value = t('The bank package passed validation. Resolve conflicts, then publish.', '题库包已完成校验，请检查冲突后发布')
  } catch (e) { error.value = String(e) }
  finally { await loadStagedPackTasks(); busy.value = false }
}

async function removeImportJob(job: any) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    if (!await confirmDialog({ title: t('Delete import draft?', '删除导入草稿'), message: t(`Move the incomplete import “${job.filename}” and its original files to Trash?`, `将未完成导入“${job.filename}”及原始文件移入回收站？`), confirmLabel: t('Move to Trash', '移入回收站'), cancelLabel: t('Cancel', '取消'), danger: true })) return
    await del(`/question-banks/imports/${job.id}`)
    if (packCurrent.value?.id === job.id) packCurrent.value = null
    await loadPackJobs()
  } catch (cause) {
    error.value = String(cause)
  } finally { busy.value = false }
}

async function openPackJob(id: number) {
  goToSection('pack')
  if (Number(packCurrent.value?.id) === id) return
  if (busy.value) return
  try {
    const job = await get(`/question-banks/imports/${id}`)
    packCurrent.value = job
    packResolutions.value = {}
  } catch (cause) { error.value = String(cause) }
}

function closePackPreview() {
  if (busy.value) return
  packCurrent.value = null
  packResolutions.value = {}
}

function conflictAction(paperKey: string, action: 'keep_existing' | 'replace_with_imported') {
  packResolutions.value = { ...packResolutions.value, [paperKey]: action }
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
onUnmounted(() => { clearInterval(publishTimer) })

async function publishPack() {
  if (busy.value || !packCurrent.value || packCurrent.value.status === 'published') return
  const conflicts = packCurrent.value.preview?.conflicts?.filter((item: any) => item.existing) || []
  const missing = conflicts.filter((item: any) => !packResolutions.value[item.paperKey])
  if (missing.length) {
    error.value = t(`Choose how to handle the conflicting papers first: ${missing.map((item: any) => item.year).join(', ')}`, `请先决定冲突题库的处理方式：${missing.map((item: any) => item.year).join('、')} 年`)
    return
  }
  busy.value = true; error.value = ''
  try {
    beginPublishProgress(t('Publishing bank package', '正在发布题库包'))
    const resolutions = Object.entries(packResolutions.value).map(([paper_key, action]) => ({ paper_key, action }))
    const result: any = await post(`/question-banks/imports/${packCurrent.value.id}/publish`, {
      resolutions,
      import_ai_labels: true,
    })
    notice.value = t(`Bank package published${result.subjectiveCreated || result.subjectiveUpdated ? `; subjective: ${result.subjectiveCreated || 0} added, ${result.subjectiveUpdated || 0} updated` : ''}`, `题库包已发布${result.subjectiveCreated || result.subjectiveUpdated ? `；主观题新建 ${result.subjectiveCreated || 0} 题、更新 ${result.subjectiveUpdated || 0} 题` : ''}`)
    packCurrent.value.status = 'published'
    await loadPackJobs()
  } catch (e) { error.value = String(e) }
  finally { endPublishProgress(); busy.value = false }
}

async function exportPack(includeLabels = false) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const response = await fetch(`/api/question-banks/export?include_answers=true&include_labels=${includeLabels}`)
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'english-practice-question-bank.zip'
    anchor.click()
    URL.revokeObjectURL(url)
    notice.value = t('Question bank exported (including subjective questions and images when present)', '题库已导出（包含主观题与配图）')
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
          <h1>{{ sectionTitles[section] }}</h1>
        </div>
        <p class="settings-subtitle">{{ sectionSubtitles[section] }}</p>
      </div>
      <div class="settings-subpage-actions import-nav">
        <button v-if="section !== 'history'" class="button secondary" type="button" :disabled="busy" @click="goToSection('history')"><History :size="16" />{{ t('Import history', '导入记录') }}</button>
      </div>
    </header>
    <fieldset class="import-switcher" :disabled="busy"><QuestionBankSwitcher :show-management="false" @changed="handleProfileChanged" /></fieldset>
    <div v-if="publishStage" class="import-publish-progress card" role="status" aria-live="polite"><RefreshCw :size="17" /><span>{{ publishStage }} · {{ publishSeconds }}{{ t('s — you can switch pages while this continues in the background.', ' 秒，可切换页面，后台继续处理。') }}</span></div>
    <div v-if="error" class="warning" role="alert">{{ error }}</div><div v-if="notice" class="card" style="margin-bottom:16px;color:var(--success)">{{ notice }}</div>

    <section v-if="section === 'home'" class="import-home">
      <h2 class="import-section-title">{{ t('Import methods', '导入方式') }}</h2>
      <div class="import-entrances">
        <button class="import-entrance" type="button" :disabled="busy" @click="packageImportOpen = true">
          <span class="import-row-icon" aria-hidden="true"><PackageOpen :size="18" /></span>
          <span class="import-row-copy"><strong>{{ t('Paper pack', '整卷包') }}</strong><small>{{ t('AI recognition for PDFs · direct pack import', 'AI 识图 PDF/图片 · 整卷包直接导入') }}</small></span>
          <ChevronRight class="import-row-chevron" :size="18" aria-hidden="true" />
        </button>
        <button class="import-entrance" type="button" :disabled="busy" @click="goToSection('pack')">
          <span class="import-row-icon" aria-hidden="true"><FileArchive :size="18" /></span>
          <span class="import-row-copy"><strong>{{ t('Import bank package', '导入题库包') }}</strong><small>{{ t('Validated packages · year conflicts', '题库包校验 · 年份冲突处理') }}</small></span>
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
        <div v-for="job in (section === 'home' ? recentImports.slice(0, 4) : recentImports)" :key="job.id" class="import-record-row">
          <button class="import-record-open" type="button" :disabled="busy" @click="openPackJob(job.id)">
            <span class="import-row-icon" aria-hidden="true"><FileArchive :size="18" /></span>
            <span class="import-row-copy"><strong>{{ job.display_name || job.filename }}</strong><small>{{ t('Bank package', '题库包') }} · {{ importStatusText(job.status) }}</small></span>
          </button>
          <button v-if="section === 'history'" class="button ghost danger compact" type="button" :disabled="busy" :aria-label="t('Delete draft: ', '删除草稿：') + job.filename" @click="removeImportJob(job)"><Trash2 :size="16" /></button>
        </div>
      </div>
    </section>
    <section v-show="section === 'pack'" class="import-source-grid">
        <div class="card">
          <details :open="!packCurrent" class="document-upload-details"><summary><span class="source-heading"><FileArchive :size="22" /><h2>{{ t('Bank package', '题库包') }}</h2></span></summary><div class="document-upload-fields">
          <div class="import-doc-file" :class="{ selected: selectedPackFile }">
            <span class="import-doc-file-icon" aria-hidden="true"><FileArchive :size="20" /></span>
            <div class="import-doc-file-copy">
              <strong>{{ selectedPackFile ? selectedPackFile.name : t('Choose a .zip bank package', '选择题库包（.zip）') }}</strong>
              <small>{{ t('ZIP bank package only. Packages are previewed first and never replace your library automatically.', '仅支持 .zip 题库包；会先进入预览，不会自动覆盖本地题库。') }}</small>
            </div>
            <label class="button secondary compact import-doc-file-button">
              <input class="sr-only" type="file" accept=".zip,application/zip" @change="selectedPackFile=($event.target as HTMLInputElement).files?.[0] || null">
              {{ selectedPackFile ? t('Change file', '更换文件') : t('Choose file', '选择文件') }}
            </label>
          </div>
          <button class="button secondary" style="width:100%" :disabled="!selectedPackFile || busy" @click="uploadPack"><FileArchive :size="16" />{{ busy ? t('Validating…', '正在校验…') : t('Upload bank package', '上传题库包') }}</button>
<div v-if="stagedPackTasks.length" class="staged-tasks">
<div v-for="task in stagedPackTasks" :key="task.stage_id" class="staged-task-row">
<span><b>{{ task.filename }}</b><small>{{ stagedTaskSize(task.archive_bytes) }} · {{ stagedTaskPhase(task) }}</small></span>
<div class="staged-task-actions"><button class="button secondary compact" :disabled="busy || !task.complete || task.phase === 'parsing'" @click="resumeStagedTask(task)">{{ t('Resume', '继续解析') }}</button><button class="button ghost danger compact" :disabled="busy || task.phase === 'parsing'" @click="discardStagedTask(task)">{{ t('Remove', '删除暂存') }}</button></div>
</div></div>
          </div></details>
        </div>
    </section>
    <section v-if="section === 'home' || section === 'pack'" class="import-export">
        <div class="card import-export-card">
          <div class="import-export-head">
            <span class="import-row-icon" aria-hidden="true"><Download :size="18" /></span>
            <span class="import-row-copy">
              <strong>{{ t('Export question bank', '题库包导出') }}</strong>
              <small>{{ t('Exports every published paper, answer key, subjective question and writing image. Practice history, vocabulary and API settings are not included.', '默认导出全部正式题库、标准答案、主观题及作文配图，不包含做题记录、单词本和 API 配置。') }}</small>
            </span>
          </div>
          <div class="import-export-actions">
            <button class="button secondary compact" :disabled="busy" @click="exportPack(false)"><Download :size="15" />{{ t('Export bank', '导出题库') }}</button>
            <button class="button ghost compact" :disabled="busy" @click="exportPack(true)"><Sparkles :size="15" />{{ t('Export with AI labels', '导出含 AI 标签题库包') }}</button>
          </div>
        </div>
    </section>
    <div class="import-review-grid">
      <section v-if="section === 'pack' && packCurrent?.preview" class="grid">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div><span class="pill">{{ t('Bank package', '题库包') }}</span><h2 style="margin-top:12px">{{ packCurrent.preview.title }}</h2><p class="lead" style="font-size:0.75rem;margin-top:7px">{{ t('Target bank', '导入目标题库') }}: {{ packDestinationName }} · {{ t('Publisher', '发布者') }}: {{ packCurrent.preview.publisher }} · {{ packCurrent.preview.contentVersion }}</p></div>
            <button class="button" :disabled="busy || packCurrent.status === 'published'" @click="publishPack"><FileCheck2 :size="17" />{{ packCurrent.status === 'published' ? t('Published', '已入库') : t('Publish package', '发布题库包') }}</button><button class="button secondary" :disabled="busy" @click="closePackPreview">{{ t('Close preview', '关闭预览') }}</button>
          </div>
          <div class="grid grid-5" style="margin-top:18px">
            <div class="stat-card card"><span class="stat-label">{{ t('Papers', '年份') }}</span><strong>{{ packCurrent.preview.totals.papers }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Units', '篇目') }}</span><strong>{{ packCurrent.preview.totals.units }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Questions', '题目') }}</span><strong>{{ packCurrent.preview.totals.questions }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Assets', '资源') }}</span><strong>{{ packCurrent.preview.totals.assets }}</strong></div>
            <div class="stat-card card"><span class="stat-label">{{ t('Subjective', '主观题') }}</span><strong>{{ packCurrent.preview.totals.subjective ?? 0 }}</strong></div>
          </div>
        </div>
        <div class="card">
          <h3>{{ t('Resolve conflicts', '冲突处理') }}</h3>
          <p class="lead" style="font-size:0.75rem;margin:8px 0 14px">{{ t('Existing years need an explicit choice. Nothing is replaced automatically.', '本地已存在的年份必须明确选择，程序不会自动替换。') }}</p>
          <div v-for="item in packCurrent.preview.conflicts" :key="item.paperKey" class="api-model-row">
            <div><strong>{{ item.year }}</strong><div class="lead" style="font-size:0.75rem">{{ item.title }}</div></div>
            <div v-if="item.existing" style="display:flex;gap:6px">
              <button class="button compact" :class="{secondary:packResolutions[item.paperKey] !== 'replace_with_imported'}" @click="conflictAction(item.paperKey,'replace_with_imported')">{{ t('Replace', '替换') }}</button>
              <button class="button compact" :class="{secondary:packResolutions[item.paperKey] !== 'keep_existing'}" @click="conflictAction(item.paperKey,'keep_existing')">{{ t('Keep local', '保留本地') }}</button>
            </div>
            <span v-else class="pill">{{ t('New', '新增') }}</span>
          </div>
        </div>
      </section>
      <div v-if="section === 'pack' && !packCurrent?.preview" class="card empty import-waiting-empty">
        <span class="import-waiting-icon" aria-hidden="true"><FileUp :size="22" /></span>
        <strong>{{ t('Waiting for a bank package', '等待导入题库包') }}</strong>
        <p>{{ t('Upload a .zip bank package or select an import record to review it here.', '上传 .zip 题库包或选择一条导入记录后，在这里预览并发布。') }}</p>
      </div>
    </div>

    <div v-if="importDestinationOpen" class="review-overlay" role="dialog" aria-modal="true" aria-labelledby="import-destination-title">
      <div class="review-card import-assist-dialog">
        <h3 id="import-destination-title">{{ t('Choose import destination', '选择导入位置') }}</h3>
        <p class="lead">{{ t('Detected bank package: ', '检测到题库包：') }}{{ selectedPackFile?.name }}</p>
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

.import-source-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:18px;margin-bottom:24px;align-items:start}
.import-review-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:22px;align-items:start;margin-bottom:24px}
.import-source-grid>*,.import-review-grid>*{min-width:0}
.import-switcher{min-width:0;padding:0;margin:0;border:0}
.import-page{container-type:inline-size}
.import-page :deep(input[type=file]){max-width:100%;min-width:0}
.import-page :deep(.card){overflow-wrap:anywhere}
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
.import-export-card{overflow:hidden;padding:0}
.import-export-head{display:grid;grid-template-columns:36px minmax(0,1fr);align-items:start;gap:12px;padding:14px}
.import-export-actions{display:flex;flex-wrap:wrap;gap:8px;padding:11px 14px;border-top:1px solid var(--line)}
.source-heading{display:flex;align-items:center;gap:12px;min-width:0}.source-heading>svg{box-sizing:content-box;width:18px;height:18px;padding:9px;border-radius:5px;background:var(--primary-soft);color:var(--primary);flex:0 0 auto}.source-heading h2,.source-heading h3{margin:0;color:var(--ink);font-family:var(--font-display);font-size:1rem;font-weight:600;letter-spacing:-.01em;line-height:1.35}
.document-upload-details summary{cursor:pointer;font-weight:650;min-height:44px;align-content:center}.document-upload-details summary>.source-heading{display:inline-flex;vertical-align:middle}.document-upload-fields{display:grid;gap:14px;padding-top:12px}
.import-waiting-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:7px;min-height:220px;padding:32px 24px;border-style:dashed;text-align:center}
.import-waiting-icon{width:44px;height:44px;margin-bottom:4px;display:grid;place-items:center;border:1px solid var(--line);border-radius:11px;background:var(--bg-soft);color:var(--muted)}
.import-waiting-empty strong{color:var(--ink);font-family:var(--font-display);font-size:.98rem;font-weight:650;letter-spacing:-.015em}
.import-waiting-empty p{margin:0;max-width:430px;color:var(--muted);font-family:var(--font-ui);font-size:.82rem;line-height:1.6}
.import-page :deep(.api-model-row){flex-wrap:wrap;gap:12px}.import-page :deep(.api-model-row>span){min-width:0;overflow-wrap:anywhere}
.import-doc-file{display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;gap:12px;padding:12px 14px;border:1px dashed var(--line-strong);border-radius:8px;background:var(--surface);transition:border-color .18s ease,background-color .18s ease}
.import-doc-file.selected{border-style:solid;border-color:color-mix(in srgb,var(--primary) 34%,var(--line));background:var(--primary-faint)}
.import-doc-file-icon{display:grid;place-items:center;width:36px;height:36px;border-radius:5px;background:var(--primary-soft);color:var(--primary)}.import-doc-file-icon>svg{width:18px;height:18px;stroke-width:1.8}
.import-doc-file-copy{display:grid;gap:2px;min-width:0}
.import-doc-file-copy strong{color:var(--ink);font-size:.88rem;font-weight:600;line-height:1.4;overflow-wrap:anywhere}
.import-doc-file-copy small{color:var(--muted);font-size:.76rem;line-height:1.5;text-wrap:pretty}
.import-doc-file-button{position:relative;cursor:pointer}
.import-doc-file-button:focus-within{outline:2px solid var(--primary);outline-offset:2px}
@media (max-width:560px){.import-doc-file{grid-template-columns:40px minmax(0,1fr)}.import-doc-file-button{grid-column:1 / -1;justify-self:start}}
@container(max-width:600px){.import-nav{margin-left:auto;max-width:100%;gap:8px;flex-wrap:wrap}.import-nav .button{max-width:100%;white-space:normal}.import-record-row{flex-wrap:wrap;padding-block:4px}.import-section-head{flex-wrap:wrap}}
</style>
