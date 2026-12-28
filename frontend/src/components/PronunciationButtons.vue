<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { LoaderCircle, Volume2 } from 'lucide-vue-next'
import { loadSpeechStatus, speak, speech, stop, voiceStatus, type SpeechAccent } from '../services/pronunciation'
import { useUiLanguage } from '../services/uiLanguage'
const { t } = useUiLanguage()

const props = defineProps<{
  text: string
  ownerId: string
  disabled?: boolean
}>()

const accents = computed(() => voiceStatus.accents)
const active = computed(() => speech.ownerId === props.ownerId
  && (speech.state === 'loading' || speech.state === 'playing'))
const error = computed(() => speech.ownerId === props.ownerId && speech.state === 'error' ? speech.error : '')
const unavailable = computed(() => (voiceStatus.loaded && !voiceStatus.available) || (!voiceStatus.loaded && Boolean(voiceStatus.error)))

function accentLabel(accent: SpeechAccent) {
  return accent === 'us' ? t('US', '美音') : t('UK', '英音')
}

function buttonLabel(accent: SpeechAccent) {
  if (active.value && speech.accent === accent) {
    return t(`Stop ${accentLabel(accent)} pronunciation: ${props.text}`, `停止${accentLabel(accent)}发音：${props.text}`)
  }
  return t(`${accentLabel(accent)} pronunciation: ${props.text}`, `${accentLabel(accent)}发音：${props.text}`)
}

function toggle(accent: SpeechAccent) {
  if (props.disabled || !props.text.trim()) return
  if (active.value && speech.accent === accent) {
    void stop(props.ownerId)
    return
  }
  void speak(props.text, accent, props.ownerId)
}

watch(() => [props.text, props.ownerId], (_value, previous) => { if (previous) void stop(previous[1]!) })
watch(() => props.disabled, disabled => { if (disabled) void stop(props.ownerId) })
onMounted(() => { void loadSpeechStatus() })
onBeforeUnmount(() => { void stop(props.ownerId) })
</script>

<template>
  <span class="pronunciation" role="group" :aria-label="t(`Pronunciation of ${text}`, `${text}的发音`)">
    <button
      v-for="accent in accents"
      :key="accent"
      type="button"
      class="voice-button"
      :class="{ speaking: active && speech.accent === accent }"
      :disabled="disabled || !text.trim()"
      :aria-label="buttonLabel(accent)"
      :title="active && speech.accent === accent ? t('Stop pronunciation', '停止发音') : t('Play pronunciation', '播放发音')"
      :aria-pressed="active && speech.accent === accent"
      @click.stop.prevent="toggle(accent)"
    >
      <LoaderCircle v-if="active && speech.accent === accent && speech.state === 'loading'" :size="14" class="spin" />
      <span v-else-if="active && speech.accent === accent" class="voice-stop" aria-hidden="true"></span>
      <Volume2 v-else :size="14" />
      <span>{{ accentLabel(accent) }}</span>
    </button>
    <span v-if="unavailable" class="voice-unavailable">{{ t('Pronunciation is unavailable', '发音不可用') }}</span>
    <span v-if="error" class="voice-error" role="alert">{{ error }}</span>
  </span>
</template>

<style scoped>
.pronunciation {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.voice-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-width: 0;
  min-height: 28px;
  padding: 3px 8px;
  border: 1px solid var(--line);
  border-radius: 5px;
  background: transparent;
  color: var(--muted);
  font: 560 0.7rem/1.2 inherit;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color .15s ease, border-color .15s ease, color .15s ease;
}
.voice-button > svg { width: 14px; height: 14px; flex: none; }
.voice-button:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--primary) 36%, var(--line));
  background: var(--primary-faint);
  color: var(--primary);
}
.voice-button.speaking,
.voice-button.speaking:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--primary) 24%, var(--line));
  background: var(--primary-soft);
  color: var(--ink);
}
/* Solid stop glyph while speaking; a small blue square matches the primary
   accent without turning the control into a loud solid-blue pill. */
.voice-stop {
  flex: none;
  width: 9px;
  height: 9px;
  border-radius: 1.5px;
  background: currentColor;
}
.voice-button.speaking .voice-stop { background: var(--primary); }
.voice-button:disabled {
  opacity: .45;
  cursor: default;
}
.voice-button:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
.voice-unavailable,
.voice-error {
  color: var(--muted);
  font-size: 0.72rem;
  white-space: normal;
}
.voice-error {
  color: var(--danger, #b54708);
}
.spin { animation: voice-spin 1s linear infinite; }
@keyframes voice-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) {
  .spin { animation: none; }
}
</style>
