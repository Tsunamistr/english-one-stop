<script setup lang="ts">
import {
  ArrowLeft,
  ArrowRight,
  BookOpenText,
  Check,
  Clock3,
  Copy,
  Edit3,
  History,
  KeyRound,
  LibraryBig,
  Lightbulb,
  LoaderCircle,
  MessageSquareText,
  Mic,
  Plus,
  ShieldCheck,
  RefreshCw,
  RotateCcw,
  Search,
  Settings2,
  Sparkles,
  Trash2,
  UserRound,
  Users,
  Volume2,
  X,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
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
import TutorReport from '../components/TutorReport.vue'
import TutorRoom from '../components/TutorRoom.vue'

const { t } = useUiLanguage()
const router = useRouter()

const loading = ref(true)
const error = ref('')
const data = ref<TutorBootstrap | null>(null)
const tab = ref<'practice' | 'free' | 'roles' | 'topics' | 'history'>('practice')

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
</script>

<template>
  <TutorRoom
    v-if="roomSession"
    :key="`room-${roomSession.id}`"
    :session="roomSession"
    :voices="voices"
    :audio-only="audioOnly"
    @exit="onRoomExit"
    @finished="onRoomFinished"
  />

  <div v-else class="tutor-page">
    <template v-if="reportSession">
      <TutorReport
        :session="reportSession"
        @back="onReportBack"
        @retry="repeatFromReport"
        @change-topic="changeTopicFromReport"
      />
    </template>

    <template v-else>
      <header class="tutor-head">
        <div class="tutor-head-copy">
          <p class="eyebrow">AI TUTOR · SPOKEN PRACTICE</p>
          <h1>{{ t('Speaking practice', '口语对话练习') }}</h1>
          <p class="lead">{{ t('Choose a role, pick a topic — or skip the topic and just have a free talk. Every conversation ends with a practical review.', '选一个角色，定一个主题，或者不设主题自由闲聊；每次对话结束后都会得到一份可操作的复盘。') }}</p>
        </div>
        <div class="tutor-head-side">
          <button
            class="tutor-status-pill is-button"
            :class="{ 'is-ok': speechReady }"
            type="button"
            :title="t('Configure the speech model (Volcengine Doubao Speech)', '配置语音模型（火山引擎豆包语音）')"
            @click="openSpeechModal"
          >
            <span class="tutor-status-dot" aria-hidden="true"></span>
            {{ speechReady ? t('Voice ready', '语音服务已就绪') : t('Voice not configured', '语音服务未配置') }}
            <KeyRound :size="13" />
          </button>
          <button
            class="tutor-status-pill is-button"
            :class="{ 'is-ok': aiReady }"
            type="button"
            :title="t('Configure the chat model in Models & API', '点击配置对话模型（模型与 API）')"
            @click="router.push('/settings/model')"
          >
            <span class="tutor-status-dot" aria-hidden="true"></span>
            {{ aiReady ? (status.ai_model || t('Chat model ready', '对话模型已就绪')) : t('No chat model', '对话模型未配置') }}
            <Settings2 :size="13" />
          </button>
        </div>
      </header>

      <div v-if="loading" class="tutor-loading card">
        <LoaderCircle :size="22" class="tutor-spin" />
        <span>{{ t('Preparing the conversation studio…', '正在准备对话练习室…') }}</span>
      </div>

      <template v-else>
        <div v-if="error" class="tutor-banner is-error" role="alert">
          <span>{{ error }}</span>
          <button class="tutor-link-btn" type="button" @click="loadBootstrap(true)"><RefreshCw :size="14" />{{ t('Retry', '重试') }}</button>
        </div>
        <div v-if="!speechReady && data" class="tutor-config-note">
          <Lightbulb :size="17" />
          <div>
            <strong>{{ t('Configure the speech model to start talking', '还差一把语音钥匙') }}</strong>
            <p>{{ t('Click “Configure speech” and paste a Volcengine Doubao Speech API Key. It is encrypted on this device and used only by the local backend. Advanced users can still set VOLC_SPEECH_API_KEY instead.', '点击右侧「配置语音」填入火山引擎豆包语音 API Key 即可启用；它会加密保存在本机，只由本地后端使用。也可以在启动前设置环境变量 VOLC_SPEECH_API_KEY。') }}</p>
          </div>
          <button class="button compact" type="button" @click="openSpeechModal"><KeyRound :size="15" />{{ t('Configure speech', '配置语音') }}</button>
        </div>
        <div v-if="!aiReady && data" class="tutor-config-note">
          <MessageSquareText :size="17" />
          <div>
            <strong>{{ t('No chat model is available', '还没有可用的对话模型') }}</strong>
            <p>{{ t('Configure a default model in Models & API first; the role-play replies and the review both use it.', '请先在“模型与 API”中配置默认模型；角色回复和复盘都依赖它。') }}</p>
          </div>
        </div>

        <nav class="tutor-tabs" :aria-label="t('AI Tutor sections', 'AI Tutor 分区')">
          <button type="button" :class="{ active: tab === 'practice' }" @click="switchTab('practice')">
            <Sparkles :size="17" /><span>{{ t('Practice', '练习') }}</span>
          </button>
          <button type="button" :class="{ active: tab === 'free' }" @click="switchTab('free')">
            <MessageSquareText :size="17" /><span>{{ t('Free talk', '自由闲聊') }}</span>
          </button>
          <button type="button" :class="{ active: tab === 'roles' }" @click="switchTab('roles')">
            <Users :size="17" /><span>{{ t('Roles', '角色') }}</span><small>{{ roles.length }}</small>
          </button>
          <button type="button" :class="{ active: tab === 'topics' }" @click="switchTab('topics')">
            <LibraryBig :size="17" /><span>{{ t('Topics', '主题') }}</span><small>{{ topics.length }}</small>
          </button>
          <button type="button" :class="{ active: tab === 'history' }" @click="switchTab('history')">
            <History :size="17" /><span>{{ t('History', '记录') }}</span><small v-if="sessions.length">{{ sessions.length }}</small>
          </button>
        </nav>

        <div v-if="actionError" class="tutor-banner is-error" role="alert">
          <span>{{ actionError }}</span>
          <button class="tutor-banner-close" type="button" :aria-label="t('Dismiss', '关闭')" @click="actionError = ''"><X :size="15" /></button>
        </div>

        <!-- ============ PRACTICE ============ -->
        <section v-if="tab === 'practice'" class="tutor-tab-panel">
          <div ref="composerEl" class="tutor-composer card">
            <div class="tutor-composer-head">
              <p class="eyebrow">SET THE SCENE</p>
              <h2>{{ t('Who do you want to talk to today?', '今天想和谁聊什么？') }}</h2>
              <p>{{ t('Pick a role and a topic. Difficulty, length and feedback style can be adjusted below. For an open conversation with no topic, use the Free talk tab.', '挑一个角色，再挑一个主题；下面的难度、时长和纠错方式都可以按需调整。想不设主题随便聊，可以切到上方「自由闲聊」页签。') }}</p>
            </div>

            <div class="tutor-picks">
              <button class="tutor-pick-card" :class="{ filled: selectedRole }" type="button" @click="openPicker('role')">
                <span class="tutor-pick-label">01 · {{ t('Role', '角色') }}</span>
                <template v-if="selectedRole">
                  <div class="tutor-pick-main">
                    <span class="tutor-monogram" aria-hidden="true">{{ monogram(selectedRole.name) }}</span>
                    <div>
                      <strong>{{ selectedRole.name }}</strong>
                      <small>{{ selectedRole.identity || t('Conversation partner', '对话伙伴') }}</small>
                    </div>
                  </div>
                  <p class="tutor-pick-desc">{{ selectedRole.persona || selectedRole.opening_line || t('Click to change the role', '点击更换角色') }}</p>
                  <span class="tutor-pick-foot">
                    <span><Volume2 :size="14" />{{ voiceName(voices, selectedRole.voice_id) }} · {{ voiceLabel(voices, selectedRole.voice_id) }} · {{ formatRoleSpeed(selectedRole.speed) }}</span>
                    <em>{{ t('Change role', '更换角色') }} <ArrowRight :size="14" /></em>
                  </span>
                </template>
                <template v-else>
                  <span class="tutor-pick-empty"><Users :size="26" />{{ t('Choose a role', '选择角色') }}</span>
                </template>
              </button>

              <span class="tutor-picks-x" aria-hidden="true">×</span>

              <button class="tutor-pick-card" :class="{ filled: selectedTopic }" type="button" @click="openPicker('topic')">
                <span class="tutor-pick-label">02 · {{ t('Topic', '主题') }}</span>
                <template v-if="selectedTopic">
                  <div class="tutor-pick-main is-topic">
                    <div>
                      <small>{{ selectedTopic.category }} · CEFR {{ selectedTopic.difficulty }}</small>
                      <strong>{{ selectedTopic.title }}</strong>
                    </div>
                  </div>
                  <p class="tutor-pick-desc">{{ selectedTopic.description || selectedTopic.learner_goal || t('Click to change the topic', '点击更换主题') }}</p>
                  <span class="tutor-pick-foot">
                    <span><MessageSquareText :size="14" />{{ (selectedTopic.key_phrases || []).length }} {{ t('useful phrases', '个关键句型') }}</span>
                    <em>{{ t('Change topic', '更换主题') }} <ArrowRight :size="14" /></em>
                  </span>
                </template>
                <template v-else>
                  <span class="tutor-pick-empty"><LibraryBig :size="26" />{{ t('Choose a topic', '选择主题') }}</span>
                </template>
              </button>
            </div>

            <div class="tutor-settings">
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Level', '难度') }}</span>
                <div class="tutor-pills">
                  <button v-for="level in difficultyOptions" :key="level" type="button" :class="{ active: difficulty === level }" @click="difficulty = level">{{ level }}</button>
                </div>
              </div>
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Length', '时长') }}</span>
                <div class="tutor-pills">
                  <button v-for="minutes in targetOptions" :key="minutes" type="button" :class="{ active: Number(targetMinutes) === Number(minutes) }" @click="targetMinutes = Number(minutes)">{{ minutes }} {{ t('min', '分钟') }}</button>
                </div>
              </div>
              <div class="tutor-setting-group is-wide">
                <span class="tutor-setting-label">{{ t('Feedback style', '纠错方式') }}</span>
                <div class="tutor-pills">
                  <button v-for="mode in correctionModes" :key="mode.value" type="button" :title="mode.description" :class="{ active: correctionMode === mode.value }" @click="correctionMode = mode.value">{{ mode.label }}</button>
                </div>
                <small v-if="correctionDescription" class="tutor-setting-note">{{ correctionDescription }}</small>
              </div>
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Room display', '房间显示') }}</span>
                <div class="tutor-pills">
                  <button type="button" :class="{ active: !audioOnly }" @click="audioOnly = false">{{ t('Show text', '显示文本') }}</button>
                  <button type="button" :class="{ active: audioOnly }" @click="audioOnly = true">{{ t('Audio only', '盲听模式') }}</button>
                </div>
                <small class="tutor-setting-note">{{ audioOnly ? t('Text is hidden in the room; you can watch the review afterwards.', '进入后只播放和收听音频，不显示文字；复盘仍保留全文。') : t('The script is shown while you talk.', '对话时会同步显示文字。') }}</small>
              </div>
            </div>

            <div class="tutor-composer-foot">
              <p class="tutor-composer-note">
                <Mic :size="15" />
                <span v-if="startBlocker">{{ startBlocker }}</span>
                <span v-else>{{ t('Hold the microphone button to speak; the tutor answers by voice. Review comes when you end the conversation.', '按住按钮说话，AI 角色会语音回应；结束对话后会生成本场复盘。') }}</span>
              </p>
              <button class="button tutor-start-btn" type="button" :disabled="!canStart" @click="startSession">
                <LoaderCircle v-if="starting" :size="18" class="tutor-spin" />
                <Mic v-else :size="18" />
                {{ starting ? t('Preparing…', '正在进入…') : t('Start conversation', '开始对话') }}
                <ArrowRight v-if="!starting" :size="17" />
              </button>
            </div>
          </div>

          <section v-if="scenes.length" class="tutor-section">
            <header class="tutor-section-head">
              <div>
                <p class="eyebrow">CURATED SCENES</p>
                <h2>{{ t('Recommended scenes', '推荐场景') }}</h2>
              </div>
              <p class="tutor-section-sub">{{ t('One click fills in the role, topic and level.', '一键带入角色、主题和难度，也可以再自己微调。') }}</p>
            </header>
            <div class="tutor-scene-grid">
              <button
                v-for="(scene, index) in scenes"
                :key="scene.key"
                class="tutor-scene-card"
                :class="{ active: selectedRoleId === scene.role_id && selectedTopicId === scene.topic_id }"
                type="button"
                @click="selectScene(scene)"
              >
                <span class="tutor-scene-index">{{ String(index + 1).padStart(2, '0') }} <small>{{ scene.category }}</small></span>
                <span class="tutor-scene-people">
                  <span class="tutor-monogram is-small" aria-hidden="true">{{ monogram(scene.role_name) }}</span>
                  <span><strong>{{ scene.role_name }}</strong><small>{{ scene.role_identity }}</small></span>
                </span>
                <span class="tutor-scene-topic">× {{ scene.topic_title }}</span>
                <span class="tutor-scene-foot">
                  <span>{{ scene.label.split(' · ')[0] }}</span>
                  <em>CEFR {{ scene.difficulty }} <ArrowRight :size="14" /></em>
                </span>
              </button>
            </div>
          </section>

          <section v-if="recentSessions.length" class="tutor-section">
            <header class="tutor-section-head">
              <div>
                <p class="eyebrow">PICK UP WHERE YOU LEFT OFF</p>
                <h2>{{ t('Recent practice', '最近练习') }}</h2>
              </div>
              <button class="tutor-link-btn" type="button" @click="switchTab('history')">{{ t('All records', '查看全部记录') }} <ArrowRight :size="14" /></button>
            </header>
            <div class="tutor-recent-list">
              <button v-for="item in recentSessions" :key="item.id" class="tutor-recent-row" type="button" @click="enterSession(item)">
                <span class="tutor-monogram is-small" aria-hidden="true">{{ monogram(item.role_name) }}</span>
                <span class="tutor-recent-main">
                  <strong>{{ item.role_name }} × {{ summaryTopicTitle(item) }}</strong>
                  <small>{{ formatSessionDate(item.updated_at) }} · {{ item.turn_count }} {{ t('turns', '句') }}<template v-if="item.summary"> · {{ item.summary }}</template></small>
                </span>
                <span class="tutor-badge" :class="item.status">{{ item.status === 'completed' ? t('Review', '已完成') : t('In progress', '进行中') }}</span>
                <LoaderCircle v-if="busySessionId === item.id" :size="16" class="tutor-spin" />
                <ArrowRight v-else :size="16" class="tutor-recent-arrow" />
              </button>
            </div>
          </section>
        </section>

        <!-- ============ FREE TALK ============ -->
        <section v-else-if="tab === 'free'" class="tutor-tab-panel">
          <div class="tutor-free-hero card">
            <div class="tutor-free-hero-copy">
              <p class="eyebrow">FREE TALK · NO FIXED TOPIC</p>
              <h2>{{ t('Pick a character and start talking about anything', '选一个角色，想聊什么就聊什么') }}</h2>
              <p>{{ t('There is no topic or task here — the conversation follows your lead. The character can shift tone naturally as you talk, so it feels more like a real chat.', '这里没有主题和任务，话题由你决定；角色会根据聊天内容自然切换语气，更像真实聊天。') }}</p>
            </div>
            <div class="tutor-free-perks">
              <span><MessageSquareText :size="14" />{{ t('No fixed topic', '不设主题') }}</span>
              <span><Sparkles :size="14" />{{ t('36 voice tags', '36 个语气标签') }}</span>
              <span><Mic :size="14" />{{ t('Audio-only before entering', '进入前可选盲听') }}</span>
            </div>
          </div>

          <div class="tutor-free-picker">
            <header class="tutor-section-head">
              <div>
                <p class="eyebrow">CHOOSE YOUR CHARACTER</p>
                <h2>{{ t('Who do you want to chat with?', '想和谁聊？') }}</h2>
                <p class="tutor-section-sub">{{ t('Pick a preset or custom role, then start the conversation right away.', '选一个预设或自定义角色，点「进入自由闲聊」就会直接进入房间。') }}</p>
              </div>
            </header>
            <div class="tutor-free-roles" role="radiogroup" :aria-label="t('Choose a character', '选择角色')">
              <button
                v-for="role in roles"
                :key="role.id"
                type="button"
                role="radio"
                class="tutor-free-role"
                :class="{ active: freeRoleId === role.id }"
                :aria-checked="freeRoleId === role.id"
                @click="freeRoleId = role.id ?? null"
              >
                <span class="tutor-monogram" aria-hidden="true">{{ monogram(role.name) }}</span>
                <span class="tutor-free-role-copy">
                  <span class="tutor-free-role-title">
                    <strong>{{ role.name }}</strong>
                    <em :class="{ 'is-custom': !role.is_preset }">{{ role.is_preset ? t('Preset', '预设') : t('Custom', '自定义') }}</em>
                  </span>
                  <small>{{ role.identity || t('Conversation partner', '对话伙伴') }} · {{ voiceName(voices, role.voice_id) }} · {{ voiceLabel(voices, role.voice_id) }}</small>
                  <p>{{ role.persona || role.opening_line || t('No persona description yet.', '还没有填写性格描述。') }}</p>
                </span>
                <Check v-if="freeRoleId === role.id" :size="18" class="tutor-free-role-check" aria-hidden="true" />
              </button>
            </div>
          </div>

          <section class="tutor-free-composer card" :aria-label="t('Session settings', '本场设定')">
            <header class="tutor-free-settings-head">
              <div>
                <p class="eyebrow">SESSION SETTINGS</p>
                <h3>{{ t('Set up this free talk', '本场设定') }}</h3>
              </div>
              <span class="tutor-free-settings-picked">
                <Sparkles :size="14" aria-hidden="true" />
                {{ freeRole ? freeRole.name : t('No character selected', '未选择角色') }} · {{ audioOnly ? t('Audio only', '盲听模式') : t('Show text', '显示文本') }}
              </span>
            </header>
            <div class="tutor-settings">
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Level', '难度') }}</span>
                <div class="tutor-pills">
                  <button v-for="level in difficultyOptions" :key="level" type="button" :class="{ active: difficulty === level }" @click="difficulty = level">{{ level }}</button>
                </div>
              </div>
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Length', '时长') }}</span>
                <div class="tutor-pills">
                  <button v-for="minutes in targetOptions" :key="minutes" type="button" :class="{ active: Number(targetMinutes) === Number(minutes) }" @click="targetMinutes = Number(minutes)">{{ minutes }} {{ t('min', '分钟') }}</button>
                </div>
              </div>
              <div class="tutor-setting-group is-wide">
                <span class="tutor-setting-label">{{ t('Feedback style', '纠错方式') }}</span>
                <div class="tutor-pills">
                  <button v-for="mode in correctionModes" :key="mode.value" type="button" :title="mode.description" :class="{ active: correctionMode === mode.value }" @click="correctionMode = mode.value">{{ mode.label }}</button>
                </div>
                <small v-if="correctionDescription" class="tutor-setting-note">{{ correctionDescription }}</small>
              </div>
              <div class="tutor-setting-group">
                <span class="tutor-setting-label">{{ t('Room display', '房间显示') }}</span>
                <div class="tutor-pills">
                  <button type="button" :class="{ active: !audioOnly }" @click="audioOnly = false">{{ t('Show text', '显示文本') }}</button>
                  <button type="button" :class="{ active: audioOnly }" @click="audioOnly = true">{{ t('Audio only', '盲听模式') }}</button>
                </div>
                <small class="tutor-setting-note">{{ audioOnly ? t('Text is hidden in the room; you can watch the review afterwards.', '进入后只播放和收听音频，不显示文字；复盘仍保留全文。') : t('The script is shown while you talk.', '对话时会同步显示文字。') }}</small>
              </div>
            </div>
            <div class="tutor-composer-foot">
              <p class="tutor-composer-note">
                <Mic :size="15" />
                <span v-if="freeStartBlocker">{{ freeStartBlocker }}</span>
                <span v-else>{{ t('No fixed topic. Start talking and the character follows your lead; choose Audio only under Room display to practise with listening alone.', '没有固定主题。开始后角色会跟着你的话题聊；在「房间显示」里选盲听模式即可只靠耳朵练。') }}</span>
              </p>
              <button class="button tutor-start-btn" type="button" :disabled="!canStartFree" @click="startFreeSession">
                <LoaderCircle v-if="starting" :size="18" class="tutor-spin" />
                <MessageSquareText v-else :size="18" />
                {{ starting ? t('Preparing…', '正在进入…') : t('Start free talk', '进入自由闲聊') }}
                <ArrowRight v-if="!starting" :size="17" />
              </button>
            </div>
          </section>
        </section>

        <!-- ============ ROLES ============ -->
        <section v-else-if="tab === 'roles'" class="tutor-tab-panel">
          <header class="tutor-section-head">
            <div>
              <p class="eyebrow">CAST</p>
              <h2>{{ t('Roles', '角色') }}</h2>
              <p class="tutor-section-sub">{{ t('Preset roles are ready to use. Copy one to make it yours, or create a custom character with its own voice and personality.', '预设角色拿来就能聊；想改设定可以“复制为自定义”，也可以新建自己的角色，选音色、定性格。') }}</p>
            </div>
            <button class="button compact" type="button" @click="openRoleEditor(null)"><Plus :size="16" />{{ t('New role', '新建角色') }}</button>
          </header>

          <section v-if="presetRoles.length" class="tutor-subsection">
            <h3 class="tutor-subhead">{{ t('Preset roles', '预设角色') }} <small>{{ presetRoles.length }}</small></h3>
            <div class="tutor-card-grid role-grid">
              <article v-for="role in presetRoles" :key="role.id" class="tutor-role-card card">
                <header class="tutor-role-card-head">
                  <span class="tutor-monogram" aria-hidden="true">{{ monogram(role.name) }}</span>
                  <div>
                    <h3>{{ role.name }}</h3>
                    <p>{{ role.identity || t('Conversation partner', '对话伙伴') }}</p>
                  </div>
                  <span class="tutor-tag">{{ t('Preset', '预设') }}</span>
                </header>
                <p class="tutor-card-desc">{{ role.persona || role.opening_line || '—' }}</p>
                <footer class="tutor-card-foot">
                  <span class="tutor-card-meta"><Volume2 :size="14" />{{ voiceName(voices, role.voice_id) }} · {{ voiceLabel(voices, role.voice_id) }} · {{ formatRoleSpeed(role.speed) }}</span>
                  <span class="tutor-card-actions">
                    <button class="tutor-mini-btn" type="button" @click="openRoleEditor(role, true)"><Copy :size="14" />{{ t('Copy', '复制') }}</button>
                  </span>
                </footer>
              </article>
            </div>
          </section>

          <section class="tutor-subsection">
            <h3 class="tutor-subhead">{{ t('My roles', '我的角色') }} <small>{{ customRoles.length }}</small></h3>
            <div v-if="customRoles.length" class="tutor-card-grid role-grid">
              <article v-for="role in customRoles" :key="role.id" class="tutor-role-card card is-custom">
                <header class="tutor-role-card-head">
                  <span class="tutor-monogram" aria-hidden="true">{{ monogram(role.name) }}</span>
                  <div>
                    <h3>{{ role.name }}</h3>
                    <p>{{ role.identity || t('Custom role', '自定义角色') }}</p>
                  </div>
                  <span class="tutor-tag is-custom">{{ t('Custom', '自定义') }}</span>
                </header>
                <p class="tutor-card-desc">{{ role.persona || role.opening_line || t('No persona description yet.', '还没有填写性格描述。') }}</p>
                <footer class="tutor-card-foot">
                  <span class="tutor-card-meta"><Volume2 :size="14" />{{ voiceName(voices, role.voice_id) }} · {{ voiceLabel(voices, role.voice_id) }} · {{ formatRoleSpeed(role.speed) }}</span>
                  <span class="tutor-card-actions">
                    <button class="tutor-mini-btn" type="button" @click="openRoleEditor(role)"><Edit3 :size="14" />{{ t('Edit', '编辑') }}</button>
                    <button class="tutor-mini-btn is-danger" type="button" @click="askDelete('role', role)"><Trash2 :size="14" />{{ t('Delete', '删除') }}</button>
                  </span>
                </footer>
              </article>
            </div>
            <div v-else class="tutor-empty-card card">
              <span class="tutor-empty-icon"><UserRound :size="22" /></span>
              <strong>{{ t('No custom roles yet', '还没有自定义角色') }}</strong>
              <p>{{ t('Duplicate a preset role and tweak it, or start from a blank character.', '可以复制一个预设角色来改，也可以从空白角色开始创建。') }}</p>
              <button class="button secondary compact" type="button" @click="openRoleEditor(null)"><Plus :size="15" />{{ t('New role', '新建角色') }}</button>
            </div>
          </section>
        </section>

        <!-- ============ TOPICS ============ -->
        <section v-else-if="tab === 'topics'" class="tutor-tab-panel">
          <header class="tutor-section-head">
            <div>
              <p class="eyebrow">SCENARIOS</p>
              <h2>{{ t('Topics', '主题') }}</h2>
              <p class="tutor-section-sub">{{ t('A topic sets the scene, your goal and a few phrases worth using. Presets can be copied and edited.', '主题决定对话场景、你的目标，以及几句值得用上的关键句型。预设主题可以复制后修改，也可以完全新建。') }}</p>
            </div>
            <button class="button compact" type="button" @click="openTopicEditor(null)"><Plus :size="16" />{{ t('New topic', '新建主题') }}</button>
          </header>

          <div class="tutor-filter-row">
            <button
              v-for="option in categoryFilterOptions"
              :key="option.value"
              type="button"
              class="tutor-filter-chip"
              :class="{ active: topicFilter === option.value }"
              @click="topicFilter = option.value"
            >
              {{ option.label }}
              <small>{{ option.value === ALL_CATEGORIES ? topics.length : topicCountFor(option.value) }}</small>
            </button>
            <span class="tutor-filter-count">{{ t(`${filteredTopicCount} topics`, `${filteredTopicCount} 个主题`) }}</span>
          </div>

          <div v-if="filteredTopics.length" class="tutor-card-grid topic-grid">
            <article v-for="topic in filteredTopics" :key="topic.id" class="tutor-topic-card card">
              <header class="tutor-topic-card-head">
                <span class="tutor-topic-cat">{{ topic.category }}</span>
                <span class="tutor-level">{{ difficultyLabel(topic.difficulty) }}</span>
                <span class="tutor-tag" :class="{ 'is-custom': !topic.is_preset }">{{ topic.is_preset ? t('Preset', '预设') : t('Custom', '自定义') }}</span>
              </header>
              <h3>{{ topic.title }}</h3>
              <p class="tutor-card-desc">{{ topic.description || topic.learner_goal || '—' }}</p>
              <div v-if="topic.learner_goal" class="tutor-topic-goal">
                <span>{{ t('Goal', '目标') }}</span>
                <p>{{ topic.learner_goal }}</p>
              </div>
              <div v-if="topic.key_phrases?.length" class="tutor-topic-phrases">
                <span v-for="phrase in topic.key_phrases.slice(0, 2)" :key="phrase">{{ phrase }}</span>
                <small v-if="topic.key_phrases.length > 2">+{{ topic.key_phrases.length - 2 }}</small>
              </div>
              <footer class="tutor-card-foot">
                <span class="tutor-card-meta"><MessageSquareText :size="14" />{{ topic.key_phrases.length }} {{ t('phrases', '句型') }}</span>
                <span class="tutor-card-actions">
                  <button v-if="topic.is_preset" class="tutor-mini-btn" type="button" @click="openTopicEditor(topic, true)"><Copy :size="14" />{{ t('Copy', '复制') }}</button>
                  <template v-else>
                    <button class="tutor-mini-btn" type="button" @click="openTopicEditor(topic)"><Edit3 :size="14" />{{ t('Edit', '编辑') }}</button>
                    <button class="tutor-mini-btn is-danger" type="button" @click="askDelete('topic', topic)"><Trash2 :size="14" />{{ t('Delete', '删除') }}</button>
                  </template>
                </span>
              </footer>
            </article>
          </div>
          <div v-else class="tutor-empty-card card">
            <span class="tutor-empty-icon"><LibraryBig :size="22" /></span>
            <strong>{{ t('No topics in this category yet', '这个分类下还没有主题') }}</strong>
            <button class="button secondary compact" type="button" @click="openTopicEditor(null)"><Plus :size="15" />{{ t('New topic', '新建主题') }}</button>
          </div>
        </section>

        <!-- ============ HISTORY ============ -->
        <section v-else class="tutor-tab-panel">
          <header class="tutor-section-head">
            <div>
              <p class="eyebrow">TRANSCRIPTS & REVIEWS</p>
              <h2>{{ t('Practice history', '练习记录') }}</h2>
              <p class="tutor-section-sub">{{ t('Open a completed session for its review, or pick up an unfinished conversation.', '已完成的对话可以打开复盘；还没聊完的，可以继续回到对话房间。') }}</p>
            </div>
          </header>

          <div v-if="sessions.length" class="tutor-history-list">
            <article v-for="item in sessions" :key="item.id" class="tutor-history-row card" :class="item.status">
              <span class="tutor-monogram" aria-hidden="true">{{ monogram(item.role_name) }}</span>
              <div class="tutor-history-main">
                <div class="tutor-history-title">
                  <h3>{{ item.role_name }} <small>×</small> {{ summaryTopicTitle(item) }}</h3>
                  <span class="tutor-badge" :class="item.status">{{ item.status === 'completed' ? t('Completed', '已完成') : t('In progress', '进行中') }}</span>
                </div>
                <p class="tutor-history-meta">
                  {{ summaryMeta(item) }}
                </p>
                <p v-if="item.summary" class="tutor-history-summary">{{ item.summary }}</p>
              </div>
              <div class="tutor-history-actions">
                <button class="button compact" type="button" :disabled="busySessionId === item.id" @click="enterSession(item)">
                  <LoaderCircle v-if="busySessionId === item.id" :size="15" class="tutor-spin" />
                  <BookOpenText v-else-if="item.status === 'completed'" :size="15" />
                  <Mic v-else :size="15" />
                  {{ item.status === 'completed' ? t('View review', '查看复盘') : t('Continue', '继续对话') }}
                </button>
                <button class="tutor-mini-btn" type="button" :disabled="busyRepeatId === item.id" @click="repeatFromSummary(item)">
                  <LoaderCircle v-if="busyRepeatId === item.id" :size="14" class="tutor-spin" />
                  <RotateCcw v-else :size="14" />{{ t('Again', '再练一次') }}
                </button>
                <button class="tutor-mini-btn is-danger" type="button" :aria-label="t('Delete record', '删除记录')" @click="askDelete('session', item)"><Trash2 :size="14" /></button>
              </div>
            </article>
          </div>
          <div v-else class="tutor-empty-card card">
            <span class="tutor-empty-icon"><History :size="22" /></span>
            <strong>{{ t('No practice records yet', '还没有练习记录') }}</strong>
            <p>{{ t('Start your first conversation in the Practice tab. Your transcript and review will appear here.', '去“练习”页开始第一次对话，对话记录和复盘会保存在这里。') }}</p>
            <button class="button secondary compact" type="button" @click="switchTab('practice')"><Mic :size="15" />{{ t('Go to practice', '去练习') }}</button>
          </div>
        </section>

        <footer class="tutor-page-foot">
          <span>{{ t('Voice: Volcengine Doubao Speech (Seed TTS 3.0 + streaming ASR 2.0)', '语音：火山引擎豆包语音（Seed TTS 3.0 + 流式 ASR 2.0）') }}</span>
          <span>{{ t('Roles, topics and transcripts stay on this device.', '角色、主题和对话记录只保存在本机。') }}</span>
        </footer>
      </template>
    </template>

    <!-- ============ PICKER MODAL ============ -->
    <div v-if="pickerMode" class="tutor-overlay" @click.self="pickerMode = null">
      <section class="tutor-modal is-picker card" role="dialog" aria-modal="true" :aria-label="pickerMode === 'role' ? t('Choose a role', '选择角色') : t('Choose a topic', '选择主题')">
        <header class="tutor-modal-head">
          <div>
            <p class="eyebrow">{{ pickerMode === 'role' ? 'CAST' : 'SCENARIOS' }}</p>
            <h2>{{ pickerMode === 'role' ? t('Choose a role', '选择角色') : t('Choose a topic', '选择主题') }}</h2>
          </div>
          <button class="tutor-icon-btn" type="button" :aria-label="t('Close', '关闭')" @click="pickerMode = null"><X :size="18" /></button>
        </header>

        <div class="tutor-picker-tools">
          <label class="tutor-search">
            <Search :size="16" />
            <input ref="pickerSearch" v-model="pickerQuery" type="search" :placeholder="pickerMode === 'role' ? t('Search name, identity or personality', '搜索名字、身份或性格') : t('Search title, description or phrases', '搜索标题、描述或句型')">
          </label>
          <div v-if="pickerMode === 'topic'" class="tutor-picker-cats">
            <button
              v-for="option in categoryFilterOptions"
              :key="option.value"
              type="button"
              :class="{ active: pickerCategory === option.value }"
              @click="pickerCategory = option.value"
            >{{ option.label }}</button>
          </div>
        </div>

        <div v-if="pickerMode === 'role'" class="tutor-picker-grid">
          <button
            v-for="role in pickerRoles"
            :key="role.id"
            class="tutor-pick-option"
            :class="{ active: selectedRoleId === role.id }"
            type="button"
            @click="selectRole(role.id!)"
          >
            <span class="tutor-monogram is-small" aria-hidden="true">{{ monogram(role.name) }}</span>
            <span class="tutor-pick-option-main">
              <strong>{{ role.name }} <small>{{ role.identity }}</small></strong>
              <em>{{ role.persona || role.opening_line || t('No description', '暂无描述') }}</em>
              <small><Volume2 :size="12" />{{ voiceLabel(voices, role.voice_id) }} · {{ formatRoleSpeed(role.speed) }}</small>
            </span>
            <Check v-if="selectedRoleId === role.id" :size="17" class="tutor-pick-check" />
          </button>
          <p v-if="!pickerRoles.length" class="tutor-picker-empty">{{ t('No roles match this search.', '没有匹配的角色。') }}</p>
        </div>

        <div v-else class="tutor-picker-grid">
          <button
            v-for="topic in pickerTopics"
            :key="topic.id"
            class="tutor-pick-option is-topic"
            :class="{ active: selectedTopicId === topic.id }"
            type="button"
            @click="selectTopic(topic.id!)"
          >
            <span class="tutor-pick-option-main">
              <small class="tutor-pick-option-cat">{{ topic.category }} · CEFR {{ topic.difficulty }} <template v-if="!topic.is_preset">· {{ t('Custom', '自定义') }}</template></small>
              <strong>{{ topic.title }}</strong>
              <em>{{ topic.description || topic.learner_goal || t('No description', '暂无描述') }}</em>
              <small v-if="topic.learner_goal"><ArrowRight :size="12" />{{ topic.learner_goal }}</small>
            </span>
            <Check v-if="selectedTopicId === topic.id" :size="17" class="tutor-pick-check" />
          </button>
          <p v-if="!pickerTopics.length" class="tutor-picker-empty">{{ t('No topics match this filter.', '没有匹配的主题。') }}</p>
        </div>
      </section>
    </div>

    <!-- ============ ROLE EDITOR ============ -->
    <div v-if="roleEditor" class="tutor-overlay" @click.self="roleEditor = null">
      <section class="tutor-modal card" role="dialog" aria-modal="true" aria-label="Role editor">
        <header class="tutor-modal-head">
          <div>
            <p class="eyebrow">CAST · EDITOR</p>
            <h2>{{ roleEditor.heading }}</h2>
          </div>
          <button class="tutor-icon-btn" type="button" :aria-label="t('Close', '关闭')" @click="roleEditor = null"><X :size="18" /></button>
        </header>
        <form class="tutor-form" @submit.prevent="saveRole">
          <div class="tutor-form-grid">
            <label class="tutor-field">
              <span>{{ t('Name', '名称') }} <b>*</b></span>
              <input v-model="roleEditor.form.name" type="text" maxlength="60" :placeholder="t('e.g. Prof. Evans', '例如：Prof. Evans')" required>
            </label>
            <label class="tutor-field">
              <span>{{ t('Identity', '身份 / 关系') }}</span>
              <input v-model="roleEditor.form.identity" type="text" maxlength="80" :placeholder="t('e.g. graduate-school interviewer', '例如：考研复试考官')">
            </label>
          </div>
          <label class="tutor-field">
            <span>{{ t('Personality & speaking style', '性格与说话方式') }}</span>
            <textarea v-model="roleEditor.form.persona" rows="3" maxlength="2000" :placeholder="t('Calm and professional; listens carefully and asks one specific follow-up…', '例如：沉稳专业，认真倾听；如果回答太笼统，会就一个细节追问……')"></textarea>
          </label>
          <div class="tutor-form-grid">
            <label class="tutor-field">
              <span>{{ t('Voice', '音色') }}</span>
              <select v-model="roleEditor.form.voice_id">
                <option v-for="voice in voices" :key="voice.id" :value="voice.id">{{ voice.name }} · {{ voice.label }}</option>
              </select>
            </label>
            <label class="tutor-field">
              <span>{{ t('Speaking speed', '语速') }} <output>{{ formatRoleSpeed(roleEditor.form.speed) }}</output></span>
              <input v-model.number="roleEditor.form.speed" class="tutor-range" type="range" min="0.8" max="1.2" step="0.05">
            </label>
          </div>
          <label class="tutor-field">
            <span>{{ t('Tone instruction (sent to TTS)', '默认语气指令（传给语音合成）') }}</span>
            <input v-model="roleEditor.form.tone_instruction" type="text" maxlength="200" :placeholder="t('e.g. warm, patient, clear', '例如：温暖、耐心、清晰')">
          </label>
          <label class="tutor-field">
            <span>{{ t('Opening line (optional)', '开场白（可选）') }}</span>
            <textarea v-model="roleEditor.form.opening_line" rows="2" maxlength="500" :placeholder="t('Leave blank and the tutor will greet the learner in character.', '留空则由 AI 按人设自动开场。')"></textarea>
          </label>
          <label class="tutor-field">
            <span>{{ t('Boundaries (optional)', '边界 / 禁忌（可选）') }}</span>
            <input v-model="roleEditor.form.boundaries" type="text" maxlength="500" :placeholder="t('e.g. do not promise admission results', '例如：不承诺录取结果，不讨论无关隐私')">
          </label>
          <details class="tutor-advanced">
            <summary>{{ t('Advanced: extra prompt direction', '高级设定：追加角色提示词') }}</summary>
            <label class="tutor-field">
              <span>{{ t('Extra direction appended to the tutor prompt', '追加给 AI 的角色指令（可选）') }}</span>
              <textarea v-model="roleEditor.form.extra_prompt" rows="3" maxlength="2000" :placeholder="t('Rarely needed. Use it for extra boundaries or a very specific speaking habit.', '通常不需要填；可用来补充特殊习惯或额外边界。')"></textarea>
            </label>
          </details>
          <p v-if="editorError" class="tutor-form-error" role="alert">{{ editorError }}</p>
          <footer class="tutor-modal-foot">
            <button class="button secondary compact" type="button" @click="roleEditor = null">{{ t('Cancel', '取消') }}</button>
            <button class="button compact" type="submit" :disabled="saving"><LoaderCircle v-if="saving" :size="15" class="tutor-spin" /><Check v-else :size="15" />{{ t('Save role', '保存角色') }}</button>
          </footer>
        </form>
      </section>
    </div>

    <!-- ============ TOPIC EDITOR ============ -->
    <div v-if="topicEditor" class="tutor-overlay" @click.self="topicEditor = null">
      <section class="tutor-modal card" role="dialog" aria-modal="true" aria-label="Topic editor">
        <header class="tutor-modal-head">
          <div>
            <p class="eyebrow">SCENARIO · EDITOR</p>
            <h2>{{ topicEditor.heading }}</h2>
          </div>
          <button class="tutor-icon-btn" type="button" :aria-label="t('Close', '关闭')" @click="topicEditor = null"><X :size="18" /></button>
        </header>
        <form class="tutor-form" @submit.prevent="saveTopic">
          <div class="tutor-form-grid">
            <label class="tutor-field">
              <span>{{ t('Title', '标题') }} <b>*</b></span>
              <input v-model="topicEditor.form.title" type="text" maxlength="80" :placeholder="t('e.g. Hotel check-in', '例如：酒店入住')" required>
            </label>
            <div class="tutor-form-grid is-two">
              <label class="tutor-field">
                <span>{{ t('Category', '分类') }}</span>
                <select v-model="topicEditor.form.category">
                  <option v-for="category in categories" :key="category" :value="category">{{ category }}</option>
                </select>
              </label>
              <label class="tutor-field">
                <span>{{ t('Level', '难度') }}</span>
                <select v-model="topicEditor.form.difficulty">
                  <option v-for="level in difficultyOptions" :key="level" :value="level">CEFR {{ level }}</option>
                </select>
              </label>
            </div>
          </div>
          <label class="tutor-field">
            <span>{{ t('Scene description', '场景说明') }}</span>
            <textarea v-model="topicEditor.form.description" rows="2" maxlength="1200" :placeholder="t('What is happening in this scene?', '这个场景正在发生什么？')"></textarea>
          </label>
          <div class="tutor-form-grid">
            <label class="tutor-field">
              <span>{{ t('Your goal', '我的目标') }}</span>
              <textarea v-model="topicEditor.form.learner_goal" rows="2" maxlength="600" :placeholder="t('What should the learner accomplish?', '学习者这一轮要完成什么？')"></textarea>
            </label>
            <label class="tutor-field">
              <span>{{ t('The other person’s stance (optional)', '对方立场 / 目标（可选）') }}</span>
              <textarea v-model="topicEditor.form.ai_stance" rows="2" maxlength="600" :placeholder="t('e.g. reluctant to agree, asks for specifics', '例如：不太情愿答应，会追问细节')"></textarea>
            </label>
          </div>
          <label class="tutor-field">
            <span>{{ t('Key phrases (one per line)', '关键句型（每行一句）') }}</span>
            <textarea v-model="topicEditor.phrasesText" rows="4" maxlength="2000" placeholder="Could I get a ...?&#10;What would you recommend?&#10;For here, please."></textarea>
          </label>
          <label class="tutor-field">
            <span>{{ t('Opening question (optional)', '开场问题（可选）') }}</span>
            <input v-model="topicEditor.form.opening_question" type="text" maxlength="500" :placeholder="t('e.g. What can I get for you today?', '例如：What can I get for you today?')">
          </label>
          <p v-if="editorError" class="tutor-form-error" role="alert">{{ editorError }}</p>
          <footer class="tutor-modal-foot">
            <button class="button secondary compact" type="button" @click="topicEditor = null">{{ t('Cancel', '取消') }}</button>
            <button class="button compact" type="submit" :disabled="saving"><LoaderCircle v-if="saving" :size="15" class="tutor-spin" /><Check v-else :size="15" />{{ t('Save topic', '保存主题') }}</button>
          </footer>
        </form>
      </section>
    </div>

    <!-- ============ SPEECH CONFIG ============ -->
    <div v-if="speechModalOpen" class="tutor-overlay" @click.self="speechModalOpen = false">
      <section class="tutor-modal is-speech card" role="dialog" aria-modal="true" :aria-label="t('Configure speech model', '配置语音模型')">
        <header class="tutor-modal-head">
          <div>
            <p class="eyebrow">SPEECH · VOLCENGINE DOUBAO</p>
            <h2>{{ t('Configure speech model', '配置语音模型') }}</h2>
          </div>
          <button class="tutor-icon-btn" type="button" :aria-label="t('Close', '关闭')" @click="speechModalOpen = false"><X :size="18" /></button>
        </header>

        <div class="tutor-speech-models">
          <span class="tutor-speech-model"><b>TTS</b>{{ t('Seed TTS 3.0', 'Seed TTS 3.0') }} · doubao-seed-tts-3.0</span>
          <span class="tutor-speech-model"><b>ASR</b>{{ t('Streaming ASR 2.0', '流式语音识别 2.0') }} · volc.seedasr.sauc.duration</span>
        </div>

        <div class="tutor-speech-source" :class="`is-${speechSource}`">
          <ShieldCheck :size="16" />
          <span v-if="speechSource === 'app'">{{ t('An API key is saved in the app (DPAPI-encrypted) and takes priority over the environment variable.', '已在软件内保存 API Key（Windows DPAPI 加密）；软件内保存的 Key 优先于环境变量。') }}</span>
          <span v-else-if="speechSource === 'env'">{{ t('Currently using the VOLC_SPEECH_API_KEY environment variable. Saving a key below will override it.', '当前使用环境变量 VOLC_SPEECH_API_KEY；在下方保存 Key 后将优先使用软件内设置。') }}</span>
          <span v-else>{{ t('No speech API key is configured yet.', '尚未配置语音 API Key。') }}</span>
        </div>

        <ol class="tutor-speech-steps">
          <li>{{ t('Open the Volcengine Doubao Speech console (console.volcengine.com/speech) and confirm the project at the top-left (usually default).', '打开火山引擎豆包语音控制台（console.volcengine.com/speech），确认左上角项目（通常是 default）。') }}</li>
          <li>{{ t('Under “开通管理”, make sure “豆包语音合成模型 3.0” and “豆包流式语音识别模型 2.0” are opened or trial-claimed.', '在「开通管理」确认已开通或领取试用：豆包语音合成模型 3.0、豆包流式语音识别模型 2.0。') }}</li>
          <li>{{ t('Go to “API Key 管理” and create/copy an API Key (a UUID-style speech key, not an Ark key starting with ark-).', '在「API Key 管理」创建/复制 API Key（UUID 形式的豆包语音 Key，不是方舟 ark- 开头的 Key）。') }}</li>
          <li>{{ t('Paste it below and click “Save & test”. Once verified, close this dialog and start a voice conversation.', '粘贴到下方，点「保存并测试」；验证通过后关闭弹窗即可开始语音对话。') }}</li>
        </ol>

        <form class="tutor-form" @submit.prevent="saveSpeechConfig">
          <label class="tutor-field">
            <span>{{ t('Doubao Speech API Key', '豆包语音 API Key') }}</span>
            <input
              v-model="speechKeyInput"
              type="password"
              autocomplete="off"
              spellcheck="false"
              maxlength="512"
              :placeholder="speechSource === 'app' ? t('Saved — paste a new key only to replace it', '已保存；只有更换时才需要粘贴新 Key') : t('Paste the UUID-format Doubao Speech API Key', '粘贴 UUID 形式的豆包语音 API Key')"
            >
          </label>
          <p v-if="speechModalError" class="tutor-form-error" role="alert">{{ speechModalError }}</p>
          <p v-if="speechModalNotice" class="tutor-form-success" role="status">{{ speechModalNotice }}</p>
          <footer class="tutor-modal-foot">
            <button v-if="speechSource === 'app'" class="button secondary compact" type="button" :disabled="speechBusy" @click="clearSpeechConfig">
              <Trash2 :size="14" />{{ t('Remove saved key', '清除已保存 Key') }}
            </button>
            <span class="tutor-modal-spacer"></span>
            <button class="button secondary compact" type="button" :disabled="speechBusy" @click="speechModalOpen = false">{{ t('Close', '关闭') }}</button>
            <button class="button compact" type="submit" :disabled="speechBusy || !speechKeyInput.trim()">
              <LoaderCircle v-if="speechBusy" :size="15" class="tutor-spin" /><KeyRound v-else :size="15" />
              {{ speechBusy ? t('Saving & testing…', '正在保存并测试…') : t('Save & test', '保存并测试') }}
            </button>
          </footer>
        </form>
      </section>
    </div>

    <!-- ============ CONFIRM ============ -->
    <div v-if="confirmState" class="tutor-overlay" @click.self="confirmState = null">
      <section class="tutor-modal is-confirm card" role="alertdialog" aria-modal="true" :aria-label="confirmState.title">
        <header class="tutor-modal-head">
          <div>
            <p class="eyebrow">CONFIRM</p>
            <h2>{{ confirmState.title }}</h2>
          </div>
          <button class="tutor-icon-btn" type="button" :aria-label="t('Close', '关闭')" @click="confirmState = null"><X :size="18" /></button>
        </header>
        <p class="tutor-confirm-text">{{ confirmState.message }}</p>
        <footer class="tutor-modal-foot">
          <button class="button secondary compact" type="button" @click="confirmState = null">{{ t('Cancel', '取消') }}</button>
          <button class="button compact is-danger" type="button" :disabled="deleting" @click="confirmDelete">
            <LoaderCircle v-if="deleting" :size="15" class="tutor-spin" /><Trash2 v-else :size="15" />{{ t('Delete', '删除') }}
          </button>
        </footer>
      </section>
    </div>
  </div>
</template>

<style scoped>
.tutor-page {
  width: min(100%, 1460px);
  margin: 0 auto;
  padding: 34px clamp(20px, 3.4vw, 54px) 72px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.tutor-spin { animation: tutor-rotate 1s linear infinite; }
@keyframes tutor-rotate { to { transform: rotate(360deg); } }

.tutor-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; flex-wrap: wrap; }
.tutor-head-copy { max-width: 700px; }
.tutor-head-copy .eyebrow { margin: 0 0 7px; }
.tutor-head-copy h1 { margin: 0 0 8px; font-size: clamp(1.9rem, 2.8vw, 2.55rem); }
.tutor-head-copy .lead { margin: 0; font-size: .92rem; }
.tutor-head-side { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
.tutor-status-pill {
  display: inline-flex; align-items: center; gap: 7px; padding: 6px 11px; border-radius: 999px;
  border: 1px solid var(--line); background: var(--surface); color: var(--muted);
  font-size: .74rem; font-weight: 600; max-width: 250px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.tutor-status-pill.is-ok { color: var(--ink-soft); border-color: var(--line-strong); }
.tutor-status-pill.is-button { font: inherit; font-size: .74rem; font-weight: 600; cursor: pointer; transition: border-color .15s ease, color .15s ease, background-color .15s ease; }
.tutor-status-pill.is-button:hover { border-color: var(--ink); color: var(--ink); background: var(--surface-raised); }
.tutor-status-pill.is-button > svg { flex: none; opacity: .7; }
.tutor-status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); opacity: .5; flex: none; }
.tutor-status-pill.is-ok .tutor-status-dot { background: var(--marker); opacity: 1; box-shadow: 0 0 0 3px var(--marker-soft); }

.tutor-loading { display: flex; align-items: center; justify-content: center; gap: 9px; padding: 46px 20px; color: var(--muted); font-size: .9rem; }
.tutor-banner { display: flex; align-items: center; gap: 10px; padding: 10px 13px; border-radius: 11px; border: 1px solid var(--line); font-size: .84rem; line-height: 1.5; }
.tutor-banner span { flex: 1; min-width: 0; }
.tutor-banner.is-error { background: var(--danger-soft); border-color: color-mix(in srgb, var(--danger) 36%, var(--line)); color: var(--danger); }
.tutor-banner-close { display: inline-flex; border: 0; background: transparent; color: inherit; padding: 4px; border-radius: 6px; }
.tutor-banner-close:hover { background: color-mix(in srgb, currentColor 12%, transparent); }
.tutor-link-btn { display: inline-flex; align-items: center; gap: 5px; border: 0; background: transparent; color: var(--ink-soft); font-size: .78rem; font-weight: 600; padding: 5px 6px; border-radius: 7px; white-space: nowrap; }
.tutor-link-btn:hover { color: var(--ink); background: var(--surface); }
.tutor-config-note { display: flex; gap: 11px; align-items: center; padding: 13px 15px; border: 1px solid color-mix(in srgb, var(--marker) 55%, var(--line)); border-radius: 13px; background: var(--marker-faint); flex-wrap: wrap; }
.tutor-config-note > svg { flex: none; color: var(--ink-soft); }
.tutor-config-note > div { flex: 1 1 320px; min-width: 0; }
.tutor-config-note strong { display: block; font-size: .86rem; color: var(--ink); margin-bottom: 2px; }
.tutor-config-note p { margin: 0; color: var(--ink-soft); font-size: .8rem; line-height: 1.65; overflow-wrap: anywhere; }
.tutor-config-note .button { flex: none; white-space: nowrap; }

.tutor-tabs { display: flex; align-items: center; gap: 4px; border-bottom: 1px solid var(--line); overflow-x: auto; }
.tutor-tabs button {
  position: relative; display: inline-flex; align-items: center; gap: 7px; padding: 10px 14px 11px;
  border: 0; background: transparent; color: var(--muted); font-size: .86rem; font-weight: 600; white-space: nowrap;
  border-radius: 9px 9px 0 0;
}
.tutor-tabs button:hover { color: var(--ink); background: color-mix(in srgb, var(--ink) 4%, transparent); }
.tutor-tabs button.active { color: var(--ink); }
.tutor-tabs button.active::after { content: ""; position: absolute; left: 12px; right: 12px; bottom: -1px; height: 3px; border-radius: 3px 3px 0 0; background: var(--marker); }
.tutor-tabs button small { font-size: .66rem; color: var(--muted); font-weight: 500; }

.tutor-tab-panel { display: flex; flex-direction: column; gap: 22px; }
.tutor-composer { padding: 24px 24px 20px; display: flex; flex-direction: column; gap: 18px; background: linear-gradient(180deg, color-mix(in srgb, var(--surface) 95%, var(--marker) 5%), var(--surface) 42%); }
.tutor-composer-head .eyebrow { margin: 0 0 5px; color: var(--muted); font-size: .64rem; }
.tutor-composer-head h2 { margin: 0 0 5px; font-size: clamp(1.35rem, 2vw, 1.68rem); line-height: 1.2; }
.tutor-composer-head p:last-child { margin: 0; color: var(--muted); font-size: .84rem; line-height: 1.6; }

.tutor-picks { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: stretch; gap: 10px; }

/* Free talk tab: character picker + start panel */
.tutor-free-hero {
  display: flex; align-items: flex-end; justify-content: space-between; gap: 18px 28px; flex-wrap: wrap;
  padding: 22px 24px 20px;
  background: linear-gradient(135deg, color-mix(in srgb, var(--marker) 9%, var(--surface)), var(--surface) 58%);
}
.tutor-free-hero-copy { flex: 1 1 420px; min-width: 0; }
.tutor-free-hero-copy .eyebrow { margin: 0 0 6px; color: var(--muted); font-size: .64rem; }
.tutor-free-hero-copy h2 { margin: 0 0 7px; font-size: clamp(1.35rem, 2vw, 1.68rem); line-height: 1.22; }
.tutor-free-hero-copy p:last-child { margin: 0; max-width: 64ch; color: var(--muted); font-size: .84rem; line-height: 1.65; }
.tutor-free-perks { display: flex; flex-wrap: wrap; gap: 7px; }
.tutor-free-perks span {
  display: inline-flex; align-items: center; gap: 5px; padding: 6px 10px;
  border: 1px solid var(--line); border-radius: 999px; background: var(--surface);
  color: var(--ink-soft); font-size: .72rem; font-weight: 600; white-space: nowrap;
}
.tutor-free-perks svg { color: var(--primary); }
.tutor-free-picker { display: flex; flex-direction: column; gap: 14px; }
.tutor-free-roles { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; }
.tutor-free-role {
  position: relative; display: flex; align-items: flex-start; gap: 12px; min-width: 0;
  padding: 14px 14px 13px; border: 1px solid var(--line); border-radius: 14px;
  background: var(--surface); color: var(--ink); text-align: left;
  transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease, background-color .15s ease;
}
.tutor-free-role:hover { transform: translateY(-1px); border-color: var(--line-strong); background: var(--surface-raised); box-shadow: var(--shadow-sm); }
.tutor-free-role.active { border-color: var(--ink); background: var(--surface-raised); box-shadow: 3px 3px 0 var(--marker); }
.tutor-free-role.active:hover { transform: none; }
.tutor-free-role-copy { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.tutor-free-role-title { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.tutor-free-role-title strong { font-family: var(--font-display); font-size: 1rem; font-weight: 700; line-height: 1.3; color: var(--ink); }
.tutor-free-role-title em {
  font-style: normal; padding: 1px 7px; border-radius: 999px;
  background: var(--primary-soft); color: var(--ink-soft); font-size: .64rem; font-weight: 600; line-height: 1.45;
}
.tutor-free-role-title em.is-custom { background: var(--marker-faint); color: var(--ink-soft); }
.tutor-free-role-copy small { color: var(--muted); font-size: .72rem; line-height: 1.45; }
.tutor-free-role-copy p {
  margin: 2px 0 0; color: var(--ink-soft); font-size: .78rem; line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.tutor-free-role-check { flex: none; align-self: center; color: var(--primary); }
.tutor-free-composer { padding: 18px 22px 18px; display: flex; flex-direction: column; gap: 16px; }
.tutor-free-settings-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 10px 18px; flex-wrap: wrap; }
.tutor-free-settings-head .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .64rem; }
.tutor-free-settings-head h3 { margin: 0; font-size: 1.22rem; line-height: 1.25; letter-spacing: -.01em; }
.tutor-free-settings-picked {
  display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px;
  border: 1px solid var(--line); border-radius: 999px; background: var(--surface);
  color: var(--ink-soft); font-size: .72rem; font-weight: 600; white-space: nowrap;
}
.tutor-free-settings-picked svg { color: var(--primary); }
.tutor-free-composer .tutor-settings { padding-top: 0; border-top: 0; }
@media (max-width: 640px) {
  .tutor-free-hero { padding: 18px 16px 16px; }
  .tutor-free-roles { grid-template-columns: 1fr; }
  .tutor-free-composer { padding: 16px; }
}
.tutor-picks-x { align-self: center; color: var(--muted); font-family: var(--font-display); font-size: 1.2rem; opacity: .55; }
.tutor-pick-card {
  display: flex; flex-direction: column; gap: 9px; min-height: 176px; padding: 15px 16px 13px;
  border: 1px solid var(--line); border-radius: 14px; background: var(--surface-raised);
  text-align: left; color: var(--ink); transition: border-color .15s ease, box-shadow .15s ease, transform .15s ease;
}
.tutor-pick-card:hover { border-color: var(--line-strong); transform: translateY(-1px); box-shadow: var(--shadow-sm); }
.tutor-pick-card.filled { border-color: color-mix(in srgb, var(--ink) 26%, var(--line)); }
.tutor-pick-label { color: var(--muted); font-size: .64rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.tutor-pick-main { display: flex; align-items: center; gap: 11px; min-width: 0; }
.tutor-pick-main.is-topic { align-items: flex-start; }
.tutor-pick-main strong { display: block; font-family: var(--font-display); font-size: 1.16rem; line-height: 1.25; color: var(--ink); }
.tutor-pick-main small { display: block; margin-top: 2px; color: var(--muted); font-size: .74rem; }
.tutor-pick-desc {
  margin: 0; color: var(--ink-soft); font-size: .8rem; line-height: 1.6;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.tutor-pick-foot { margin-top: auto; display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; color: var(--muted); font-size: .7rem; }
.tutor-pick-foot span { display: inline-flex; align-items: center; gap: 5px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tutor-pick-foot em { display: inline-flex; align-items: center; gap: 4px; font-style: normal; font-weight: 700; color: var(--ink); white-space: nowrap; }
.tutor-pick-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; color: var(--muted); font-size: .8rem; border: 1px dashed var(--line); border-radius: 10px; }
.tutor-monogram {
  display: inline-grid; place-items: center; width: 42px; height: 42px; flex: none; border-radius: 50%;
  background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink); font-family: var(--font-display); font-size: .86rem; font-weight: 700;
  letter-spacing: .02em;
  box-shadow: 3px 3px 0 0 var(--tutor-avatar-shadow), 4.5px 4.5px 0 0 var(--tutor-avatar-border);
}
.tutor-monogram.is-small { width: 36px; height: 36px; font-size: .74rem; box-shadow: 2.5px 2.5px 0 0 var(--tutor-avatar-shadow), 4px 4px 0 0 var(--tutor-avatar-border); }

.tutor-settings { display: flex; flex-wrap: wrap; gap: 14px 22px; padding-top: 14px; border-top: 1px dashed var(--line); }
.tutor-setting-group { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.tutor-setting-group.is-wide { flex: 1 1 320px; }
.tutor-setting-label { color: var(--muted); font-size: .64rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.tutor-pills { display: flex; flex-wrap: wrap; gap: 6px; }
.tutor-pills button {
  padding: 6px 12px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface);
  color: var(--ink-soft); font-size: .78rem; font-weight: 600; line-height: 1.3; transition: all .15s ease;
}
.tutor-pills button:hover { border-color: var(--line-strong); color: var(--ink); }
.tutor-pills button.active {
  border-color: transparent; background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink);
  box-shadow: 2.5px 2.5px 0 0 var(--tutor-avatar-shadow), 4px 4px 0 0 var(--tutor-avatar-border);
}
.tutor-setting-note { color: var(--muted); font-size: .72rem; line-height: 1.45; }

.tutor-composer-foot { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-top: 4px; }
.tutor-composer-note { margin: 0; display: flex; align-items: flex-start; gap: 7px; color: var(--muted); font-size: .78rem; line-height: 1.55; max-width: 62ch; }
.tutor-composer-note svg { flex: none; margin-top: 2px; }
.tutor-start-btn { display: inline-flex; align-items: center; gap: 8px; padding: 10px 19px; min-height: 44px; font-size: .9rem; }
.tutor-start-btn:disabled { opacity: .45; cursor: not-allowed; }

.tutor-section { display: flex; flex-direction: column; gap: 12px; }
.tutor-section-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.tutor-section-head > div { min-width: 0; }
.tutor-section-head .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .62rem; }
.tutor-section-head h2 { margin: 0; font-size: clamp(1.25rem, 1.8vw, 1.5rem); line-height: 1.2; }
.tutor-section-sub { margin: 5px 0 0; color: var(--muted); font-size: .82rem; line-height: 1.6; max-width: 68ch; }
.tutor-section-head > .tutor-section-sub { margin: 0; max-width: 38ch; font-size: .76rem; text-align: right; }

.tutor-scene-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(228px, 1fr)); gap: 10px; }
.tutor-scene-card {
  display: flex; flex-direction: column; gap: 8px; padding: 13px 14px 12px; text-align: left;
  border: 1px solid var(--line); border-radius: 13px; background: var(--surface); color: var(--ink);
  transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease;
}
.tutor-scene-card:hover { transform: translateY(-2px); border-color: var(--line-strong); box-shadow: var(--shadow-sm); }
.tutor-scene-card.active { border-color: var(--ink); box-shadow: 3px 3px 0 var(--marker); }
.tutor-scene-index { display: flex; align-items: center; justify-content: space-between; gap: 6px; color: var(--muted); font-size: .64rem; font-weight: 700; letter-spacing: .08em; }
.tutor-scene-index small { font-weight: 600; letter-spacing: 0; font-size: .66rem; padding: 2px 6px; border-radius: 999px; background: var(--surface-raised); border: 1px solid var(--line); color: var(--ink-soft); }
.tutor-scene-people { display: flex; align-items: center; gap: 9px; }
.tutor-scene-people strong { display: block; font-size: .88rem; line-height: 1.25; }
.tutor-scene-people small { display: block; color: var(--muted); font-size: .68rem; margin-top: 1px; }
.tutor-scene-topic { font-family: var(--font-display); font-size: 1.02rem; line-height: 1.35; color: var(--ink); }
.tutor-scene-foot { margin-top: auto; padding-top: 6px; display: flex; align-items: center; justify-content: space-between; gap: 8px; border-top: 1px dashed var(--line); color: var(--muted); font-size: .7rem; }
.tutor-scene-foot em { display: inline-flex; align-items: center; gap: 4px; font-style: normal; color: var(--ink-soft); font-weight: 600; }

