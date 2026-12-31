import { get, post, put, del } from '../api'

export type TutorVoice = {
  id: string
  name: string
  label: string
  accent: string
  gender: string
  style: string
}

export type TutorRole = {
  id?: number
  slug?: string | null
  name: string
  identity: string
  persona: string
  voice_id: string
  speed: number
  tone_instruction: string
  opening_line: string
  boundaries: string
  extra_prompt: string
  is_preset?: boolean
}

export type TutorTopic = {
  id?: number
  slug?: string | null
  title: string
  category: string
  description: string
  learner_goal: string
  ai_stance: string
  difficulty: string
  key_phrases: string[]
  opening_question: string
  is_preset?: boolean
  sort_order?: number
}

export type TutorScene = {
  key: string
  label: string
  role_id: number
  topic_id: number
  role_name: string
  role_identity: string
  topic_title: string
  category: string
  difficulty: string
}

export type TutorTurn = {
  id?: number
  seq?: number
  role: 'user' | 'assistant'
  content: string
  raw_content?: string
  duration_ms?: number
  created_at?: string
}

export type TutorReport = {
  summary: string
  highlights: string[]
  improvements: string[]
  upgrades: Array<{ original: string; better: string; note: string }>
  phrases: string[]
  next_step: string
  source?: string
}

export type TutorStats = {
  turns?: number
  user_turns?: number
  assistant_turns?: number
  user_speech_ms?: number
  user_words?: number
  avg_words?: number
  wpm?: number
  fillers?: number
  duration_seconds?: number
}

export type TutorSession = {
  id: number
  mode?: 'scene' | 'free'
  role: TutorRole
  topic: TutorTopic
  difficulty: string
  correction_mode: string
  target_minutes: number
  status: 'active' | 'completed' | string
  report: TutorReport | null
  stats: TutorStats
  turns: TutorTurn[]
  started_at: string
  ended_at: string | null
  created_at: string
  updated_at: string
}

export type TutorSessionSummary = {
  id: number
  mode?: 'scene' | 'free'
  role_name: string
  role_identity: string
  topic_title: string
  category: string
  difficulty: string
  status: string
  turn_count: number
  summary: string
  stats: TutorStats
  started_at: string
  ended_at: string | null
  updated_at: string
}

export type TutorStatus = {
  speech_available: boolean
  speech_source?: 'app' | 'env' | 'none'
  ai_available: boolean
  ai_model: string
}

export type SpeechConfig = {
  configured: boolean
  source: 'app' | 'env' | 'none'
  provider: string
  tts_model: string
  asr_resource_id: string
  default_voice_id: string
}

export type TutorCorrectionMode = {
  value: string
  label: string
  description: string
}

export type TutorBootstrap = {
  roles: TutorRole[]
  topics: TutorTopic[]
  scenes: TutorScene[]
  sessions: TutorSessionSummary[]
  voices: TutorVoice[]
  difficulties: string[]
  categories: string[]
  correction_modes: TutorCorrectionMode[]
  target_minutes: number[]
  status: TutorStatus
}

export const EMPTY_ROLE_FORM = (): TutorRole => ({
  name: '',
  identity: '',
  persona: '',
  voice_id: 'multi_female_sarah_v3_uranus_bigtts',
  speed: 1,
  tone_instruction: '',
  opening_line: '',
  boundaries: '',
  extra_prompt: '',
})

export const EMPTY_TOPIC_FORM = (category = '日常口语', difficulty = 'B1'): TutorTopic => ({
  title: '',
  category,
  description: '',
  learner_goal: '',
  ai_stance: '',
  difficulty,
  key_phrases: [],
  opening_question: '',
})

const SENTENCE_TAG_PATTERN =
  /\[(?:happy|excited|surprised|whispering|sighs|laughs|sad|angry|nervous|fearful|panicked|disgusted|desperate|frustrated|sarcastic|stammering|shouting|muttering|tired|crying|trembling|chuckles|giggles|sobs|scoffs|inhales deeply|gasps|exhales sharply|pants|wheezing|clears throat|coughs|groans|sniffs|sneezes|yawns)\]/gi

export function stripTutorTags(text: string): string {
  return String(text || '')
    .replace(SENTENCE_TAG_PATTERN, '')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\s+([,.!?;:])/g, '$1')
    .trim()
}

