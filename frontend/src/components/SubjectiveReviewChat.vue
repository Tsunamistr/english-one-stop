<script setup lang="ts">
import { Bot, LoaderCircle, Send, Sparkles } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { get, post } from '../api'
import OptionSheet from './OptionSheet.vue'
import { apiErrorText } from '../services/apiErrorText'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()

const props = withDefaults(defineProps<{ attemptId: number; disabled?: boolean }>(), { disabled: false })
const emit = defineEmits<{ replied: [] }>()

const QUICK_PROMPTS = computed(() => [
  t('Revise my answer sentence by sentence', '逐句帮我修改'),
  t('Where did I mainly lose points?', '我主要丢分在哪里？'),
  t('Give me a more advanced alternative expression', '给我一个更高级的替换表达'),
  t('Help me rewrite a better opening', '帮我重写一个更好的开头'),
])

type ChatMessage = { role: 'user' | 'assistant'; content: string }
const messages = ref<ChatMessage[]>([])
const loading = ref(true)
const sending = ref(false)
const error = ref('')
const input = ref('')
const messagesEl = ref<HTMLElement | null>(null)
const modelKey = ref('')
const models = ref<any[]>([])

const modelOptions = computed(() =>
  models.value.map(model => ({
    value: JSON.stringify([model.profile_id, model.model_id]),
    label: `${model.display_name || model.model_id}${model.is_default ? t(' (default)', '（默认）') : ''}${model.profile_name ? ' · ' + model.profile_name : ''}`,
  })),
)

function parseModelKey(value: string): { profile_id: number; model_id: string } | null {
  try {
    const parsed = JSON.parse(value)
    if (Array.isArray(parsed) && parsed.length === 2) return { profile_id: Number(parsed[0]), model_id: String(parsed[1]) }
  } catch { /* ignore */ }
  return null
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
  })
}

async function loadChat() {
  loading.value = true
  error.value = ''
  messages.value = []
  try {
    const history: any = await get(`/subjective/attempts/${props.attemptId}/chat`)
    messages.value = (history.messages || []).map((item: any) => ({ role: item.role, content: item.content }))
    scrollToBottom()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    loading.value = false
  }
}

async function send(textOverride?: string) {
  if (sending.value || props.disabled) return
  const content = (textOverride ?? input.value).trim()
  if (!content) return
  const selected = parseModelKey(modelKey.value)
  sending.value = true
  error.value = ''
  try {
    const result: any = await post(`/subjective/attempts/${props.attemptId}/chat`, {
      message: content,
      profile_id: selected?.profile_id ?? null,
      model_id: selected?.model_id ?? null,
    })
    messages.value.push({ role: 'user', content })
    messages.value.push({ role: 'assistant', content: result.message?.content || '' })
    if (textOverride === undefined) input.value = ''
    scrollToBottom()
    emit('replied')
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    sending.value = false
  }
}

function sendQuick(prompt: string) {
  void send(prompt)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void send()
  }
}

async function loadModels() {
  try {
    const result: any = await get('/ai/selector-models')
    models.value = result.models || []
    const preferred = models.value.find(model => model.is_default) || models.value[0]
    modelKey.value = preferred ? JSON.stringify([preferred.profile_id, preferred.model_id]) : ''
  } catch {
    models.value = []
    modelKey.value = ''
  }
}

onMounted(async () => {
  await Promise.all([loadModels(), loadChat()])
  scrollToBottom()
})

watch(() => props.attemptId, async () => {
  await loadChat()
})
</script>

<template>
  <section class="review-chat card" :aria-label="t('AI review chat', 'AI 复盘对话')">
    <header class="review-chat-head">
      <span class="review-chat-icon" aria-hidden="true"><Bot :size="20" /></span>
      <div>
        <h2>{{ t('Continue reviewing with AI', '和 AI 继续复盘') }}</h2>
        <p>{{ t('It can see this question, your answer, this grading report and the reference answer. Ask follow-up questions about specific changes.', '它能看到这道题、你的原文、这次评分和参考答案，可以继续追问具体改法。') }}</p>
      </div>
    </header>

    <div ref="messagesEl" class="review-chat-messages" aria-live="polite">
      <p v-if="loading" class="review-chat-state">{{ t('Loading conversation…', '正在读取对话…') }}</p>
      <div v-else-if="!messages.length" class="review-chat-empty">
        <p>{{ t('Try one of these follow-ups, or type your own question:', '试试从这些追问开始，或者直接输入你想问的问题：') }}</p>
        <div class="review-chat-quicks">
          <button
            v-for="prompt in QUICK_PROMPTS"
            :key="prompt"
            type="button"
            class="review-chat-quick"
            :disabled="sending || disabled || !modelOptions.length"
            @click="sendQuick(prompt)"
          ><Sparkles :size="13" />{{ prompt }}</button>
        </div>
      </div>
      <article
        v-for="(message, index) in messages"
        :key="index"
        class="review-chat-msg"
        :class="message.role"
      >
        <div class="review-chat-bubble">{{ message.content }}</div>
      </article>
      <article v-if="sending" class="review-chat-msg assistant">
        <div class="review-chat-bubble review-chat-thinking"><LoaderCircle :size="15" class="spinning" />{{ t('Thinking…', '正在思考…') }}</div>
      </article>
    </div>

    <p v-if="error" class="review-chat-error" role="alert">{{ error }}</p>
    <p v-if="!modelOptions.length" class="review-chat-warning">
      {{ t('No model is available yet. Configure and enable a model in ', '还没有可用的模型，请先到 ') }}<RouterLink to="/settings/model">{{ t('Models & API', '模型与 API') }}</RouterLink>{{ t(' first, then come back to continue.', ' 配置并启用一个模型，再来继续追问。') }}
    </p>
    <div v-if="modelOptions.length" class="review-chat-model">
      <span>{{ t('Chat model', '对话模型') }}</span>
      <OptionSheet v-model="modelKey" :items="modelOptions" :title="t('Choose a review chat model', '选择复盘对话模型')" :disabled="sending || disabled" />
    </div>
    <form class="review-chat-composer" @submit.prevent="send()">
      <textarea
        v-model="input"
        rows="3"
        maxlength="8000"
        :disabled="disabled || sending || !modelOptions.length"
        :placeholder="disabled ? t('You can ask follow-up questions after grading finishes', '评分完成后可以继续追问') : t('Follow up: how can this sentence be improved?', '继续问：这句话怎么改更自然？')"
        :aria-label="t('Ask AI a follow-up about this subjective question', '向 AI 追问这道主观题')"
        @keydown="onKeydown"
      ></textarea>
      <button
        class="review-chat-send"
        type="submit"
        :aria-label="t('Send follow-up', '发送追问')"
        :disabled="disabled || sending || !modelOptions.length || !input.trim()"
      ><Send :size="17" /></button>
    </form>
  </section>
