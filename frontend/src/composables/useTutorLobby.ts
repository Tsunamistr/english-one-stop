import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiErrorText } from '../services/apiErrorText'
import { primeTutorAudio } from '../services/tutorAudio'
import { useUiLanguage } from '../services/uiLanguage'
import {
  EMPTY_ROLE_FORM,
  EMPTY_TOPIC_FORM,
  difficultyLabel,
  formatMinutes,
  formatSessionDate,
  monogram,
  roleFromPreset,
  speechApi,
  topicFromPreset,
  tutorApi,
  voiceLabel,
  voiceName,
  type TutorBootstrap,
  type TutorRole,
  type TutorScene,
  type TutorSession,
  type TutorSessionSummary,
  type TutorTopic,
} from '../services/tutor'

export type TutorLobbyTab = 'practice' | 'free' | 'roles' | 'topics' | 'history'
export type RoleEditorState = { id: number | null; form: TutorRole; heading: string }
export type TopicEditorState = { id: number | null; form: TutorTopic; phrasesText: string; heading: string }
export type ConfirmState = { kind: 'role' | 'topic' | 'session'; id: number; title: string; message: string }

export function useTutorLobby() {
  const { t } = useUiLanguage()
  const router = useRouter()
  const route = useRoute()


function initialTab(): 'practice' | 'free' | 'roles' | 'topics' | 'history' {
  const raw = Array.isArray(route.query.tab) ? route.query.tab[0] : route.query.tab
  const value = String(raw || '')
  return value === 'free' || value === 'roles' || value === 'topics' || value === 'history' ? value : 'practice'
}

const loading = ref(true)
const error = ref('')
const data = ref<TutorBootstrap | null>(null)
const tab = ref<'practice' | 'free' | 'roles' | 'topics' | 'history'>(initialTab())

const selectedRoleId = ref<number | null>(null)
const selectedTopicId = ref<number | null>(null)
const freeRoleId = ref<number | null>(null)
const difficulty = ref('B1')
const correctionMode = ref('immersion')
const targetMinutes = ref(10)
const AUDIO_ONLY_KEY = 'tutor-audio-only'
const audioOnly = ref(typeof window !== 'undefined' && window.localStorage.getItem(AUDIO_ONLY_KEY) === '1')
watch(audioOnly, (value) => {
  try {
    window.localStorage.setItem(AUDIO_ONLY_KEY, value ? '1' : '0')
  } catch {
    // ignore storage failures
  }
})
const starting = ref(false)
const actionError = ref('')
const composerEl = ref<HTMLElement | null>(null)

const roomSession = ref<TutorSession | null>(null)
const reportSession = ref<TutorSession | null>(null)
const busySessionId = ref<number | null>(null)
const busyRepeatId = ref<number | null>(null)

const ALL_CATEGORIES = '__all__'
const pickerMode = ref<'role' | 'topic' | null>(null)
const pickerQuery = ref('')
const pickerCategory = ref(ALL_CATEGORIES)
const pickerSearch = ref<HTMLInputElement | null>(null)

type RoleEditorState = { id: number | null; form: TutorRole; heading: string }
type TopicEditorState = { id: number | null; form: TutorTopic; phrasesText: string; heading: string }
const roleEditor = ref<RoleEditorState | null>(null)
const topicEditor = ref<TopicEditorState | null>(null)
const editorError = ref('')
const saving = ref(false)

type ConfirmState = { kind: 'role' | 'topic' | 'session'; id: number; title: string; message: string }
const confirmState = ref<ConfirmState | null>(null)
const deleting = ref(false)

const speechModalOpen = ref(false)
const speechKeyInput = ref('')
const speechBusy = ref(false)
const speechModalError = ref('')
const speechModalNotice = ref('')

const topicFilter = ref(ALL_CATEGORIES)

const roles = computed(() => data.value?.roles ?? [])
const topics = computed(() => data.value?.topics ?? [])
const scenes = computed(() => data.value?.scenes ?? [])
const sessions = computed(() => data.value?.sessions ?? [])
const voices = computed(() => data.value?.voices ?? [])
const status = computed(() => data.value?.status ?? { speech_available: false, ai_available: false, ai_model: '' })
const speechReady = computed(() => Boolean(status.value.speech_available))
const aiReady = computed(() => Boolean(status.value.ai_available))
const speechSource = computed<'app' | 'env' | 'none'>(() => {
  const source = status.value.speech_source
  if (source === 'app' || source === 'env' || source === 'none') return source
  return speechReady.value ? 'env' : 'none'
})

const selectedRole = computed(() => roles.value.find(role => role.id === selectedRoleId.value) || null)
const selectedTopic = computed(() => topics.value.find(topic => topic.id === selectedTopicId.value) || null)
const freeRole = computed(() => roles.value.find(role => role.id === freeRoleId.value) || null)
const canStart = computed(() => Boolean(selectedRole.value && selectedTopic.value && speechReady.value && aiReady.value && !starting.value))
const startBlocker = computed(() => {
  if (!speechReady.value) return t('Configure the speech key to start a voice conversation.', '尚未配置火山语音 Key，配置后即可开始语音对话。')
  if (!aiReady.value) return t('Configure a chat model in Models & API first.', '还没有可用的对话模型，请先在“模型与 API”中完成配置。')
  if (!selectedRole.value || !selectedTopic.value) return t('Choose a role and a topic first.', '先选好一个角色和一个主题。')
  return ''
})
const canStartFree = computed(() => Boolean(freeRole.value && speechReady.value && aiReady.value && !starting.value))
const freeStartBlocker = computed(() => {
  if (!speechReady.value) return t('Configure the speech key to start a voice conversation.', '尚未配置火山语音 Key，配置后即可开始语音对话。')
  if (!aiReady.value) return t('Configure a chat model in Models & API first.', '还没有可用的对话模型，请先在“模型与 API”中完成配置。')
  if (!freeRole.value) return t('Choose a character first.', '先选好一个角色。')
  return ''
})

function summaryTopicTitle(item: TutorSessionSummary) {
  return item.topic_title || (item.mode === 'free' ? t('Free talk', '自由闲聊') : t('Untitled topic', '未命名主题'))
}

function summaryMeta(item: TutorSessionSummary) {
  return [
    item.mode === 'free' ? t('Free talk', '自由闲聊') : item.category,
    `CEFR ${item.difficulty}`,
    `${item.turn_count} ${t('turns', '句')}`,
    formatSessionDate(item.updated_at),
  ].filter(Boolean).join(' · ')
}

const categories = computed(() => data.value?.categories ?? [])
const correctionModes = computed(() => data.value?.correction_modes ?? [])
const difficultyOptions = computed(() => data.value?.difficulties ?? ['A2', 'B1', 'B2', 'C1'])
const targetOptions = computed(() => data.value?.target_minutes ?? [5, 10, 15, 20])
const recentSessions = computed(() => sessions.value.slice(0, 3))

const customRoles = computed(() => roles.value.filter(role => !role.is_preset))
const presetRoles = computed(() => roles.value.filter(role => role.is_preset))
const categoryFilterOptions = computed(() => [
  { value: ALL_CATEGORIES, label: t('All', '全部') },
  ...categories.value.map(category => ({ value: category, label: category })),
])
const filteredTopics = computed(() => {
  if (topicFilter.value === ALL_CATEGORIES) return topics.value
  return topics.value.filter(topic => topic.category === topicFilter.value)
})
const filteredTopicCount = computed(() => filteredTopics.value.length)
const topicCountFor = (category: string) => topics.value.filter(topic => topic.category === category).length

const pickerRoles = computed(() => {
  const query = pickerQuery.value.trim().toLowerCase()
  return roles.value.filter(role => !query || `${role.name} ${role.identity} ${role.persona}`.toLowerCase().includes(query))
})
const pickerTopics = computed(() => {
  const query = pickerQuery.value.trim().toLowerCase()
  return topics.value.filter(topic => {
    if (pickerCategory.value !== ALL_CATEGORIES && topic.category !== pickerCategory.value) return false
    return !query || `${topic.title} ${topic.description} ${topic.learner_goal} ${(topic.key_phrases || []).join(' ')}`.toLowerCase().includes(query)
  })
})

const correctionDescription = computed(() => correctionModes.value.find(mode => mode.value === correctionMode.value)?.description || '')

function applyInitialSelection(force = false) {
  if (!data.value) return
  if (force || selectedRoleId.value === null || !roles.value.some(role => role.id === selectedRoleId.value)) {
    selectedRoleId.value = roles.value[0]?.id ?? null
  }
  if (force || selectedTopicId.value === null || !topics.value.some(topic => topic.id === selectedTopicId.value)) {
    selectedTopicId.value = topics.value[0]?.id ?? null
    if (selectedTopic.value) difficulty.value = selectedTopic.value.difficulty || 'B1'
  }
  if (force || freeRoleId.value === null || !roles.value.some(role => role.id === freeRoleId.value)) {
    const companion = roles.value.find(role => role.slug === 'sarah-friend') || roles.value.find(role => role.name === 'Sarah')
    freeRoleId.value = companion?.id ?? roles.value[0]?.id ?? null
  }
}

async function loadBootstrap(initial = false) {
  if (initial) loading.value = true
  try {
    data.value = await tutorApi.bootstrap()
    error.value = ''
    applyInitialSelection(initial)
    if (!data.value.scenes.length && !initial) return
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    loading.value = false
  }
}

function switchTab(next: 'practice' | 'free' | 'roles' | 'topics' | 'history') {
  tab.value = next
  reportSession.value = null
  actionError.value = ''
}

function selectRole(roleId: number) {
  selectedRoleId.value = roleId
  pickerMode.value = null
}

function selectTopic(topicId: number) {
  selectedTopicId.value = topicId
  const topic = topics.value.find(item => item.id === topicId)
  if (topic) difficulty.value = topic.difficulty || difficulty.value
  pickerMode.value = null
}

function selectScene(scene: TutorScene) {
  selectedRoleId.value = scene.role_id
  selectedTopicId.value = scene.topic_id
  difficulty.value = scene.difficulty || 'B1'
  reportSession.value = null
  tab.value = 'practice'
  void nextTick(() => composerEl.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}

async function openPicker(mode: 'role' | 'topic') {
  pickerMode.value = mode
  pickerQuery.value = ''
  pickerCategory.value = ALL_CATEGORIES
  await nextTick()
  pickerSearch.value?.focus()
}

async function startSession() {
  if (!canStart.value || !selectedRole.value?.id || !selectedTopic.value?.id) return
  primeTutorAudio()
  starting.value = true
  actionError.value = ''
  try {
    const session = await tutorApi.createSession({
      role_id: selectedRole.value.id,
      topic_id: selectedTopic.value.id,
      difficulty: difficulty.value,
      correction_mode: correctionMode.value,
      target_minutes: targetMinutes.value,
    })
    reportSession.value = null
    roomSession.value = session
  } catch (cause) {
    actionError.value = apiErrorText(cause)
  } finally {
    starting.value = false
  }
}

async function startFreeSession() {
  if (!canStartFree.value || !freeRole.value?.id) return
  primeTutorAudio()
  starting.value = true
  actionError.value = ''
  try {
    const session = await tutorApi.createSession({
      role_id: freeRole.value.id,
      mode: 'free',
      difficulty: 'B1',
      correction_mode: 'immersion',
      target_minutes: 10,
    })
    reportSession.value = null
    roomSession.value = session
  } catch (cause) {
    actionError.value = apiErrorText(cause)
  } finally {
    starting.value = false
  }
}

async function enterSession(summary: TutorSessionSummary) {
  if (busySessionId.value !== null) return
  primeTutorAudio()
  busySessionId.value = summary.id
  actionError.value = ''
  try {
    const session = await tutorApi.getSession(summary.id)
    reportSession.value = null
    if (session.status === 'completed') {
      tab.value = 'history'
      reportSession.value = session
    } else {
      roomSession.value = session
    }
  } catch (cause) {
    actionError.value = apiErrorText(cause)
  } finally {
    busySessionId.value = null
  }
}

async function openReport(summary: TutorSessionSummary) {
  await enterSession(summary)
}

async function repeatFromSummary(summary: TutorSessionSummary) {
  if (busyRepeatId.value !== null) return
  primeTutorAudio()
  busyRepeatId.value = summary.id
  actionError.value = ''
  try {
    const session = await tutorApi.repeatSession(summary.id)
    reportSession.value = null
    roomSession.value = session
  } catch (cause) {
    actionError.value = apiErrorText(cause)
  } finally {
    busyRepeatId.value = null
  }
}

async function repeatFromReport() {
  if (!reportSession.value || busyRepeatId.value !== null) return
  primeTutorAudio()
  busyRepeatId.value = reportSession.value.id
  actionError.value = ''
  try {
    const session = await tutorApi.repeatSession(reportSession.value.id)
    reportSession.value = null
    roomSession.value = session
  } catch (cause) {
    actionError.value = apiErrorText(cause)
  } finally {
    busyRepeatId.value = null
  }
}

async function onRoomExit() {
  roomSession.value = null
  await loadBootstrap()
}

async function onRoomFinished(session: TutorSession) {
  roomSession.value = null
  reportSession.value = session
  tab.value = 'history'
  await loadBootstrap()
}

function onReportBack() {
  reportSession.value = null
  tab.value = 'history'
  actionError.value = ''
  void loadBootstrap()
}

function changeTopicFromReport() {
  reportSession.value = null
  tab.value = 'practice'
  void nextTick(() => composerEl.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}

/* ---------------- editors ---------------- */

function openRoleEditor(role: TutorRole | null, duplicate = false) {
  editorError.value = ''
  if (role && !duplicate) {
    roleEditor.value = { id: role.id ?? null, form: roleFromPreset(role), heading: t('Edit role', '编辑角色') }
    roleEditor.value.form.name = role.name
    roleEditor.value.form.identity = role.identity || ''
    roleEditor.value.form.persona = role.persona || ''
    roleEditor.value.form.voice_id = role.voice_id
    roleEditor.value.form.speed = role.speed || 1
    roleEditor.value.form.tone_instruction = role.tone_instruction || ''
    roleEditor.value.form.opening_line = role.opening_line || ''
    roleEditor.value.form.boundaries = role.boundaries || ''
    roleEditor.value.form.extra_prompt = role.extra_prompt || ''
    return
  }
  if (role && duplicate) {
    roleEditor.value = {
      id: null,
      form: { ...roleFromPreset(role), name: `${role.name} ${t('(copy)', '（副本）')}` },
      heading: t('Duplicate as custom role', '复制为自定义角色'),
    }
    return
  }
  roleEditor.value = { id: null, form: EMPTY_ROLE_FORM(), heading: t('New role', '新建角色') }
}

async function saveRole() {
  if (!roleEditor.value || saving.value) return
  const form = roleEditor.value.form
  if (!form.name.trim()) {
    editorError.value = t('Please give the role a name.', '请填写角色名称。')
    return
  }
  if (!form.voice_id) {
    editorError.value = t('Please choose a voice.', '请选择角色音色。')
    return
  }
  saving.value = true
  editorError.value = ''
  try {
    const payload: TutorRole = { ...form, speed: Number(form.speed) || 1 }
    const saved = roleEditor.value.id
      ? await tutorApi.updateRole(roleEditor.value.id, payload)
      : await tutorApi.createRole(payload)
    roleEditor.value = null
    await loadBootstrap()
    if (saved?.id) selectedRoleId.value = saved.id
  } catch (cause) {
    editorError.value = apiErrorText(cause)
  } finally {
    saving.value = false
  }
}

function openTopicEditor(topic: TutorTopic | null, duplicate = false) {
  editorError.value = ''
  if (topic && !duplicate) {
    topicEditor.value = {
      id: topic.id ?? null,
      form: { ...topicFromPreset(topic), title: topic.title, category: topic.category, difficulty: topic.difficulty || 'B1' },
      phrasesText: (topic.key_phrases || []).join('\n'),
      heading: t('Edit topic', '编辑主题'),
    }
    return
  }
  if (topic && duplicate) {
    topicEditor.value = {
      id: null,
      form: { ...topicFromPreset(topic), title: `${topic.title} ${t('(copy)', '（副本）')}`, category: topic.category, difficulty: topic.difficulty || 'B1' },
      phrasesText: (topic.key_phrases || []).join('\n'),
      heading: t('Duplicate as custom topic', '复制为自定义主题'),
    }
    return
  }
  const defaultCategory = topicFilter.value !== ALL_CATEGORIES && categories.value.includes(topicFilter.value)
    ? topicFilter.value
    : (categories.value[0] || '日常口语')
  topicEditor.value = {
    id: null,
    form: EMPTY_TOPIC_FORM(defaultCategory, 'B1'),
    phrasesText: '',
    heading: t('New topic', '新建主题'),
  }
}

async function saveTopic() {
  if (!topicEditor.value || saving.value) return
  const form = topicEditor.value.form
  if (!form.title.trim()) {
    editorError.value = t('Please give the topic a title.', '请填写主题标题。')
    return
  }
  if (!form.category) {
    editorError.value = t('Please choose a category.', '请选择主题分类。')
    return
  }
  saving.value = true
  editorError.value = ''
  try {
    const payload: TutorTopic = {
      ...form,
      key_phrases: topicEditor.value.phrasesText.split(/\r?\n/).map(item => item.trim()).filter(Boolean),
    }
    const saved = topicEditor.value.id
      ? await tutorApi.updateTopic(topicEditor.value.id, payload)
      : await tutorApi.createTopic(payload)
    topicEditor.value = null
    await loadBootstrap()
    if (saved?.id) selectedTopicId.value = saved.id
  } catch (cause) {
    editorError.value = apiErrorText(cause)
  } finally {
    saving.value = false
  }
}

function askDelete(kind: ConfirmState['kind'], item: { id?: number; name?: string; title?: string }) {
  if (!item.id) return
  const label = kind === 'role'
    ? t(`Delete custom role "${item.name}"? Past sessions keep their saved snapshot.`, `删除自定义角色“${item.name}”？已有对话记录会保留当时的角色快照。`)
    : kind === 'topic'
      ? t(`Delete custom topic "${item.title}"? Past sessions keep their saved snapshot.`, `删除自定义主题“${item.title}”？已有对话记录会保留当时的主题快照。`)
      : t('Delete this practice record and its transcript? This cannot be undone.', '删除这条练习记录和对话记录？删除后无法恢复。')
  confirmState.value = {
    kind,
    id: item.id,
    title: kind === 'role' ? t('Delete role', '删除角色') : kind === 'topic' ? t('Delete topic', '删除主题') : t('Delete record', '删除记录'),
    message: label,
  }
}

async function confirmDelete() {
  if (!confirmState.value || deleting.value) return
  deleting.value = true
  const state = confirmState.value
  try {
    if (state.kind === 'role') {
      await tutorApi.deleteRole(state.id)
      if (selectedRoleId.value === state.id) selectedRoleId.value = null
    } else if (state.kind === 'topic') {
      await tutorApi.deleteTopic(state.id)
      if (selectedTopicId.value === state.id) selectedTopicId.value = null
    } else {
      await tutorApi.deleteSession(state.id)
    }
    confirmState.value = null
    await loadBootstrap()
    if (state.kind !== 'session') applyInitialSelection()
  } catch (cause) {
    actionError.value = apiErrorText(cause)
    confirmState.value = null
  } finally {
    deleting.value = false
  }
}

function formatRoleSpeed(speed: number) {
  return `${Number(speed || 1).toFixed(2)}×`
}

function openSpeechModal() {
  speechModalOpen.value = true
  speechKeyInput.value = ''
  speechModalError.value = ''
  speechModalNotice.value = ''
}

async function saveSpeechConfig() {
  if (speechBusy.value) return
  const key = speechKeyInput.value.trim()
  if (!key) {
    speechModalError.value = t('Paste your Doubao Speech API Key first.', '请先粘贴火山引擎豆包语音 API Key。')
    return
  }
  speechBusy.value = true
  speechModalError.value = ''
  speechModalNotice.value = ''
  try {
    await speechApi.save(key)
    speechKeyInput.value = ''
    await loadBootstrap()
    const result = await speechApi.test()
    speechModalNotice.value = result.message || t('Saved and verified.', '已保存并验证通过。')
  } catch (cause) {
    speechModalError.value = apiErrorText(cause)
    await loadBootstrap()
  } finally {
    speechBusy.value = false
  }
}

async function clearSpeechConfig() {
  if (speechBusy.value) return
  speechBusy.value = true
  speechModalError.value = ''
  speechModalNotice.value = ''
  try {
    await speechApi.clear()
    speechKeyInput.value = ''
    speechModalNotice.value = t('Saved in-app key removed.', '已清除软件内保存的语音 Key。')
    await loadBootstrap()
  } catch (cause) {
    speechModalError.value = apiErrorText(cause)
  } finally {
    speechBusy.value = false
  }
}

  onMounted(() => { void loadBootstrap(true) })

  return {
    loading,
    error,
    data,
    tab,
    selectedRoleId,
    selectedTopicId,
    freeRoleId,
    difficulty,
    correctionMode,
    targetMinutes,
    audioOnly,
    starting,
    actionError,
    composerEl,
    roomSession,
    reportSession,
    busySessionId,
    busyRepeatId,
    ALL_CATEGORIES,
    pickerMode,
    pickerQuery,
    pickerCategory,
    pickerSearch,
    roleEditor,
    topicEditor,
    editorError,
    saving,
    confirmState,
    deleting,
    speechModalOpen,
    speechKeyInput,
    speechBusy,
    speechModalError,
    speechModalNotice,
    topicFilter,
    roles,
    topics,
    scenes,
    sessions,
    voices,
    status,
    speechReady,
    aiReady,
    speechSource,
    selectedRole,
    selectedTopic,
    freeRole,
    canStart,
    startBlocker,
    canStartFree,
    freeStartBlocker,
    topicCountFor,
    summaryTopicTitle,
    summaryMeta,
    categories,
    correctionModes,
    difficultyOptions,
    targetOptions,
    recentSessions,
    customRoles,
    presetRoles,
    categoryFilterOptions,
    filteredTopics,
    filteredTopicCount,
    pickerRoles,
    pickerTopics,
    correctionDescription,
    applyInitialSelection,
    loadBootstrap,
    switchTab,
    selectRole,
    selectTopic,
    selectScene,
    openPicker,
    startSession,
    startFreeSession,
    enterSession,
    openReport,
    repeatFromSummary,
    repeatFromReport,
    onRoomExit,
    onRoomFinished,
    onReportBack,
    changeTopicFromReport,
    openRoleEditor,
    saveRole,
    openTopicEditor,
    saveTopic,
    askDelete,
    confirmDelete,
    formatRoleSpeed,
    openSpeechModal,
    saveSpeechConfig,
    clearSpeechConfig,
  }
}
