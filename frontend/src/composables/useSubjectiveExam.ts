import { computed, ref } from 'vue'
import { get, post, put } from '../api'

export type SubjectiveAttempt = Record<string, any>
export type SubjectiveQuestion = Record<string, any>

export type SubjectiveExamItem = {
  question: SubjectiveQuestion
  attempt: SubjectiveAttempt | null
  draft: string
  saving: boolean
}

type PaperExamSubjectivePayload = {
  session_id?: number
  paper_id?: number | null
  count?: number
  items?: Array<{ question: SubjectiveQuestion; attempt: SubjectiveAttempt | null }>
}

type PaperExamResponse = {
  session?: Record<string, any>
  subjective?: PaperExamSubjectivePayload
}

const SAVE_DELAY_MS = 700

/**
 * Owns the subjective part of a paper exam. Objective units stay in the
 * existing PracticeView state; this composable only adds one item list, one
 * save queue and one grading poller so the page does not grow another dozen
 * top-level refs.
 */
export function useSubjectiveExam(onExamUpdate?: (exam: PaperExamResponse) => void) {
  const sessionId = ref<number | null>(null)
  const items = ref<SubjectiveExamItem[]>([])
  const loading = ref(false)
  const loadError = ref('')
  const saveError = ref('')
  const polling = ref(false)
  const saveTimers = new Map<number, number>()
  let pollTimer: number | null = null
  let pollCount = 0
  let generation = 0

  const hasItems = computed(() => items.value.length > 0)
  const pendingGrades = computed(() =>
    items.value.filter(item => item.attempt?.status === 'grading').length,
  )
  const hasAnyAnswer = computed(() =>
    items.value.some(item => String(item.attempt?.answer || item.draft || '').trim().length > 0),
  )
  const savingAny = computed(() => items.value.some(item => item.saving))

  function mapItems(payload?: PaperExamSubjectivePayload | null): SubjectiveExamItem[] {
    return (payload?.items || []).map(({ question, attempt }) => ({
      question,
      attempt,
      draft: String(attempt?.answer || ''),
      saving: false,
    }))
  }

  function applyPayload(payload?: PaperExamSubjectivePayload | null) {
    if (!payload) return
    const previous = new Map(items.value.map(item => [Number(item.question.id), item]))
    items.value = mapItems(payload).map(item => {
      const old = previous.get(Number(item.question.id))
      // Preserve unsaved local typing only when the server has no locked or
      // newer answer; after submission the server answer is authoritative.
      if (old && !old.attempt?.submitted_at && old.saving && !item.attempt?.submitted_at) {
        return { ...item, draft: old.draft, saving: false }
      }
      return item
    })
  }

  function clearSaveTimers() {
    for (const timer of saveTimers.values()) window.clearTimeout(timer)
    saveTimers.clear()
  }

  function stopPolling() {
    if (pollTimer !== null) {
      window.clearInterval(pollTimer)
      pollTimer = null
    }
    polling.value = false
  }

  function reset() {
    generation += 1
    clearSaveTimers()
    stopPolling()
    sessionId.value = null
    items.value = []
    loading.value = false
    loadError.value = ''
    saveError.value = ''
    pollCount = 0
  }

  async function pollNow(runGeneration = generation) {
    if (sessionId.value === null) return
    try {
      const response = await get<PaperExamResponse>(`/paper-exams/sessions/${sessionId.value}`)
      if (runGeneration !== generation) return
      applyPayload(response.subjective)
      onExamUpdate?.(response)
      if (!items.value.some(item => item.attempt?.status === 'grading')) stopPolling()
      else if (++pollCount > 160) stopPolling()
    } catch {
      stopPolling()
    }
  }

  function startPolling() {
    if (pollTimer !== null || sessionId.value === null) return
    pollCount = 0
    polling.value = true
    const runGeneration = generation
    pollTimer = window.setInterval(() => { void pollNow(runGeneration) }, 1600)
  }

  async function load(sid: number, enabled = true) {
    reset()
    if (!enabled || !Number.isFinite(sid)) return
    generation += 1
    const runGeneration = generation
    sessionId.value = sid
    loading.value = true
    try {
      const response = await get<PaperExamResponse>(`/paper-exams/sessions/${sid}`)
      if (runGeneration !== generation) return
      applyPayload(response.subjective)
      if (items.value.some(item => item.attempt?.status === 'grading')) startPolling()
    } catch (cause) {
      if (runGeneration === generation) loadError.value = String(cause)
    } finally {
      if (runGeneration === generation) loading.value = false
    }
  }

  function updateAnswer(questionId: number, value: string) {
    const item = items.value.find(entry => Number(entry.question.id) === Number(questionId))
    if (!item) return
    if (item.attempt && item.attempt.status !== 'draft') return
    item.draft = value
    item.saving = true
    saveError.value = ''
    const existingTimer = saveTimers.get(questionId)
    if (existingTimer !== undefined) window.clearTimeout(existingTimer)
    saveTimers.set(questionId, window.setTimeout(() => {
      saveTimers.delete(questionId)
      void flushItem(questionId)
    }, SAVE_DELAY_MS))
  }

  async function flushItem(questionId: number): Promise<SubjectiveExamItem | null> {
    const item = items.value.find(entry => Number(entry.question.id) === Number(questionId))
    if (!item) return null
    const timer = saveTimers.get(questionId)
    if (timer !== undefined) {
      window.clearTimeout(timer)
      saveTimers.delete(questionId)
    }
    if (sessionId.value === null) return item
    if (item.attempt && item.attempt.status !== 'draft') {
      item.saving = false
      return item
    }
    const draft = item.draft || ''
    const savedAnswer = String(item.attempt?.answer || '')
    if (!draft.trim() && !item.attempt) {
      item.saving = false
      return item
    }
    if (draft === savedAnswer && !item.saving) return item
    item.saving = true
    try {
      const response = await put<{ attempt: SubjectiveAttempt }>(
        `/paper-exams/sessions/${sessionId.value}/subjective/${questionId}`,
        { answer: draft },
      )
      if (item.draft === draft) item.draft = String(response.attempt?.answer ?? draft)
      item.attempt = response.attempt
      item.saving = false
      saveError.value = ''
      return item
    } catch (cause) {
      item.saving = false
      saveError.value = String(cause)
      throw cause
    }
  }

  async function flushAll() {
    const pending = items.value.filter(item => item.saving || saveTimers.has(Number(item.question.id)))
    for (const item of pending) {
      try { await flushItem(Number(item.question.id)) } catch { /* keep local draft; surfaced via saveError */ }
    }
  }

  async function submitItem(questionId: number): Promise<SubjectiveAttempt> {
    const item = items.value.find(entry => Number(entry.question.id) === Number(questionId))
    if (!item || sessionId.value === null) throw new Error('没有找到这道主观题')
    await flushItem(questionId)
    if (item.attempt && item.attempt.status !== 'draft' && item.attempt.status !== 'submitted') return item.attempt
    if (!String(item.draft || '').trim()) throw new Error('请先作答后再提交本题')
    const response = await post<{ attempt: SubjectiveAttempt }>(
      `/paper-exams/sessions/${sessionId.value}/subjective/${questionId}/submit`,
      { answer: item.draft },
    )
    item.attempt = response.attempt
    item.draft = String(response.attempt?.answer ?? item.draft)
    item.saving = false
    return response.attempt
  }

  async function submitPaper(payload: { profile_id?: number | null; model_id?: string | null } = {}): Promise<PaperExamResponse> {
    if (sessionId.value === null) throw new Error('练习尚未加载完成')
    await flushAll()
    const response = await post<PaperExamResponse>(`/paper-exams/sessions/${sessionId.value}/submit`, {
      profile_id: payload.profile_id ?? null,
      model_id: payload.model_id ?? null,
    })
    applyPayload(response.subjective)
    if (items.value.some(item => item.attempt?.status === 'grading')) startPolling()
    return response
  }

  return {
    items,
    loading,
    loadError,
    saveError,
    polling,
    hasItems,
    pendingGrades,
    hasAnyAnswer,
    savingAny,
    load,
    reset,
    updateAnswer,
    flushItem,
    flushAll,
    submitItem,
    submitPaper,
    startPolling,
    stopPolling,
  }
}