.tutor-recent-list { display: grid; gap: 7px; }
.tutor-recent-row {
  display: flex; align-items: center; gap: 11px; padding: 10px 13px; text-align: left;
  border: 1px solid var(--line); border-radius: 12px; background: var(--surface); color: var(--ink);
}
.tutor-recent-row:hover { border-color: var(--line-strong); background: var(--surface-raised); }
.tutor-recent-main { flex: 1; min-width: 0; }
.tutor-recent-main strong { display: block; font-size: .86rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-recent-main small { display: block; margin-top: 2px; color: var(--muted); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-recent-arrow { color: var(--muted); flex: none; }
.tutor-badge { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--muted); font-size: .64rem; font-weight: 700; white-space: nowrap; flex: none; }
.tutor-badge.completed { border-color: color-mix(in srgb, var(--marker) 65%, var(--line)); background: var(--marker-faint); color: var(--ink); }
.tutor-badge.active { border-color: var(--line-strong); color: var(--ink-soft); }

/* cards grids */
.tutor-subsection { display: flex; flex-direction: column; gap: 11px; }
.tutor-subhead { margin: 0; font-size: 1.02rem; display: flex; align-items: baseline; gap: 7px; }
.tutor-subhead small { color: var(--muted); font-family: inherit; font-size: .72rem; font-weight: 500; }
.tutor-card-grid { display: grid; gap: 12px; }
.role-grid { grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); }
.topic-grid { grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); }
.tutor-role-card, .tutor-topic-card { display: flex; flex-direction: column; gap: 10px; padding: 16px 16px 13px; min-width: 0; }
.tutor-role-card.is-custom { border-color: color-mix(in srgb, var(--ink) 24%, var(--line)); }
.tutor-role-card-head { display: flex; align-items: center; gap: 10px; }
.tutor-role-card-head > div { flex: 1; min-width: 0; }
.tutor-role-card-head h3 { margin: 0; font-size: 1.08rem; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-role-card-head p { margin: 2px 0 0; color: var(--muted); font-size: .74rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-tag { display: inline-flex; padding: 2px 7px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface-raised); color: var(--muted); font-size: .62rem; font-weight: 700; white-space: nowrap; }
.tutor-tag.is-custom { border-color: var(--ink); background: var(--marker); color: #172033; }
.tutor-card-desc { margin: 0; color: var(--ink-soft); font-size: .8rem; line-height: 1.62; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.tutor-card-foot { margin-top: auto; padding-top: 9px; border-top: 1px dashed var(--line); display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.tutor-card-meta { display: inline-flex; align-items: center; gap: 5px; color: var(--muted); font-size: .7rem; min-width: 0; }
.tutor-card-actions { display: inline-flex; gap: 5px; flex-wrap: wrap; }
.tutor-mini-btn { display: inline-flex; align-items: center; gap: 4px; padding: 4px 7px; border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--ink-soft); font-size: .72rem; font-weight: 600; white-space: nowrap; }
.tutor-mini-btn:hover:not(:disabled) { border-color: var(--line); background: var(--surface-raised); color: var(--ink); }
.tutor-mini-btn.is-danger { color: var(--danger); }
.tutor-mini-btn.is-danger:hover:not(:disabled) { border-color: color-mix(in srgb, var(--danger) 35%, var(--line)); background: var(--danger-soft); }
.tutor-mini-btn:disabled { opacity: .5; cursor: not-allowed; }

.tutor-topic-card-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.tutor-topic-cat { color: var(--ink-soft); font-size: .66rem; font-weight: 700; letter-spacing: .05em; }
.tutor-level { padding: 2px 6px; border-radius: 4px; background: var(--ink); color: var(--surface); font-size: .6rem; font-weight: 700; letter-spacing: .04em; }
.tutor-topic-card h3 { margin: 0; font-family: var(--font-display); font-size: 1.14rem; line-height: 1.28; }
.tutor-topic-goal { padding: 8px 10px; border-left: 2px solid var(--marker); background: var(--marker-faint); border-radius: 0 7px 7px 0; }
.tutor-topic-goal span { display: block; color: var(--muted); font-size: .6rem; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; margin-bottom: 2px; }
.tutor-topic-goal p { margin: 0; color: var(--ink-soft); font-size: .76rem; line-height: 1.55; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.tutor-topic-phrases { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.tutor-topic-phrases span { max-width: 100%; padding: 3px 7px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface-raised); color: var(--muted); font-size: .67rem; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-topic-phrases small { color: var(--muted); font-size: .66rem; }

.tutor-filter-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.tutor-filter-chip { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink-soft); font-size: .76rem; font-weight: 600; }
.tutor-filter-chip small { color: var(--muted); font-size: .66rem; font-weight: 500; }
.tutor-filter-chip:hover { border-color: var(--line-strong); }
.tutor-filter-chip.active { border-color: var(--ink); background: var(--ink); color: var(--surface); }
.tutor-filter-chip.active small { color: color-mix(in srgb, var(--surface) 72%, transparent); }
.tutor-filter-count { margin-left: auto; color: var(--muted); font-size: .72rem; }

.tutor-empty-card { display: flex; flex-direction: column; align-items: center; gap: 7px; padding: 34px 20px; text-align: center; color: var(--muted); }
.tutor-empty-icon { display: inline-grid; place-items: center; width: 46px; height: 46px; border-radius: 50%; border: 1px dashed var(--line-strong); background: var(--surface-raised); color: var(--ink-soft); }
.tutor-empty-card strong { color: var(--ink); font-size: .96rem; }
.tutor-empty-card p { margin: 0 0 6px; max-width: 42ch; font-size: .8rem; line-height: 1.6; }

.tutor-history-list { display: grid; gap: 10px; }
.tutor-history-row { display: flex; align-items: flex-start; gap: 13px; padding: 15px 16px; }
.tutor-history-main { flex: 1; min-width: 0; }
.tutor-history-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tutor-history-title h3 { margin: 0; font-family: var(--font-display); font-size: 1.06rem; line-height: 1.3; }
.tutor-history-title h3 small { color: var(--muted); font-weight: 400; }
.tutor-history-meta { margin: 4px 0 0; color: var(--muted); font-size: .72rem; }
.tutor-history-summary { margin: 7px 0 0; color: var(--ink-soft); font-size: .8rem; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.tutor-history-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; flex: none; max-width: 270px; }

.tutor-page-foot { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding-top: 14px; border-top: 1px dashed var(--line); color: var(--muted); font-size: .7rem; }

/* modals */
.tutor-overlay {
  position: fixed; inset: 0; z-index: 80; display: grid; place-items: center; padding: 20px;
  background: color-mix(in srgb, var(--ink) 30%, transparent); backdrop-filter: blur(4px);
}
.tutor-modal { width: min(100%, 620px); max-height: min(88vh, 820px); overflow-y: auto; padding: 20px 22px 18px; display: flex; flex-direction: column; gap: 14px; background: var(--surface-raised); box-shadow: var(--shadow); border-radius: 18px; }
.tutor-modal.is-picker { width: min(100%, 760px); }
.tutor-modal.is-confirm { width: min(100%, 460px); }
.tutor-modal.is-speech { width: min(100%, 620px); }
.tutor-speech-models { display: flex; flex-wrap: wrap; gap: 6px; }
.tutor-speech-model { display: inline-flex; align-items: center; gap: 6px; padding: 5px 9px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink-soft); font-size: .74rem; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; overflow-wrap: anywhere; }
.tutor-speech-model b { padding: 1px 5px; border-radius: 4px; background: var(--ink); color: var(--surface); font-family: inherit; font-size: .62rem; letter-spacing: .04em; }
.tutor-speech-source { display: flex; gap: 8px; align-items: flex-start; padding: 9px 11px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--ink-soft); font-size: .78rem; line-height: 1.55; }
.tutor-speech-source > svg { flex: none; margin-top: 2px; }
.tutor-speech-source.is-app { border-color: color-mix(in srgb, var(--marker) 60%, var(--line)); background: var(--marker-faint); }
.tutor-speech-steps { margin: 0; padding-left: 20px; display: grid; gap: 5px; color: var(--ink-soft); font-size: .8rem; line-height: 1.62; }
.tutor-speech-steps b { color: var(--ink); }
.tutor-form-success { margin: 0; padding: 8px 10px; border-radius: 8px; background: color-mix(in srgb, var(--marker) 30%, var(--surface)); color: var(--ink); font-size: .78rem; line-height: 1.5; overflow-wrap: anywhere; }
.tutor-modal-spacer { flex: 1; }
.tutor-modal-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.tutor-modal-head .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .62rem; }
.tutor-modal-head h2 { margin: 0; font-size: 1.35rem; line-height: 1.2; }
.tutor-icon-btn { display: inline-grid; place-items: center; width: 32px; height: 32px; border: 1px solid transparent; border-radius: 9px; background: transparent; color: var(--muted); }
.tutor-icon-btn:hover { border-color: var(--line); background: var(--surface); color: var(--ink); }

.tutor-picker-tools { display: flex; flex-direction: column; gap: 9px; }
.tutor-search { display: flex; align-items: center; gap: 8px; padding: 8px 11px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--muted); }
.tutor-search:focus-within { border-color: var(--ink); box-shadow: 0 0 0 3px var(--marker-faint); }
.tutor-search input { flex: 1; min-width: 0; border: 0; outline: none; background: transparent; color: var(--ink); font-size: .86rem; }
.tutor-picker-cats { display: flex; gap: 5px; flex-wrap: wrap; }
.tutor-picker-cats button { padding: 4px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink-soft); font-size: .74rem; font-weight: 600; }
.tutor-picker-cats button.active { border-color: var(--ink); background: var(--ink); color: var(--surface); }
.tutor-picker-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; align-content: start; }
.tutor-picker-grid .tutor-picker-empty { grid-column: 1 / -1; margin: 18px 0; text-align: center; color: var(--muted); font-size: .84rem; }
.tutor-pick-option {
  position: relative; display: flex; align-items: flex-start; gap: 10px; padding: 11px 12px;
  border: 1px solid var(--line); border-radius: 11px; background: var(--surface); text-align: left; color: var(--ink);
  transition: border-color .15s ease, box-shadow .15s ease, transform .15s ease;
}
.tutor-pick-option:hover { border-color: var(--line-strong); transform: translateY(-1px); }
.tutor-pick-option.active { border-color: var(--ink); box-shadow: 2px 2px 0 var(--marker); }
.tutor-pick-option.is-topic { padding-left: 13px; }
.tutor-pick-option-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.tutor-pick-option-main strong { display: block; font-size: .88rem; line-height: 1.3; }
.tutor-pick-option-main strong small { color: var(--muted); font-weight: 500; font-size: .72rem; margin-left: 4px; }
.tutor-pick-option-main em { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-style: normal; color: var(--muted); font-size: .74rem; line-height: 1.5; }
.tutor-pick-option-main > small { display: inline-flex; align-items: center; gap: 4px; color: var(--muted); font-size: .68rem; line-height: 1.45; }
.tutor-pick-option-cat { color: var(--ink-soft) !important; font-weight: 700; font-size: .64rem !important; letter-spacing: .04em; }
.tutor-pick-check { flex: none; color: var(--ink); background: var(--marker); border-radius: 50%; width: 22px; height: 22px; padding: 3px; }