// While a reply is still streaming, hide a trailing, not-yet-closed tag like "[clears".
const LIVE_TAG_FRAGMENT = /\[[^\[\]\n]{0,30}$/

export function stripTutorTagsLive(text: string): string {
  return stripTutorTags(String(text || '').replace(LIVE_TAG_FRAGMENT, ''))
}

export function monogram(name: string): string {
  const words = String(name || '').trim().split(/\s+/).filter(Boolean)
  if (!words.length) return '?'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[0][0] + words[words.length - 1][0]).toUpperCase()
}

export function voiceLabel(voices: TutorVoice[], voiceId: string): string {
  const voice = voices.find(item => item.id === voiceId)
  return voice ? voice.label : '默认音色'
}

export function voiceName(voices: TutorVoice[], voiceId: string): string {
  const voice = voices.find(item => item.id === voiceId)
  return voice ? voice.name : 'Sarah'
}

export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  const minutes = Math.floor(total / 60)
  const rest = total % 60
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
}

export function formatMinutes(seconds: number): string {
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  const rest = total % 60
  return rest ? `${minutes} 分 ${rest} 秒` : `${minutes} 分钟`
}

export function parseServerTime(value?: string | null): Date | null {
  if (!value) return null
  const normalized = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(value)
    ? `${value.replace(' ', 'T')}Z`
    : value
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatSessionDate(value?: string | null): string {
  const date = parseServerTime(value)
  if (!date) return ''
  const month = date.getMonth() + 1
  const day = date.getDate()
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${month} 月 ${day} 日 ${hours}:${minutes}`
}

export function difficultyLabel(value: string): string {
  return value || 'B1'
}

export function roleFromPreset(role: TutorRole): TutorRole {
  return {
    name: '',
    identity: role.identity || '',
    persona: role.persona || '',
    voice_id: role.voice_id,
    speed: role.speed,
    tone_instruction: role.tone_instruction || '',
    opening_line: role.opening_line || '',
    boundaries: role.boundaries || '',
    extra_prompt: role.extra_prompt || '',
  }
}

export function topicFromPreset(topic: TutorTopic): TutorTopic {
  return {
    title: '',
    category: topic.category || '日常口语',
    description: topic.description || '',
    learner_goal: topic.learner_goal || '',
    ai_stance: topic.ai_stance || '',
    difficulty: topic.difficulty || 'B1',
    key_phrases: [...(topic.key_phrases || [])],
    opening_question: topic.opening_question || '',
  }
}

export const speechApi = {
  config: () => get<SpeechConfig>('/speech/config'),
  save: (apiKey: string) => put<SpeechConfig>('/speech/config', { api_key: apiKey }),
  clear: () => del<SpeechConfig>('/speech/config'),
  test: () => post<{ ok: boolean; message: string; config?: SpeechConfig }>('/speech/config/test'),
}

export const tutorApi = {
  bootstrap: () => get<TutorBootstrap>('/tutor/bootstrap'),
  createRole: (role: TutorRole) => post<TutorRole>('/tutor/roles', role),
  updateRole: (id: number, role: TutorRole) => put<TutorRole>(`/tutor/roles/${id}`, role),
  deleteRole: (id: number) => del<{ ok: boolean }>(`/tutor/roles/${id}`),
  createTopic: (topic: TutorTopic) => post<TutorTopic>('/tutor/topics', topic),
  updateTopic: (id: number, topic: TutorTopic) => put<TutorTopic>(`/tutor/topics/${id}`, topic),
  deleteTopic: (id: number) => del<{ ok: boolean }>(`/tutor/topics/${id}`),
  createSession: (payload: {
    role_id: number
    mode?: 'scene' | 'free'
    topic_id?: number
    difficulty?: string
    correction_mode?: string
    target_minutes?: number
  }) => post<TutorSession>('/tutor/sessions', payload),
  getSession: (id: number) => get<TutorSession>(`/tutor/sessions/${id}`),
  finishSession: (id: number) => post<TutorSession>(`/tutor/sessions/${id}/finish`),
  repeatSession: (id: number) => post<TutorSession>(`/tutor/sessions/${id}/repeat`),
  hint: (id: number) => post<{ hint: string; translation: string; source: string }>(`/tutor/sessions/${id}/hint`),
  deleteSession: (id: number) => del<{ ok: boolean }>(`/tutor/sessions/${id}`),
}