</template>

<style scoped>
.review-chat { display: flex; flex-direction: column; min-height: 0; overflow: hidden; padding: 0; border-radius: var(--radius-lg); }
.review-chat-head { display: flex; align-items: flex-start; gap: 11px; padding: 16px 18px 13px; border-bottom: 1px solid var(--line); }
.review-chat-icon { display: grid; place-items: center; flex: none; width: 40px; height: 40px; border-radius: 12px; background: var(--primary-faint); color: var(--primary); }
.review-chat-head h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.08rem; font-weight: 600; line-height: 1.4; }
.review-chat-head p { margin: 3px 0 0; color: var(--muted); font-size: .78rem; line-height: 1.55; }
.review-chat-messages { display: flex; flex-direction: column; gap: 10px; min-height: 220px; max-height: min(46vh, 460px); overflow-y: auto; padding: 16px 18px; }
.review-chat-state { margin: 0; color: var(--muted); font-size: .84rem; }
.review-chat-empty { display: grid; gap: 10px; align-content: center; min-height: 180px; }
.review-chat-empty p { margin: 0; color: var(--muted); font-size: .82rem; line-height: 1.65; }
.review-chat-quicks { display: flex; flex-wrap: wrap; gap: 8px; }
.review-chat-quick { display: inline-flex; align-items: center; gap: 5px; min-height: 36px; padding: 6px 11px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface-raised); color: var(--ink-soft); font: inherit; font-size: .78rem; line-height: 1.4; }
.review-chat-quick:hover:not(:disabled) { border-color: color-mix(in srgb, var(--primary) 40%, var(--line)); color: var(--primary); background: var(--primary-faint); }
.review-chat-quick:disabled { opacity: .55; cursor: default; }
.review-chat-msg { display: flex; }
.review-chat-msg.user { justify-content: flex-end; }
.review-chat-msg.assistant { justify-content: flex-start; }
.review-chat-bubble { max-width: 88%; padding: 10px 13px; border-radius: 13px; font-size: .86rem; line-height: 1.7; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-chat-msg.user .review-chat-bubble { border-bottom-right-radius: 4px; background: var(--action-bg); color: var(--action-ink); }
.review-chat-msg.assistant .review-chat-bubble { border: 1px solid var(--line); border-bottom-left-radius: 4px; background: var(--surface-raised); color: var(--ink); }
.review-chat-thinking { display: inline-flex; align-items: center; gap: 7px; color: var(--muted); }
.review-chat-error { margin: 0; padding: 8px 18px; color: var(--danger); font-size: .8rem; line-height: 1.55; }
.review-chat-warning { margin: 0; padding: 10px 18px; color: var(--muted); font-size: .8rem; line-height: 1.6; border-top: 1px solid var(--line); }
.review-chat-warning a { color: var(--primary); font-weight: 550; text-decoration: underline; text-underline-offset: 2px; }
.review-chat-model { display: grid; gap: 5px; padding: 10px 18px 0; }
.review-chat-model > span { color: var(--muted); font-size: .74rem; font-weight: 550; }
.review-chat-model :deep(.option-sheet-trigger) { width: 100%; min-height: 40px; padding: 8px 10px; font-size: .82rem; }
.review-chat-composer { display: flex; align-items: flex-end; gap: 9px; margin: 0 18px 16px; padding: 10px 10px 10px 12px; border: 1px solid var(--line-strong); border-radius: 13px; background: var(--surface-raised); }
.review-chat-composer:focus-within { border-color: var(--primary); box-shadow: 0 0 0 3px var(--focus); }
.review-chat-composer textarea { flex: 1; min-width: 0; min-height: 48px; max-height: 130px; padding: 3px 0; border: 0; outline: 0; background: transparent; color: var(--ink); font: inherit; font-size: .86rem; line-height: 1.65; resize: none; }
.review-chat-composer textarea::placeholder { color: var(--muted); }
.review-chat-send { display: grid; place-items: center; flex: none; width: 40px; height: 40px; border: 0; border-radius: 10px; background: var(--action-bg); color: var(--action-ink); }
.review-chat-send:hover:not(:disabled) { background: var(--action-hover); }
.review-chat-send:disabled { opacity: .45; cursor: default; }
</style>
