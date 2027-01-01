import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { apiErrorText } from '../services/apiErrorText'
import { getTutorAudio, primeTutorAudio } from '../services/tutorAudio'
import {
  formatClock,
  formatMinutes,
  monogram,
  stripTutorTagsLive,
  tutorApi,
  voiceLabel,
  type TutorSession,
  type TutorTurn,
  type TutorVoice,
} from '../services/tutor'
import { useUiLanguage } from '../services/uiLanguage'

export type TutorRoomEmit = {
  (event: 'exit'): void
  (event: 'finished', session: TutorSession): void
}

export type TutorRoomProps = {
  session: TutorSession
  voices: TutorVoice[]
  audioOnly?: boolean
}

export function useTutorRoomSession(props: TutorRoomProps, emit: TutorRoomEmit) {
  const { t } = useUiLanguage()

  type Phase = 'idle' | 'listening' | 'thinking' | 'speaking'

  const turns = ref<TutorTurn[]>([...(props.session.turns || [])])
  const phase = ref<Phase>('idle')
  const asrPartial = ref('')
  const rawAssistant = ref('')
  const errorMessage = ref('')
  const notice = ref('')
  const warningMessage = ref('')
  const blocked = ref(false)
  const disconnected = ref(false)
  const finishing = ref(false)
  const hint = ref<{ hint: string; translation: string } | null>(null)
  const hintLoading = ref(false)
  const briefOpen = ref(!props.audioOnly && (typeof window === 'undefined' ? true : window.innerWidth >= 1120))
  // Audio-only mode is chosen outside the room and stays fixed for the whole session.
  const audioOnly = computed(() => Boolean(props.audioOnly))
  const transcriptEl = ref<HTMLElement | null>(null)
  const elapsedSeconds = ref(0)

  const audioOnlyText = computed(() => {
    if (phase.value === 'listening') return t('Listening — text is hidden', '正在听 · 文本已隐藏')
    if (phase.value === 'speaking') return t('Listen closely — text is hidden', '专心听 · 文本已隐藏')
    return t('Audio-only mode — text is hidden', '盲听模式 · 文本已隐藏')
  })

  const role = computed(() => props.session.role)
  const topic = computed(() => props.session.topic)
  const topicTitle = computed(() => topic.value.title || t('Free talk', '自由闲聊'))
  const topicMeta = computed(() => [topic.value.category, `CEFR ${props.session.difficulty}`].filter(Boolean).join(' · '))
  const stageSubtitle = computed(() => [
    role.value.identity || t('Conversation partner', '对话伙伴'),
    voiceLabel(props.voices, role.value.voice_id),
    topicTitle.value,
    `CEFR ${props.session.difficulty}`,
  ].filter(Boolean).join(' · '))
  const roleName = computed(() => role.value.name || 'Tutor')
  const monogramText = computed(() => monogram(roleName.value))
  const liveAssistant = computed(() => stripTutorTagsLive(rawAssistant.value))
  const userTurnsCount = computed(() => turns.value.filter(turn => turn.role === 'user').length)
  const lastAssistantTurn = computed(() => [...turns.value].reverse().find(turn => turn.role === 'assistant'))

  const stageLine = computed(() => {
    if (phase.value === 'listening') return asrPartial.value || t('Listening…', '正在听你说…')
    if (phase.value === 'thinking') return ''
    if (liveAssistant.value) return liveAssistant.value
    if (phase.value === 'speaking') return lastAssistantTurn.value?.content || ''
    const latest = lastAssistantTurn.value
    if (latest) return latest.content
    return role.value.opening_line || topic.value.opening_question || t('Hold the button below and say hello.', '按住下方按钮，先说一句 hello 吧。')
  })

  const stageSpeaker = computed(() => {
    if (phase.value === 'listening') return t('YOU', '你')
    if (phase.value === 'idle' && lastAssistantTurn.value) return roleName.value.toUpperCase()
    return roleName.value.toUpperCase()
  })

  const stageState = computed(() => {
    if (phase.value === 'listening') return t('Listening', '正在听')
    if (phase.value === 'thinking') return t('Thinking', '组织回应')
    if (phase.value === 'speaking') return t('Speaking', '正在说')
    return t('Ready', '准备好')
  })

  const primaryHint = computed(() => {
    if (phase.value === 'listening') return t('Release to send', '松开结束')
    if (phase.value === 'thinking') return t('Thinking…', '正在思考…')
    if (phase.value === 'speaking') return t('Click the square to interrupt', '点方块打断')
    return t('Hold to talk · Space works too', '按住说话 · 也可按住空格')
  })

  const elapsedLabel = computed(() => formatClock(elapsedSeconds.value))
  const targetLabel = computed(() => t(`${props.session.target_minutes} min target`, `目标 ${props.session.target_minutes} 分钟`))
  const canReplay = computed(() => phase.value === 'idle' && Boolean(lastAssistantTurn.value) && !finishing.value)
  const canHint = computed(() => !finishing.value && !hintLoading.value && phase.value !== 'listening' && phase.value !== 'thinking')
  const canEnd = computed(() => !finishing.value && phase.value !== 'listening')

  let ws: WebSocket | null = null
  let closingByUs = false
  let unmounted = false
  let audioStarted = false
  let wantCapture = false
  let recording = false
  let noticeTimer: number | null = null
  let timerId: number | null = null
  let playbackTimerId: number | null = null

  let audioCtx: AudioContext | null = null
  let playbackGain: GainNode | null = null
  let activeSources = new Set<AudioBufferSourceNode>()
  let nextPlayTime = 0
  let playbackEndsAt = 0
  let streamDone = false

  let mediaStream: MediaStream | null = null
  let captureSource: MediaStreamAudioSourceNode | null = null
  let captureProcessor: ScriptProcessorNode | null = null
  let captureGainNode: GainNode | null = null
  let captureRate = 48000
  let captureSamples: number[] = []
  let captureBase = 0
  let captureSent = 0

  function send(payload: Record<string, unknown>) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload))
    }
  }

  function showNotice(text: string) {
    notice.value = text
    if (noticeTimer !== null) window.clearTimeout(noticeTimer)
    noticeTimer = window.setTimeout(() => {
      notice.value = ''
      noticeTimer = null
    }, 4500)
  }

  async function scrollTranscript() {
    await nextTick()
    const el = transcriptEl.value
    if (el) el.scrollTop = el.scrollHeight
  }

  function ensurePlaybackGain(ctx: AudioContext) {
    if (!playbackGain || playbackGain.context !== ctx) {
      playbackGain = ctx.createGain()
      playbackGain.gain.value = 1
      playbackGain.connect(ctx.destination)
    }
  }

  function stopPlayback() {
    for (const source of activeSources) {
      try { source.stop() } catch { /* already ended */ }
    }
    activeSources = new Set()
    nextPlayTime = 0
    playbackEndsAt = 0
  }

  function enqueuePcm(data: ArrayBuffer) {
    const ctx = getTutorAudio()
    if (!ctx) return
    ensurePlaybackGain(ctx)
    if (ctx.state === 'suspended') void ctx.resume().catch(() => undefined)
    const int16 = new Int16Array(data)
    if (!int16.length) return
    const floats = new Float32Array(int16.length)
    for (let i = 0; i < int16.length; i += 1) floats[i] = int16[i] / 32768
    const buffer = ctx.createBuffer(1, floats.length, 24000)
    buffer.getChannelData(0).set(floats)
    const source = ctx.createBufferSource()
    source.buffer = buffer
    if (playbackGain) source.connect(playbackGain)
    const now = ctx.currentTime
    const startAt = Math.max(now + 0.035, nextPlayTime || 0)
    source.start(startAt)
    nextPlayTime = startAt + buffer.duration
    playbackEndsAt = nextPlayTime
    activeSources.add(source)
    source.onended = () => { activeSources.delete(source) }
  }

  function handleAudioProcess(event: AudioProcessingEvent) {
    if (!recording || !ws || ws.readyState !== WebSocket.OPEN) return
    const input = event.inputBuffer.getChannelData(0)
    for (let i = 0; i < input.length; i += 1) captureSamples.push(input[i])
    const ratio = captureRate / 16000
    // captureBase is an absolute index in source-rate samples; captureSent counts 16 kHz samples.
    while (captureSamples.length > 1) {
      const available = Math.floor((captureBase + captureSamples.length) / ratio)
      if (available - captureSent < 3200) break
      const count = 3200 // 200 ms of 16 kHz mono PCM
      const pcm = new Int16Array(count)
      for (let i = 0; i < count; i += 1) {
        const absolute = (captureSent + i) * ratio
        const local = absolute - captureBase
        const index = Math.floor(local)
        const frac = local - index
        const a = captureSamples[index] ?? 0
        const b = captureSamples[index + 1] ?? a
        let value = a + (b - a) * frac
        value = Math.max(-1, Math.min(1, value))
        pcm[i] = value < 0 ? Math.round(value * 32768) : Math.round(value * 32767)
      }
      captureSent += count
      try { ws.send(pcm.buffer) } catch { /* socket may be closing */ }
      const keepFrom = Math.floor(captureSent * ratio) - 2
      const dropCount = keepFrom - captureBase
      if (dropCount > 512 && dropCount < captureSamples.length) {
        captureSamples.splice(0, dropCount)
        captureBase += dropCount
      }
    }
  }

  function cleanupCapture() {
    recording = false
    wantCapture = false
    if (captureProcessor) {
      captureProcessor.onaudioprocess = null
      try { captureProcessor.disconnect() } catch { /* noop */ }
      captureProcessor = null
    }
    if (captureSource) {
      try { captureSource.disconnect() } catch { /* noop */ }
      captureSource = null
    }
    if (captureGainNode) {
      try { captureGainNode.disconnect() } catch { /* noop */ }
      captureGainNode = null
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop())
      mediaStream = null
    }
    captureSamples = []
    captureBase = 0
    captureSent = 0
  }

  function resetLiveAssistant() {
    rawAssistant.value = ''
  }

  async function startTalk() {
    if (phase.value !== 'idle' || finishing.value || blocked.value) return
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      errorMessage.value = t('Voice is not connected. Reconnect and try again.', '语音尚未连接，请点“重新连接”后再试。')
      disconnected.value = true
      return
    }
    const ctx = primeTutorAudio()
    if (!ctx) {
      errorMessage.value = t('This browser does not support audio playback.', '当前浏览器不支持音频播放。')
      return
    }
    ensurePlaybackGain(ctx)
    if (ctx.state === 'suspended') {
      try { await ctx.resume() } catch { /* becomes ready on the next gesture */ }
    }
    stopPlayback()
    streamDone = true
    errorMessage.value = ''
    notice.value = ''
    warningMessage.value = ''
    hint.value = null
    asrPartial.value = ''
    resetLiveAssistant()
    captureBase = 0
    captureSent = 0
    captureSamples = []
    audioStarted = false
    wantCapture = true
    phase.value = 'listening'

    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
    } catch {
      if (phase.value === 'listening') phase.value = 'idle'
      wantCapture = false
      errorMessage.value = t('Microphone unavailable. Check the system permission and input device, then try again.', '无法使用麦克风：请检查系统权限或麦克风设备后重试。')
      return
    }
    if (!wantCapture || phase.value !== 'listening' || !ws || ws.readyState !== WebSocket.OPEN) {
      stream.getTracks().forEach(track => track.stop())
      return
    }
    mediaStream = stream
    captureRate = ctx.sampleRate || 48000
    captureSamples = []
    captureBase = 0
    captureSent = 0
    recording = true
    captureSource = ctx.createMediaStreamSource(stream)
    captureProcessor = ctx.createScriptProcessor(2048, 1, 1)
    captureProcessor.onaudioprocess = handleAudioProcess
    captureGainNode = ctx.createGain()
    captureGainNode.gain.value = 0
    captureSource.connect(captureProcessor)
    captureProcessor.connect(captureGainNode)
    captureGainNode.connect(ctx.destination)
    send({ type: 'audio_start' })
    audioStarted = true
  }

  function stopTalk() {
    if (phase.value !== 'listening') return
    const started = audioStarted
    audioStarted = false
    cleanupCapture()
    if (started && ws && ws.readyState === WebSocket.OPEN) {
      send({ type: 'audio_end' })
      phase.value = 'thinking'
    } else {
      asrPartial.value = ''
      phase.value = 'idle'
    }
  }

  function interruptSpeaking() {
    if (phase.value !== 'speaking') return
    stopPlayback()
    resetLiveAssistant()
    streamDone = true
    phase.value = 'idle'
    send({ type: 'interrupt' })
  }

  function onPrimaryDown(event: PointerEvent) {
    if (phase.value === 'speaking') return
    if (phase.value !== 'idle') return
    event.preventDefault()
    try { (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId) } catch { /* noop */ }
    void startTalk()
  }

  function onPrimaryUp(event: PointerEvent) {
    if (phase.value !== 'listening') return
    event.preventDefault()
    try { (event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId) } catch { /* noop */ }
    stopTalk()
  }

  function onPrimaryClick() {
    if (phase.value === 'speaking') interruptSpeaking()
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.code !== 'Space' || event.repeat) return
    const target = event.target as HTMLElement | null
    if (target && ['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON', 'A'].includes(target.tagName) && !target.hasAttribute('data-tutor-talk')) {
      // Ignore Space while typing or while another control has focus.
      return
    }
    if (phase.value === 'speaking') {
      event.preventDefault()
      interruptSpeaking()
      return
    }
    if (phase.value !== 'idle') return
    event.preventDefault()
    void startTalk()
  }

  function onKeyUp(event: KeyboardEvent) {
    if (event.code !== 'Space') return
    if (phase.value === 'listening') {
      event.preventDefault()
      stopTalk()
    }
  }

  async function replayLast() {
    if (!canReplay.value) return
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      errorMessage.value = t('Voice is not connected. Reconnect and try again.', '语音尚未连接，请点“重新连接”后再试。')
      return
    }
    stopPlayback()
    streamDone = false
    resetLiveAssistant()
    send({ type: 'replay_last' })
  }

  async function requestHint() {
    if (!canHint.value) return
    hintLoading.value = true
    try {
      hint.value = await tutorApi.hint(props.session.id)
      if (window.innerWidth < 1120) briefOpen.value = true
    } catch (cause) {
      errorMessage.value = apiErrorText(cause)
    } finally {
      hintLoading.value = false
    }
  }

  function handleSocketPayload(payload: Record<string, any>) {
    switch (payload.type) {
      case 'ready':
        disconnected.value = false
        break
      case 'listening':
        if (phase.value === 'idle') phase.value = 'listening'
        break
      case 'asr_partial':
        asrPartial.value = String(payload.text || '')
        break
      case 'asr_final': {
        const turn = payload.turn || { role: 'user', content: payload.text, duration_ms: payload.duration_ms }
        turns.value.push({ role: 'user', content: String(turn.content || ''), duration_ms: turn.duration_ms || 0 })
        asrPartial.value = ''
        phase.value = 'thinking'
        void scrollTranscript()
        break
      }
      case 'asr_empty':
        asrPartial.value = ''
        if (phase.value === 'listening' || phase.value === 'thinking') phase.value = 'idle'
        showNotice(t('Nothing was recognized. Move a little closer to the microphone and try again.', '没有识别到清晰的内容，靠近麦克风再试一次。'))
        break
      case 'assistant_start':
        phase.value = 'speaking'
        streamDone = false
        resetLiveAssistant()
        hint.value = null
        errorMessage.value = ''
        break
      case 'assistant_delta':
        rawAssistant.value += String(payload.text || '')
        void scrollTranscript()
        break
      case 'assistant_done': {
        const turn = payload.turn || { role: 'assistant', content: payload.text, raw_content: payload.raw_text }
        turns.value.push({
          role: 'assistant',
          content: String(turn.content || payload.text || ''),
          raw_content: String(turn.raw_content || payload.raw_text || ''),
          duration_ms: Number(turn.duration_ms) || 0,
        })
        resetLiveAssistant()
        streamDone = true
        if (phase.value !== 'speaking') phase.value = 'speaking'
        void scrollTranscript()
        break
      }
      case 'assistant_cancelled':
        stopPlayback()
        resetLiveAssistant()
        streamDone = true
        phase.value = 'idle'
        break
      case 'assistant_failed':
        stopPlayback()
        resetLiveAssistant()
        streamDone = true
        if (phase.value !== 'listening') phase.value = 'idle'
        errorMessage.value = String(payload.message || t('The reply failed. Please try again.', '回复失败，请再试一次。'))
        break
      case 'replay_start':
        phase.value = 'speaking'
        streamDone = false
        resetLiveAssistant()
        break
      case 'replay_done':
        if (payload.cancelled) {
          stopPlayback()
          streamDone = true
          phase.value = 'idle'
        } else {
          streamDone = true
          if (phase.value !== 'speaking') phase.value = 'speaking'
        }
        break
      case 'opening_skipped':
        if (phase.value === 'idle') phase.value = 'idle'
        break
      case 'warning':
        warningMessage.value = String(payload.message || '')
        break
      case 'error': {
        errorMessage.value = String(payload.message || t('Voice service error.', '语音服务出错。'))
        if (payload.scope === 'config' || payload.scope === 'session') blocked.value = true
        if (phase.value === 'listening') {
          wantCapture = false
          cleanupCapture()
          phase.value = 'idle'
        } else if (phase.value === 'thinking') {
          phase.value = 'idle'
        }
        break
      }
      default:
        break
    }
  }

  function handleSocketMessage(event: MessageEvent) {
    if (event.data instanceof ArrayBuffer) {
      enqueuePcm(event.data)
      return
    }
    if (typeof event.data !== 'string') return
    try {
      const payload = JSON.parse(event.data)
      if (payload && typeof payload === 'object') handleSocketPayload(payload)
    } catch { /* ignore malformed frames */ }
  }

  function closeSocket() {
    closingByUs = true
    if (ws) {
      try { ws.close() } catch { /* noop */ }
      ws = null
    }
  }

  function connectSocket() {
    if (unmounted) return
    closeSocket()
    closingByUs = false
    disconnected.value = false
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(`${protocol}//${window.location.host}/api/tutor/sessions/${props.session.id}/live`)
    ws = socket
    socket.binaryType = 'arraybuffer'
    socket.onopen = () => {
      disconnected.value = false
      if (!turns.value.length) send({ type: 'opening' })
    }
    socket.onmessage = handleSocketMessage
    socket.onerror = () => {
      if (!closingByUs && !unmounted) {
        disconnected.value = true
        errorMessage.value = t('Voice connection failed. Check that the local backend is running, then reconnect.', '语音连接失败：请确认后端已启动后重新连接。')
      }
    }
    socket.onclose = () => {
      if (ws === socket) ws = null
      if (closingByUs || unmounted) return
      disconnected.value = true
      if (!errorMessage.value) errorMessage.value = t('Voice connection closed. Reconnect to continue.', '语音连接已断开，重新连接后可继续。')
      if (phase.value === 'listening' || phase.value === 'thinking' || phase.value === 'speaking') {
        stopPlayback()
        streamDone = true
        audioStarted = false
        cleanupCapture()
        phase.value = 'idle'
      }
    }
  }

  function reconnect() {
    errorMessage.value = ''
    connectSocket()
  }

  async function finishConversation() {
    if (finishing.value) return
    if (!turns.value.length) {
      // No real conversation yet: leave quietly and discard the empty session.
      finishing.value = true
      try { await tutorApi.deleteSession(props.session.id) } catch { /* best effort */ }
      emit('exit')
      return
    }
    finishing.value = true
    stopPlayback()
    cleanupCapture()
    send({ type: 'interrupt' })
    phase.value = 'idle'
    try {
      const result = await tutorApi.finishSession(props.session.id)
      emit('finished', result)
    } catch (cause) {
      errorMessage.value = apiErrorText(cause)
      finishing.value = false
    }
  }

  function exitRoom() {
    emit('exit')
  }

  function onBeforeUnload() {
    closeSocket()
  }

  onMounted(() => {
    document.body.classList.add('tutor-room-open')
    audioCtx = getTutorAudio()
    if (audioCtx) ensurePlaybackGain(audioCtx)
    timerId = window.setInterval(() => { elapsedSeconds.value += 1 }, 1000)
    playbackTimerId = window.setInterval(() => {
      if (phase.value === 'speaking' && streamDone) {
        const done = !audioCtx || activeSources.size === 0 || audioCtx.currentTime >= playbackEndsAt - 0.03
        if (done) {
          phase.value = 'idle'
          streamDone = false
        }
      }
    }, 80)
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('keyup', onKeyUp)
    window.addEventListener('beforeunload', onBeforeUnload)
    connectSocket()
  })

  onBeforeUnmount(() => {
    unmounted = true
    document.body.classList.remove('tutor-room-open')
    if (timerId !== null) window.clearInterval(timerId)
    if (playbackTimerId !== null) window.clearInterval(playbackTimerId)
    if (noticeTimer !== null) window.clearTimeout(noticeTimer)
    window.removeEventListener('keydown', onKeyDown)
    window.removeEventListener('keyup', onKeyUp)
    window.removeEventListener('beforeunload', onBeforeUnload)
    wantCapture = false
    cleanupCapture()
    stopPlayback()
    closeSocket()
    if (playbackGain) {
      try { playbackGain.disconnect() } catch { /* noop */ }
      playbackGain = null
    }
  })

  watch([turns, asrPartial, rawAssistant, phase], () => { void scrollTranscript() }, { deep: true })
  return {
    turns, phase, asrPartial, rawAssistant, errorMessage, notice, warningMessage, blocked, disconnected,
    finishing, hint, hintLoading, briefOpen, audioOnly, transcriptEl, elapsedSeconds, audioOnlyText,
    role, topic, topicTitle, topicMeta, stageSubtitle, roleName, monogramText, liveAssistant,
    userTurnsCount, lastAssistantTurn, stageLine, stageSpeaker, stageState, primaryHint, elapsedLabel,
    targetLabel, canReplay, canHint, canEnd, onPrimaryDown, onPrimaryUp, onPrimaryClick, replayLast,
    requestHint, finishConversation, exitRoom, reconnect,
  }
}
