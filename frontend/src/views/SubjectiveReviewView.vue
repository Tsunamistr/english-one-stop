<script setup lang="ts">
import { ArrowLeft, CircleAlert, LoaderCircle, RefreshCw } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get, post } from '../api'
import OptionSheet from '../components/OptionSheet.vue'
import SubjectiveReviewChat from '../components/SubjectiveReviewChat.vue'
import { formatScore } from '../services/practiceFormat'
import { apiErrorText } from '../services/apiErrorText'
import { displaySubjectiveTitle } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()

const route = useRoute()
const router = useRouter()
const sessionId = computed(() => Number(route.params.id))
const questionId = computed(() => Number(route.params.questionId))

const loading = ref(true)
const error = ref('')
const question = ref<any>(null)
const attempt = ref<any>(null)
const models = ref<any[]>([])
const modelKey = ref('')
const regrading = ref(false)
const regradeError = ref('')
let pollTimer: number | null = null

const modelOptions = computed(() =>
  models.value.map(model => ({
    value: JSON.stringify([model.profile_id, model.model_id]),
    label: `${model.display_name || model.model_id}${model.is_default ? t(' (default)', '（默认）') : ''}${model.profile_name ? ' · ' + model.profile_name : ''}`,
  })),
)
const kindLabel = computed(() => question.value?.kind === 'translation' ? t('Translation', '翻译') : t('Writing', '作文'))
const isGrading = computed(() => attempt.value?.status === 'grading')
const isFailed = computed(() => attempt.value?.status === 'failed')
const wordHint = computed(() => {
  if (!question.value) return ''
  const { min_words: min, max_words: max } = question.value
  if (min != null && max != null) return t(`${min}–${max} words`, `${min}–${max} 词`)
  if (min != null) return t(`At least ${min} words`, `不少于 ${min} 词`)
  if (max != null) return t(`At most ${max} words`, `不超过 ${max} 词`)
  return ''
})

function parseModelKey(value: string): { profile_id: number; model_id: string } | null {
  try {
    const parsed = JSON.parse(value)
    if (Array.isArray(parsed) && parsed.length === 2) return { profile_id: Number(parsed[0]), model_id: String(parsed[1]) }
  } catch { /* ignore */ }
  return null
}

