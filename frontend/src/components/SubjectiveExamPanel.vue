<script setup lang="ts">
import { Clock3, Image as ImageIcon, Lock, Send } from 'lucide-vue-next'
import { computed } from 'vue'
import type { SubjectiveExamItem } from '../composables/useSubjectiveExam'
import { formatScore } from '../services/practiceFormat'
import { displaySubjectiveTitle, displaySubject } from '../services/displayLabels'

const props = defineProps<{
  item: SubjectiveExamItem
  sessionStatus: string
}>()

const emit = defineEmits<{
  answer: [value: string]
  review: []
}>()

const question = computed(() => props.item.question)
const attempt = computed(() => props.item.attempt)
const kind = computed(() => question.value.kind === 'translation' ? 'translation' : 'writing')
const kindLabel = computed(() => kind.value === 'translation' ? 'Translation' : 'Writing')
const locked = computed(() => props.sessionStatus !== 'active'
  || Boolean(attempt.value && attempt.value.status && attempt.value.status !== 'draft'))
const wordCount = computed(() => countWords(kind.value, props.item.draft || ''))
const unitName = computed(() => kind.value === 'writing' ? 'words' : 'characters')
const wordHint = computed(() => {
  const min = question.value.min_words
  const max = question.value.max_words
  if (min != null && max != null) return `Recommended ${min}–${max} words`
  if (min != null) return `At least ${min} words`
  if (max != null) return `At most ${max} words`
  return ''
})
const outOfRange = computed(() => {
  const count = wordCount.value
  const min = question.value.min_words
  const max = question.value.max_words
  if (count <= 0) return false
  if (min != null && count < min) return true
  if (max != null && count > max) return true
  return false
})
const saveText = computed(() => {
  if (props.item.saving) return 'Saving…'
  if (props.sessionStatus !== 'active') {
    if (attempt.value?.status === 'graded') return `AI reference ${formatScore(attempt.value.score)} / ${formatScore(attempt.value.max_score)}`
    if (attempt.value?.status === 'grading') return 'AI is grading…'
    if (attempt.value?.status === 'failed') return 'AI grading incomplete'
    return 'Answer submitted'
  }
  if (attempt.value?.status === 'submitted') return 'Submitted and locked. AI grades it after the paper is submitted.'
  if (attempt.value?.answer && !props.item.saving) return 'Draft saved automatically'
  return 'Answers save automatically'
})