.tutor-form { display: flex; flex-direction: column; gap: 12px; }
.tutor-form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px; }
.tutor-form-grid.is-two { gap: 8px; }
.tutor-field { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.tutor-field > span { display: flex; align-items: center; gap: 6px; color: var(--ink-soft); font-size: .74rem; font-weight: 600; }
.tutor-field > span b { color: var(--danger); }
.tutor-field output { margin-left: auto; color: var(--muted); font-weight: 500; font-variant-numeric: tabular-nums; }
.tutor-field input[type="text"], .tutor-field select, .tutor-field textarea {
  width: 100%; padding: 8px 10px; border: 1px solid var(--line); border-radius: 9px;
  background: var(--surface); color: var(--ink); font: inherit; font-size: .84rem; line-height: 1.5;
}
.tutor-field textarea { resize: vertical; min-height: 58px; }
.tutor-field input[type="text"]:focus, .tutor-field select:focus, .tutor-field textarea:focus { outline: none; border-color: var(--ink); box-shadow: 0 0 0 3px var(--marker-faint); }
.tutor-field input::placeholder, .tutor-field textarea::placeholder { color: var(--muted); opacity: .78; }
.tutor-range { width: 100%; accent-color: var(--ink); margin-top: 7px; }
.tutor-advanced { border-top: 1px dashed var(--line); padding-top: 9px; }
.tutor-advanced summary { cursor: pointer; color: var(--muted); font-size: .76rem; font-weight: 600; padding: 3px 0; }
.tutor-advanced .tutor-field { margin-top: 8px; }
.tutor-form-error { margin: 0; padding: 8px 10px; border-radius: 8px; background: var(--danger-soft); color: var(--danger); font-size: .78rem; line-height: 1.5; }
.tutor-modal-foot { display: flex; justify-content: flex-end; gap: 8px; padding-top: 4px; }
.tutor-confirm-text { margin: 0; color: var(--ink-soft); font-size: .86rem; line-height: 1.65; }
.button.is-danger { background: var(--danger); border-color: var(--danger); color: var(--danger-ink, #fff); }
.button.is-danger:hover:not(:disabled) { background: var(--danger-solid-hover, #912c22); }

@media (max-width: 980px) {
  .tutor-picks { grid-template-columns: 1fr; }
  .tutor-picks-x { display: none; }
}
@media (max-width: 640px) {
  .tutor-pick-card { min-height: 0; }
  .tutor-section-head > .tutor-section-sub { text-align: left; max-width: none; }
  .tutor-history-row { flex-wrap: wrap; }
  .tutor-history-actions { max-width: none; width: 100%; justify-content: flex-start; padding-left: 55px; }
  .tutor-picker-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .tutor-page { padding: 22px 13px 92px; gap: 16px; }
  .tutor-head-side { justify-content: flex-start; }
  .tutor-composer { padding: 18px 15px 15px; }
  .tutor-settings { gap: 12px; }
  .tutor-composer-foot { align-items: stretch; flex-direction: column; }
  .tutor-start-btn { justify-content: center; width: 100%; }
  .tutor-form-grid { grid-template-columns: 1fr; }
  .tutor-history-actions { padding-left: 0; }
  .tutor-overlay { padding: 10px; align-items: end; }
  .tutor-modal { max-height: 90vh; padding: 17px 15px 15px; }
  .tutor-filter-count { margin-left: 0; width: 100%; }
}
</style>

<style>
/* Cream disc, ink hairline border and a deeper ochre shadow so the disc and shadow read separately. */
html:root { --tutor-avatar-bg: #fbf5e8; --tutor-avatar-ink: #172033; --tutor-avatar-border: #172033; --tutor-avatar-shadow: #c9942e; }
html:root.dark { --tutor-avatar-bg: #f4efe2; --tutor-avatar-ink: #172033; --tutor-avatar-border: #172033; --tutor-avatar-shadow: #c9942e; }
/* Focus mode while a voice conversation is open: the global sidebar folds into an icon rail. */
@media (min-width: 981px) {
  html:root body.tutor-room-open #app .app-shell { grid-template-columns: 74px minmax(0, 1fr); }
  html:root body.tutor-room-open #app .sidebar { align-items: center; padding-left: 10px; padding-right: 10px; overflow: hidden; }
  html:root body.tutor-room-open #app .brand { justify-content: center; padding: 2px 0 20px; }
  html:root body.tutor-room-open #app .brand-copy,
  html:root body.tutor-room-open #app .desktop-nav a span,
  html:root body.tutor-room-open #app .desktop-nav a small,
  html:root body.tutor-room-open #app .sidebar-note,
  html:root body.tutor-room-open #app .theme-button,
  html:root body.tutor-room-open #app .mobile-more-toggle { display: none; }
  html:root body.tutor-room-open #app .desktop-nav { width: 100%; justify-items: center; gap: 6px; }
  html:root body.tutor-room-open #app .desktop-nav a { width: 46px; min-height: 44px; justify-content: center; padding: 0; }
  html:root body.tutor-room-open #app .desktop-nav a > svg { margin: 0; }
}
</style>
