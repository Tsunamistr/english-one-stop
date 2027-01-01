import { computed, onBeforeUnmount, ref, type Ref } from 'vue'
import { api, get, post } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { normalizeManifest, type PaperPackageDraft, type PreviewSection } from '../services/paperPackageImport'
import { readSession, writeSession } from '../services/storageKeys'
import { useUiLanguage } from '../services/uiLanguage'

export type PaperImportState = {
  importMode: Ref<'ai' | 'package'>
  packageName: Ref<string>
  packageDraft: Ref<PaperPackageDraft | null>
  previewSections: Ref<PreviewSection[]>
  parseWarnings: Ref<string[]>
  validateResult: Ref<any>
  result: Ref<any>
  error: Ref<string>
  busy: Ref<boolean>
  updateExisting: Ref<boolean>
  validatePackage: (showErrors?: boolean) => Promise<any>
}

export function usePaperExtraction(state: PaperImportState) {
  const { t } = useUiLanguage()
  const aiFileInput = ref<HTMLInputElement | null>(null)
  const aiAnswerInput = ref<HTMLInputElement | null>(null)
  const aiFiles = ref<File[]>([])
  const aiAnswerFiles = ref<File[]>([])
  const aiJob = ref<any>(null)
  const aiElapsed = ref(0)
  const aiStarting = ref(false)
  const aiCommandBusy = ref(false)
  const lastReadyJob = ref<any>(null)
  let aiPollTimer: number | null = null
  let aiTickTimer: number | null = null
  let aiPolling = false

  const aiRunning = computed(() => aiStarting.value || ['queued', 'processing'].includes(String(aiJob.value?.status || '')))
  const aiFileNames = computed(() => aiFiles.value.map(file => file.name).join(', '))
  const aiAnswerNames = computed(() => aiAnswerFiles.value.map(file => file.name).join(', '))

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

  function resetExtractionState() {
    stopAiTimers()
    aiStarting.value = false
    aiCommandBusy.value = false
    aiFiles.value = []
    aiAnswerFiles.value = []
    aiJob.value = null
    aiElapsed.value = 0
    lastReadyJob.value = null
    if (aiFileInput.value) aiFileInput.value.value = ''
    if (aiAnswerInput.value) aiAnswerInput.value.value = ''
  }

  function chooseAiFiles(event: Event) {
    const input = event.target as HTMLInputElement
    aiFiles.value = Array.from(input.files || [])
    input.value = ''
    aiJob.value = null
    lastReadyJob.value = null
    state.error.value = ''
    state.parseWarnings.value = []
    state.validateResult.value = null
    state.updateExisting.value = false
    state.result.value = null
    state.packageDraft.value = null
    state.previewSections.value = []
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
      state.error.value = t('AI recognition returned no result. Try again.', 'AI 识别没有返回结果，请重试。')
      return
    }
    try {
      const normalized = await normalizeManifest(extracted.manifest)
      if (!normalized.previews.length) throw new Error(t('The recognition result has no importable sections', '识别结果中没有可导入的 section'))
      state.packageDraft.value = normalized.draft
      state.previewSections.value = normalized.previews
      state.updateExisting.value = false
      state.parseWarnings.value = Array.from(new Set<string>([
        ...(Array.isArray(extracted.warnings) ? extracted.warnings : []),
        ...normalized.warnings,
      ]))
      state.packageName.value = aiFileNames.value || (Array.isArray(job?.files) ? job.files.join(', ') : '') || t('AI result', 'AI 识别结果')
      state.validateResult.value = null
      state.result.value = null
      state.error.value = ''
      await state.validatePackage(false)
    } catch (cause) {
      state.packageDraft.value = null
      state.previewSections.value = []
      state.error.value = t(`Could not read the AI result: ${apiErrorText(cause)}`, `无法读取 AI 识别结果：${apiErrorText(cause)}`)
    }
  }

  async function refreshAiJob(jobId = aiJob.value?.id) {
    if (!jobId || aiPolling) return
    aiPolling = true
    try {
      const job: any = await get(`/paper-packages/extractions/${jobId}`)
      aiJob.value = job
      state.error.value = ''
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
        state.error.value = apiErrorText(cause)
      } else {
        // Keep polling through temporary network blips; the job itself is persisted.
        state.error.value = apiErrorText(cause)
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
      if (state.packageDraft.value || aiJob.value) return
      const active = jobs.find(job => ['queued', 'processing'].includes(String(job.status || '')))
      if (active) {
        state.importMode.value = 'ai'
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
    if (state.busy.value || aiRunning.value) return
    if (!aiFiles.value.length) {
      state.error.value = t('Choose a paper PDF or page images first', '请先选择试卷 PDF 或页面图片')
      return
    }
    state.error.value = ''
    state.result.value = null
    state.validateResult.value = null
    state.updateExisting.value = false
    lastReadyJob.value = null
    state.packageDraft.value = null
    state.previewSections.value = []
    state.parseWarnings.value = []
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
      state.error.value = apiErrorText(cause)
    }
  }

  async function retryAiJob() {
    if (!aiJob.value?.id || aiRunning.value || aiCommandBusy.value) return
    aiCommandBusy.value = true
    state.error.value = ''
    try {
      const retried: any = await post(`/paper-packages/extractions/${aiJob.value.id}/retry`, {})
      aiCommandBusy.value = false
      if (retried.status === 'ready') await finishAiJob(retried)
      else beginActiveJob(retried)
    } catch (cause) {
      aiCommandBusy.value = false
      state.error.value = apiErrorText(cause)
    }
  }

  async function cancelAiJob() {
    if (!aiJob.value?.id || !aiRunning.value || aiCommandBusy.value) return
    aiCommandBusy.value = true
    state.error.value = ''
    try {
      const updated: any = await post(`/paper-packages/extractions/${aiJob.value.id}/cancel`, {})
      aiJob.value = updated
      if (['cancelled', 'failed', 'ready'].includes(String(updated.status || ''))) stopAiTimers()
    } catch (cause) {
      state.error.value = apiErrorText(cause)
    } finally {
      aiCommandBusy.value = false
    }
  }

  onBeforeUnmount(stopAiTimers)

  return {
    aiFileInput, aiAnswerInput, aiFiles, aiAnswerFiles, aiJob, aiElapsed, aiStarting, aiCommandBusy,
    lastReadyJob, aiRunning, aiFileNames, aiAnswerNames,
    stopAiTimers, resetExtractionState, chooseAiFiles, chooseAiAnswers, finishAiJob, refreshAiJob,
    pollAiJob, beginActiveJob, markExtractionConsumed, reconnectAiJob, loadReadyJob, startAiExtraction,
    retryAiJob, cancelAiJob,
  }
}