function formatTime(value: unknown) {
  if (!value) return ''
  const text = String(value)
  const iso = text.includes('T') ? (/Z$|[+-]\d\d:?\d\d$/.test(text) ? text : `${text}Z`) : `${text.replace(' ', 'T')}Z`
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return text
  return date.toLocaleString(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling() {
  if (pollTimer !== null) return
  pollTimer = window.setInterval(async () => {
    if (!attempt.value) return
    try {
      const detail: any = await get(`/subjective/attempts/${attempt.value.id}`)
      attempt.value = detail.attempt
      if (detail.attempt.status !== 'grading') {
        stopPolling()
        regrading.value = false
      }
    } catch {
      stopPolling()
      regrading.value = false
    }
  }, 1500)
}

async function loadModels() {
  try {
    const result: any = await get('/ai/selector-models')
    models.value = result.models || []
  } catch {
    models.value = []
  }
}

function chooseDefaultModel() {
  if (!models.value.length) {
    modelKey.value = ''
    return
  }
  const current = attempt.value
  const matching = current?.model_profile_id && current?.model_id
    ? models.value.find(model => Number(model.profile_id) === Number(current.model_profile_id) && String(model.model_id) === String(current.model_id))
    : null
  const preferred = matching || models.value.find(model => model.is_default) || models.value[0]
  modelKey.value = JSON.stringify([preferred.profile_id, preferred.model_id])
}

async function loadReview() {
  loading.value = true
  error.value = ''
  stopPolling()
  try {
    const exam: any = await get(`/paper-exams/sessions/${sessionId.value}`)
    const item = (exam?.subjective?.items || []).find((entry: any) => Number(entry.question?.id) === questionId.value)
    if (!item) throw new Error(t('This subjective question was not found. It may have been removed from the paper.', '没有找到这道主观题，可能它已从试卷中移除'))
    question.value = item.question
    if (!item.attempt?.id) throw new Error(t('This question has not been submitted yet, so there is no grading report to review.', '这道题还没有提交作答，暂时没有可复盘的评分'))
    const detail: any = await get(`/subjective/attempts/${item.attempt.id}`)
    attempt.value = detail.attempt
    question.value = { ...item.question, ...detail.question }
    chooseDefaultModel()
    if (detail.attempt.status === 'grading') startPolling()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    loading.value = false
  }
}

async function regrade() {
  if (!attempt.value || regrading.value || isGrading.value) return
  const selected = parseModelKey(modelKey.value)
  if (!selected) {
    regradeError.value = t('Choose an available grading model first', '请先选择一个可用的评分模型')
    return
  }
  regrading.value = true
  regradeError.value = ''
  try {
    const result: any = await post(`/subjective/attempts/${attempt.value.id}/regrade`, {
      profile_id: selected.profile_id,
      model_id: selected.model_id,
    })
    attempt.value = result.attempt
    startPolling()
  } catch (cause) {
    regradeError.value = apiErrorText(cause)
    regrading.value = false
  }
}

function goBack() {
  void router.push(`/practice/${sessionId.value}`)
}

onMounted(async () => {
  await loadModels()
  await loadReview()
})

onBeforeUnmount(stopPolling)
</script>

<template>
  <div class="subjective-review-page">
    <header class="review-top">
      <button class="button ghost" type="button" @click="goBack"><ArrowLeft :size="18" />{{ t('Back to paper', '返回整卷') }}</button>
      <div class="review-top-title">
        <span v-if="question" class="subjective-kind" :class="question.kind">{{ kindLabel }}</span>
        <h1>{{ question ? displaySubjectiveTitle(question.title) : t('Writing review', '主观题复盘') }}</h1>
      </div>
    </header>

    <div v-if="loading" class="card empty">{{ t('Loading answer and grading report…', '正在读取作答与评分…') }}</div>
    <div v-else-if="error" class="warning" role="alert">{{ error }}</div>

    <div v-else-if="question && attempt" class="review-grid">
      <main class="review-main">
        <section class="card review-question">
          <div class="review-section-head">
            <h2>{{ t('Question', '题目') }}</h2>
            <span class="muted">{{ question.paper_title || '' }}<template v-if="question.year"> · {{ question.year }}</template></span>
          </div>
          <img v-if="question.image_url" :src="question.image_url" class="review-question-image" :alt="t('Question image', '题目配图')">
          <p v-if="question.image_note" class="review-image-note">{{ t('Image note: ', '图片说明：') }}{{ question.image_note }}</p>
          <p class="review-prompt">{{ question.prompt || t('(No prompt text)', '（无题干文本）') }}</p>
          <div v-if="question.requirements" class="review-requirement"><strong>{{ t('Requirements', '作答要求') }}</strong><span>{{ question.requirements }}</span></div>
          <div class="review-meta"><span>{{ t('Full score', '满分') }} {{ formatScore(question.max_score) }}</span><span v-if="wordHint">{{ wordHint }}</span></div>
        </section>

        <section class="card review-answer">
          <div class="review-section-head">
            <h2>{{ t('My answer', '我的作答') }}</h2>
            <span class="muted">{{ attempt.word_count }} {{ question.kind === 'writing' ? t('words', '词') : t('Chinese characters', '个中文字符') }}</span>
          </div>
          <p class="review-answer-text">{{ attempt.answer }}</p>
        </section>

        <section class="card review-report">
          <template v-if="isGrading">
            <div class="review-report-loading" role="status">
              <LoaderCircle :size="26" class="spinning" />
              <strong>{{ t('AI is grading…', 'AI 正在评分…') }}</strong>
              <p>{{ t('This usually takes ten to twenty seconds. You can wait here or return to the paper; the result is kept.', '通常需要十几秒。可以留在本页等待，也可以先返回整卷，评分结果会保留。') }}</p>
            </div>
          </template>

          <template v-else-if="isFailed">
            <div class="review-report-failed" role="alert">
              <span class="review-failed-icon"><CircleAlert :size="22" /></span>
              <div>
                <strong>{{ t('AI grading did not finish', '本次 AI 评分没有完成') }}</strong>
                <p>{{ attempt.error || t('The model service is unavailable. Check the model configuration and try again.', '模型服务暂时不可用，请检查模型配置后重试。') }}</p>
              </div>
            </div>
          </template>

          <template v-else>
            <header class="review-report-head">
              <div>
                <span class="eyebrow">{{ t('AI reference score', 'AI 参考评分') }}</span>
                <h2>{{ t('Grading report', '评分报告') }}</h2>
              </div>
              <div class="review-score">
                <strong>{{ formatScore(attempt.score) }}</strong>
                <small>/ {{ formatScore(attempt.max_score) }}</small>
                <span v-if="attempt.band" class="review-band">{{ attempt.band }}</span>
              </div>
            </header>
            <p class="review-disclaimer">{{ t('AI grading is a reference only, not an official exam score. Judge the score and comments together with the reference answer yourself.', 'AI 评分仅供参考，不代表官方阅卷成绩。分数和评语都建议结合参考答案自行判断。') }}</p>
            <p v-if="attempt.summary" class="review-summary">{{ attempt.summary }}</p>

            <div v-if="attempt.dimensions?.length" class="review-dimensions">
              <div v-for="(dim, index) in attempt.dimensions" :key="index" class="review-dimension">
                <div class="review-dimension-head">
                  <strong>{{ dim.name }}</strong>
                  <span v-if="dim.score != null || dim.max_score != null">{{ dim.score != null ? formatScore(dim.score) : '—' }}<template v-if="dim.max_score != null"> / {{ formatScore(dim.max_score) }}</template></span>
                </div>
                <p v-if="dim.comment">{{ dim.comment }}</p>
              </div>
            </div>

            <div v-if="attempt.strengths?.length" class="review-strengths">
              <h3>{{ t('What worked well', '做得好的地方') }}</h3>
              <ul><li v-for="(item, index) in attempt.strengths" :key="index">{{ item }}</li></ul>
            </div>

            <div v-if="attempt.issues?.length" class="review-issues">
              <h3>{{ t('Sentence-level issues and revisions', '逐句问题与修改') }}</h3>
              <div v-for="(issue, index) in attempt.issues" :key="index" class="review-issue">
                <p v-if="issue.original"><span class="review-label">{{ t('Original', '原文') }}</span><span class="review-original">{{ issue.original }}</span></p>
                <p v-if="issue.suggestion"><span class="review-label">{{ t('Suggestion', '建议') }}</span><span class="review-suggestion">{{ issue.suggestion }}</span></p>
                <p v-if="issue.explanation"><span class="review-label">{{ t('Reason', '原因') }}</span><span>{{ issue.explanation }}</span></p>
              </div>
            </div>

            <div v-if="attempt.polished_excerpt" class="review-excerpt">
              <h3>{{ t('Key sentence revision example', '重点句修改示例') }}</h3>
              <p>{{ attempt.polished_excerpt }}</p>
            </div>

            <details v-if="attempt.reference_answer" class="review-reference">
              <summary>{{ question.kind === 'writing' ? t('Reference sample essay', '参考范文') : t('Reference translation', '参考译文') }}</summary>
              <p>{{ attempt.reference_answer }}</p>
            </details>
            <details v-if="attempt.rubric" class="review-reference">
              <summary>{{ t('Rubric (basis used by this grading run)', '评分标准（本次判题使用的 prompt 依据）') }}</summary>
              <p>{{ attempt.rubric }}</p>
            </details>
            <p class="review-model-note">{{ t('Grading model: ', '本次评分模型：') }}{{ attempt.model_name || attempt.model_id || t('Unknown', '未知') }}<template v-if="attempt.graded_at"> · {{ formatTime(attempt.graded_at) }}</template></p>
          </template>

          <div class="review-regrade">
            <div v-if="modelOptions.length" class="review-regrade-model">
              <span>{{ t('Grading model (used for regrading or switching models)', '评分模型（重新评分或换模型时使用）') }}</span>
              <OptionSheet v-model="modelKey" :items="modelOptions" :title="t('Choose a grading model', '选择评分模型')" :disabled="regrading || isGrading" />
            </div>
            <p v-else class="review-regrade-warning">
              {{ t('No model is available yet. Configure and enable one in ', '还没有可用模型，请先到 ') }}<RouterLink to="/settings/model">{{ t('Models & API', '模型与 API') }}</RouterLink>{{ t(' first.', ' 配置并启用一个模型。') }}
            </p>
            <button
              class="button secondary"
              type="button"
              :disabled="regrading || isGrading || !modelOptions.length"
              @click="regrade"
            ><RefreshCw :size="16" />{{ regrading ? t('Submitting…', '正在提交…') : isGrading ? t('Grading…', '评分中…') : isFailed ? t('Regrade', '重新评分') : t('Regrade with another model', '换模型重新评分') }}</button>
          </div>
          <p v-if="regradeError" class="error review-regrade-error" role="alert">{{ regradeError }}</p>
        </section>
      </main>

      <aside class="review-side">
        <SubjectiveReviewChat :attempt-id="attempt.id" :disabled="isGrading" />
      </aside>
    </div>
  </div>
</template>

<style scoped>
.subjective-review-page { width: min(100%, 1480px); margin-inline: auto; padding: 24px clamp(16px, 3vw, 44px) 60px; }
.review-top { display: flex; align-items: center; flex-wrap: wrap; gap: 12px 20px; margin-bottom: 22px; }
.review-top > .button { padding-left: 0; min-height: 42px; }
.review-top-title { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 12px; min-width: 0; }
.review-top h1 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: clamp(1.45rem, 2.5vw, 2rem); font-weight: 600; line-height: 1.3; letter-spacing: -.01em; overflow-wrap: anywhere; }
.subjective-kind { display: inline-flex; align-items: center; padding: 4px 10px; border-radius: 999px; background: var(--primary-faint); color: var(--primary); font-size: .76rem; font-weight: 600; white-space: nowrap; }
.subjective-kind.translation { background: var(--apricot); color: #8a5f2e; }
.review-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(330px, 420px); align-items: start; gap: 22px; }
.review-main { display: grid; gap: 18px; min-width: 0; }
.review-side { position: sticky; top: 18px; min-width: 0; }
.review-question, .review-answer, .review-report { padding: 22px 24px; border-radius: var(--radius-lg); }
.review-section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.review-section-head h2 { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.2rem; font-weight: 600; line-height: 1.4; }
.review-section-head .muted { color: var(--muted); font-size: .78rem; text-align: right; }
.review-question-image { display: block; width: auto; max-width: 100%; max-height: 420px; margin: 0 0 14px; object-fit: contain; border: 1px solid var(--line); border-radius: 12px; }
.review-image-note { margin: 0 0 12px; padding: 9px 12px; border-left: 3px solid var(--gold); border-radius: 0 8px 8px 0; background: var(--gold-soft); color: var(--ink-soft); font-size: .84rem; line-height: 1.65; }
.review-prompt { margin: 0; color: var(--ink); font-family: var(--font-reading); font-size: 1rem; line-height: 1.85; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-requirement { display: grid; gap: 4px; margin-top: 14px; padding: 10px 13px; border-radius: 10px; background: var(--surface-raised); border: 1px solid var(--line); font-size: .84rem; line-height: 1.65; }
.review-requirement strong { color: var(--ink-soft); font-weight: 600; font-size: .78rem; }
.review-requirement span { color: var(--muted); white-space: pre-wrap; overflow-wrap: anywhere; }
.review-meta { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 13px; color: var(--muted); font-size: .8rem; }
.review-answer-text { margin: 0; padding: 14px 15px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); color: var(--ink); font-family: var(--font-reading); font-size: .96rem; line-height: 1.85; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-report-head { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 10px 18px; }
.review-report-head h2 { margin: 2px 0 0; color: var(--ink); font-family: var(--font-display); font-size: 1.35rem; font-weight: 600; line-height: 1.4; }
.review-score { display: flex; align-items: baseline; flex-wrap: wrap; gap: 5px 8px; }
.review-score strong { color: var(--primary); font-family: Georgia, "Times New Roman", serif; font-size: 2.3rem; font-weight: 400; line-height: 1; }
.review-score small { color: var(--muted); font-family: Georgia, "Times New Roman", serif; font-size: 1rem; }
.review-band { padding: 5px 10px; border-radius: 999px; background: var(--primary-faint); color: var(--primary); font-size: .76rem; font-weight: 600; }
.review-disclaimer { margin: 10px 0 0; color: var(--muted); font-size: .78rem; line-height: 1.65; }
.review-summary { margin: 14px 0 0; padding: 12px 14px; border-radius: 10px; background: var(--primary-faint); color: var(--ink); font-size: .9rem; line-height: 1.8; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-dimensions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-top: 16px; }
.review-dimension { min-width: 0; padding: 11px 13px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); }
.review-dimension-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.review-dimension-head strong { color: var(--ink); font-size: .86rem; font-weight: 600; }
.review-dimension-head span { color: var(--primary); font-family: Georgia, "Times New Roman", serif; font-size: .92rem; white-space: nowrap; }
.review-dimension p { margin: 5px 0 0; color: var(--muted); font-size: .8rem; line-height: 1.65; overflow-wrap: anywhere; }
.review-report h3 { margin: 20px 0 9px; color: var(--ink); font-family: var(--font-display); font-size: 1.02rem; font-weight: 600; }
.review-strengths ul { margin: 0; padding-left: 19px; color: var(--ink-soft); font-size: .87rem; line-height: 1.8; }
.review-issues { display: grid; gap: 9px; }
.review-issue { display: grid; gap: 4px; padding: 12px 14px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); font-size: .85rem; line-height: 1.7; }
.review-issue p { display: grid; grid-template-columns: 38px minmax(0, 1fr); gap: 8px; margin: 0; overflow-wrap: anywhere; }
.review-label { padding-top: 1px; color: var(--muted); font-size: .76rem; font-weight: 550; }
.review-original { color: var(--ink); font-family: var(--font-reading); }
.review-suggestion { color: var(--primary); font-family: var(--font-reading); font-weight: 550; }
.review-excerpt { margin-top: 18px; padding: 12px 14px; border-radius: 10px; background: var(--surface-raised); border: 1px solid var(--line); }
.review-excerpt h3 { margin: 0 0 6px; }
.review-excerpt p { margin: 0; color: var(--ink-soft); font-family: var(--font-reading); font-size: .92rem; line-height: 1.8; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-reference { margin-top: 12px; padding: 10px 13px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-raised); }
.review-reference summary { cursor: pointer; color: var(--ink-soft); font-size: .86rem; font-weight: 550; line-height: 1.5; }
.review-reference p { margin: 10px 0 0; color: var(--ink-soft); font-family: var(--font-reading); font-size: .9rem; line-height: 1.85; white-space: pre-wrap; overflow-wrap: anywhere; }
.review-model-note { margin: 13px 0 0; color: var(--muted); font-size: .76rem; line-height: 1.5; }
.review-regrade { display: flex; align-items: flex-end; flex-wrap: wrap; gap: 10px 14px; margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--line); }
.review-regrade-model { display: grid; gap: 5px; flex: 1 1 260px; min-width: 0; }
.review-regrade-model > span { color: var(--muted); font-size: .76rem; font-weight: 550; line-height: 1.5; }
.review-regrade-model :deep(.option-sheet-trigger) { width: 100%; min-height: 42px; padding: 8px 11px; font-size: .84rem; }
.review-regrade .button { min-height: 44px; padding: 8px 16px; gap: 7px; font-size: .86rem; flex: none; }
.review-regrade-warning { margin: 0; flex: 1 1 260px; color: var(--muted); font-size: .82rem; line-height: 1.65; }
.review-regrade-warning a { color: var(--primary); font-weight: 550; text-decoration: underline; text-underline-offset: 2px; }
.review-regrade-error { margin: 8px 0 0; color: var(--danger); font-size: .82rem; }
.review-report-loading, .review-report-failed { display: flex; align-items: flex-start; gap: 12px; padding: 14px; border-radius: 12px; background: var(--primary-faint); color: var(--ink-soft); }
.review-report-loading { flex-direction: column; align-items: center; text-align: center; padding: 26px 16px; }
.review-report-loading strong { color: var(--ink); font-size: .94rem; }
.review-report-loading p { max-width: 440px; margin: 0; color: var(--muted); font-size: .82rem; line-height: 1.7; }
.review-report-failed { background: var(--danger-soft); }
.review-failed-icon { display: grid; place-items: center; flex: none; width: 38px; height: 38px; border-radius: 11px; background: var(--surface-solid); color: var(--danger); }
.review-report-failed strong { color: var(--ink); font-size: .92rem; }
.review-report-failed p { margin: 4px 0 0; color: var(--ink-soft); font-size: .83rem; line-height: 1.65; overflow-wrap: anywhere; }
@media (max-width: 1080px) {
  .review-grid { grid-template-columns: minmax(0, 1fr); }
  .review-side { position: static; }
}
@media (max-width: 640px) {
  .subjective-review-page { padding: 18px 14px 48px; }
  .review-question, .review-answer, .review-report { padding: 17px 16px; }
  .review-dimensions { grid-template-columns: minmax(0, 1fr); }
  .review-score strong { font-size: 2rem; }
}
@media (prefers-reduced-motion: reduce) {
  .review-chat-send, .review-chat-quick { transition: none; }
}
</style>