function countWords(itemKind: string, text: string) {
  if (itemKind === 'writing') {
    return (text.match(/[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*/g) || []).length
  }
  return (text.match(/[\u3400-\u9fff]/g) || []).length
}

function onInput(event: Event) {
  emit('answer', (event.target as HTMLTextAreaElement).value)
}
</script>

<template>
  <section class="passage-pane subjective-question-pane" aria-label="Writing question">
    <span class="eyebrow">Writing · {{ kindLabel }}<template v-if="question.year"> · {{ question.year }}<template v-if="question.subject"> {{ displaySubject(question.subject) }}</template></template></span>
    <h1>{{ displaySubjectiveTitle(question.title) }}</h1>
    <figure v-if="question.image_url" class="subjective-question-figure">
      <img :src="question.image_url" :alt="question.image_note || `${question.title} image`">
      <figcaption v-if="question.image_note">{{ question.image_note }}</figcaption>
    </figure>
    <p v-else-if="question.image_note" class="subjective-image-note"><ImageIcon :size="15" />{{ question.image_note }}</p>
    <p class="subjective-prompt">{{ question.prompt || '(No prompt text)' }}</p>
    <div v-if="question.requirements" class="subjective-requirement">
      <strong>Requirements</strong>
      <p>{{ question.requirements }}</p>
    </div>
    <div class="subjective-question-meta">
      <span>{{ formatScore(question.max_score) }} pts</span>
      <span v-if="wordHint">{{ wordHint }}</span>
      <span v-if="!question.has_reference && sessionStatus === 'active'" class="is-hint">No reference answer imported — AI grades with general exam criteria</span>
    </div>
  </section>

  <section class="question-pane subjective-answer-pane" :class="{ 'is-locked': locked }" aria-label="Your writing answer">
    <div class="subjective-answer-head">
      <div>
        <span class="eyebrow">YOUR RESPONSE</span>
        <h2>{{ kind === 'writing' ? 'Write your essay' : 'Write your translation' }}</h2>
      </div>
      <span class="subjective-word-count" :class="{ 'is-out': outOfRange }" aria-live="polite">
        <strong>{{ wordCount }}</strong> {{ kind === 'writing' ? 'words' : 'characters' }}<template v-if="wordHint"> · {{ wordHint }}</template>
      </span>
    </div>

    <textarea
      class="subjective-textarea"
      :value="item.draft"
      :disabled="locked"
      :readonly="locked"
      :rows="kind === 'writing' ? 14 : 10"
      maxlength="40000"
      :spellcheck="kind === 'writing'"
      :placeholder="locked ? 'This answer is locked' : (kind === 'writing' ? 'Write your essay here…\nOutline first, then write. Click “Submit section” to lock it; AI grades it when the paper is submitted.' : 'Write your Chinese translation here…\nClick “Submit section” to lock it; AI grades it when the paper is submitted.')"
      aria-label="Writing answer"
      @input="onInput"
    ></textarea>

    <div class="subjective-answer-status" :class="{ 'is-warning': outOfRange && !locked }">
      <span v-if="locked" class="subjective-lock"><Lock :size="14" />{{ saveText }}</span>
      <span v-else-if="item.saving" class="subjective-saving"><Clock3 :size="14" />{{ saveText }}</span>
      <span v-else><Clock3 :size="14" />{{ saveText }}</span>
      <span v-if="outOfRange && !locked" class="subjective-range-warning">Word count is outside the recommended range</span>
    </div>
    <p v-if="locked && attempt?.id && sessionStatus !== 'active'" class="subjective-review-hint">
      <button class="button secondary compact" type="button" @click="emit('review')">
        <Send :size="15" />{{ attempt.status === 'graded' ? 'Open report & AI review' : attempt.status === 'grading' ? 'View grading status' : 'Open AI review' }}
      </button>
    </p>
    <p v-else-if="sessionStatus === 'active'" class="subjective-submit-hint">
      <span>Click “Submit section” to lock your answer. After the whole paper is submitted, objective questions are scored immediately and writing goes to AI reference grading.</span>
    </p>
  </section>
</template>

<style scoped>
.subjective-question-pane h1 { margin: 7px 0 14px; font-size: clamp(1.5rem, 2.4vw, 2rem); }
.subjective-question-figure { margin: 0 0 18px; }
.subjective-question-figure img { display: block; width: auto; max-width: 100%; max-height: 420px; margin: 0 auto; object-fit: contain; border: 1px solid var(--line); border-radius: 12px; background: var(--surface-raised); }
.subjective-question-figure figcaption { margin-top: 8px; color: var(--muted); font-size: .82rem; line-height: 1.65; }
.subjective-image-note { display: flex; align-items: flex-start; gap: 7px; margin: 0 0 16px; padding: 9px 12px; border-left: 3px solid var(--gold); border-radius: 0 8px 8px 0; background: var(--gold-soft); color: var(--ink-soft); font-size: .85rem; line-height: 1.65; }
.subjective-prompt { margin: 0; color: var(--ink); font-family: var(--font-reading); font-size: 1.04rem; line-height: 1.9; white-space: pre-wrap; overflow-wrap: anywhere; }
.subjective-requirement { margin-top: 18px; padding: 12px 15px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface-raised); }
.subjective-requirement strong { display: block; margin-bottom: 4px; color: var(--ink-soft); font-size: .78rem; font-weight: 600; }
.subjective-requirement p { margin: 0; color: var(--muted); font-size: .86rem; line-height: 1.75; white-space: pre-wrap; overflow-wrap: anywhere; }
.subjective-question-meta { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 15px; color: var(--muted); font-size: .8rem; line-height: 1.5; }
.subjective-question-meta .is-hint { color: var(--gold); }
.subjective-answer-pane { display: flex; flex-direction: column; gap: 10px; }
.subjective-answer-head { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 8px 16px; }
.subjective-answer-head h2 { margin: 2px 0 0; color: var(--ink); font-family: var(--font-display); font-size: 1.3rem; font-weight: 600; line-height: 1.4; }
.subjective-word-count { color: var(--muted); font-size: .8rem; line-height: 1.5; white-space: nowrap; }
.subjective-word-count strong { color: var(--primary); font-family: Georgia, "Times New Roman", serif; font-size: 1.12rem; font-weight: 500; }
.subjective-word-count.is-out strong { color: var(--danger); }
.subjective-textarea { width: 100%; flex: 1; min-height: 330px; padding: 14px 15px; border: 1px solid var(--line-strong); border-radius: 13px; background: var(--surface-raised); color: var(--ink); font: inherit; font-family: var(--font-reading); font-size: 1rem; line-height: 1.85; resize: vertical; }
.subjective-textarea::placeholder { color: var(--muted); opacity: .9; line-height: 1.9; }
.subjective-textarea:focus { outline: 2px solid var(--primary); outline-offset: 1px; border-color: var(--primary); }
.subjective-textarea:disabled { opacity: 1; cursor: default; background: var(--surface); color: var(--ink-soft); }
.subjective-answer-status { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px; color: var(--muted); font-size: .78rem; line-height: 1.5; }
.subjective-answer-status > span { display: inline-flex; align-items: center; gap: 5px; }
.subjective-answer-status.is-warning { color: var(--danger); }
.subjective-lock { color: var(--success); }
.subjective-range-warning { font-weight: 550; }
.subjective-submit-hint, .subjective-review-hint { margin: 0; color: var(--muted); font-size: .78rem; line-height: 1.65; }
.subjective-review-hint .button { min-height: 42px; padding: 8px 14px; font-size: .84rem; }
@media (max-width: 980px) {
  .subjective-textarea { min-height: 240px; }
}
@media (max-width: 560px) {
  .subjective-textarea { min-height: 220px; font-size: .95rem; }
  .subjective-question-figure img { max-height: 300px; }
}
</style>
