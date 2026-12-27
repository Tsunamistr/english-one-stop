<script setup lang="ts">
import { Award, CheckCircle2, ChevronRight, X } from 'lucide-vue-next'
import { computed } from 'vue'
import { formatScore, summarizePaper } from '../services/practiceFormat'
import { displayKindLabel, displaySubjectiveTitle } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()

const props = withDefaults(defineProps<{
  session: any
  mode: 'unit' | 'session'
  unitId: number | null
  subjectiveItems?: any[]
}>(), { subjectiveItems: () => [] })

const emit = defineEmits<{
  close: []
  continuePending: [unitId: number]
  openUnit: [unitId: number]
  wrongBook: []
  openSubjectiveReview: [questionId: number]
}>()

const resultUnit = computed(() =>
  props.session?.units?.find((unit: any) => unit.id === props.unitId)
  || props.session?.units?.[0]
  || null,
)

const paperSummary = computed(() => summarizePaper(props.session, props.subjectiveItems))
const overallResult = computed(() =>
  props.session?.status === 'submitted' ? paperSummary.value.objective : null,
)

function subjectiveStatusText(attempt: any) {
  if (!attempt || !attempt.status || attempt.status === 'draft' || attempt.status === 'submitted') return 'Not submitted'
  if (attempt.status === 'grading') return 'AI grading…'
  if (attempt.status === 'failed') return 'Grading failed'
  return attempt.band || 'AI reference'
}

const hasPendingUnits = computed(() =>
  Boolean(props.session?.units?.some((unit: any) => !unit.submission?.submitted)),
)
</script>

<template>
  <section
    class="result-overlay"
    role="dialog"
    aria-modal="true"
    aria-labelledby="practice-result-title"
    @click.self="emit('close')"
  >
    <div class="result-dialog card">
      <button
        class="result-dialog-close"
        type="button"
        aria-label="Close score panel"
        @click="emit('close')"
      >
        <X :size="19" />
      </button>

      <template v-if="mode === 'unit' && resultUnit?.submission?.submitted">
        <div class="result-dialog-heading">
          <span class="result-icon"><CheckCircle2 :size="27" /></span>
          <div>
            <span class="eyebrow">UNIT COMPLETE</span>
            <h2 id="practice-result-title">{{ resultUnit.title }} submitted</h2>
            <p>This score is saved. You can keep working on the remaining sections.</p>
          </div>
        </div>
        <div class="result-score-hero">
          <span>Section score</span>
          <strong>
            {{ formatScore(resultUnit.submission.score) }}
            <small>/ {{ formatScore(resultUnit.submission.max_score) }}</small>
          </strong>
        </div>
        <div class="result-stat-grid">
          <div class="result-stat correct">
            <span>Correct</span>
            <strong>{{ resultUnit.submission.correct_count ?? 0 }}</strong>
            <small>of {{ resultUnit.submission.question_count ?? resultUnit.questions.length }} questions</small>
          </div>
          <div class="result-stat wrong">
            <span>Incorrect</span>
            <strong>{{ resultUnit.submission.wrong_count ?? 0 }}</strong>
            <small>{{ resultUnit.submission.wrong_count ? 'Added to Mistakes automatically' : 'All correct in this section' }}</small>
          </div>
        </div>
        <div class="result-dialog-actions">
          <button class="button secondary" type="button" @click="emit('close')">
            Review this section
          </button>
          <button
            v-if="hasPendingUnits"
            class="button"
            type="button"
            @click="emit('continuePending', resultUnit.id)"
          >
            Next section<ChevronRight :size="16" />
          </button>
          <button v-else class="button" type="button" @click="emit('close')">
            {{ t('Done', '完成') }}
          </button>
        </div>
      </template>

      <template v-else-if="overallResult">
        <div class="result-dialog-heading">
          <span class="result-icon paper"><Award :size="29" /></span>
          <div>
            <span class="eyebrow">PAPER COMPLETE</span>
            <h2 id="practice-result-title">{{ session.units[0]?.year || '' }} paper result</h2>
            <p v-if="paperSummary.subjective.pending">Objective questions are scored. AI is grading the writing questions and this page updates automatically.</p>
            <p v-else-if="paperSummary.subjective.failed">Some writing questions did not finish grading. Open a review to try again.</p>
            <p v-else-if="paperSummary.hasSubjective">Objective and writing questions are both scored. Writing scores are for reference only.</p>
            <p v-else>All objective questions are scored. Section results are below.</p>
          </div>
        </div>
        <div class="paper-result-overview">
          <div class="result-score-hero paper">
            <span>{{ paperSummary.subjective.pending ? 'Current total (writing in progress)' : 'Total score' }}</span>
            <strong>
              {{ formatScore(paperSummary.totalScore) }}
              <small>/ {{ formatScore(paperSummary.totalMax) }}</small>
            </strong>
          </div>
          <div class="paper-result-counts">
            <span v-if="!paperSummary.hasSubjective"><b>{{ overallResult.correct_count }}</b> correct</span>
            <span v-if="!paperSummary.hasSubjective"><b>{{ overallResult.wrong_count }}</b> incorrect</span>
            <span>{{ overallResult.question_count }} objective questions</span>
            <template v-if="paperSummary.hasSubjective">
              <span>Objective <b>{{ formatScore(paperSummary.objective.score) }}</b> / {{ formatScore(paperSummary.objective.max_score) }}</span>
              <span>Writing <b>{{ formatScore(paperSummary.subjective.score) }}</b> / {{ formatScore(paperSummary.subjective.max_score) }}</span>
            </template>
          </div>
        </div>
        <p v-if="paperSummary.hasSubjective" class="paper-result-subjective-note">
          Writing scores are AI references, not official marks. Graded: {{ paperSummary.subjective.graded }}<template v-if="paperSummary.subjective.pending"> · grading: {{ paperSummary.subjective.pending }}</template><template v-if="paperSummary.subjective.failed"> · failed: {{ paperSummary.subjective.failed }}</template>.
        </p>
        <template v-if="subjectiveItems.length">
          <h3 class="result-list-title">Writing · AI reference scores <small>Open a report and review chat</small></h3>
          <div class="unit-result-list" aria-label="Writing question results">
            <button
              v-for="item in subjectiveItems"
              :key="'subjective-' + item.question.id"
              type="button"
              class="unit-result-row subjective-result-row"
              @click="emit('openSubjectiveReview', item.question.id)"
            >
              <span class="unit-result-title">
                <small>Writing · {{ displayKindLabel(item.question.kind_label, item.question.kind) }}</small>
                <strong>{{ displaySubjectiveTitle(item.question.title) }}</strong>
              </span>
              <span class="unit-result-numbers">
                <template v-if="item.attempt?.status === 'graded'">
                  <strong>{{ formatScore(item.attempt.score) }} / {{ formatScore(item.attempt.max_score) }}</strong>
                  <small>{{ subjectiveStatusText(item.attempt) }}</small>
                </template>
                <template v-else-if="item.attempt?.status === 'grading'">
                  <strong class="is-pending">AI 评分中…</strong>
                  <small>Updates automatically</small>
                </template>
                <template v-else-if="item.attempt?.status === 'failed'">
                  <strong class="is-failed">评分失败</strong>
                  <small>Open review to try again</small>
                </template>
                <template v-else>
                  <strong class="is-pending">{{ subjectiveStatusText(item.attempt) }}</strong>
                  <small>{{ formatScore(item.question.max_score) }} pts</small>
                </template>
              </span>
              <ChevronRight :size="17" />
            </button>
          </div>
        </template>
        <template v-if="session.units?.length">
          <h3 v-if="paperSummary.hasSubjective" class="result-list-title">Objective section results</h3>
          <div class="unit-result-list" aria-label="Section results">
            <button
              v-for="unit in session.units"
              :key="unit.id"
              type="button"
              class="unit-result-row"
              @click="emit('openUnit', unit.id)"
            >
              <span class="unit-result-title">
                <small>Section {{ unit.sequence }}</small>
                <strong>{{ unit.title }}</strong>
              </span>
              <span class="unit-result-numbers">
                <strong>{{ formatScore(unit.submission.score) }} / {{ formatScore(unit.submission.max_score) }}</strong>
                <small>{{ unit.submission.wrong_count ?? 0 }} wrong</small>
              </span>
              <ChevronRight :size="17" />
            </button>
          </div>
        </template>
        <div class="result-dialog-actions">
          <button v-if="session.units?.length" class="button secondary" type="button" @click="emit('wrongBook')">
            Open Mistakes
          </button>
          <button class="button" type="button" @click="emit('close')">
            Back to paper
          </button>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.paper-result-subjective-note {
  margin: -4px 0 0;
  color: var(--muted);
  font-size: .8rem;
  line-height: 1.65;
}
.unit-result-numbers .is-pending { color: var(--gold); }
.unit-result-numbers .is-failed { color: var(--danger); }
.subjective-result-row { border-left: 3px solid color-mix(in srgb, var(--primary) 35%, transparent); }
.result-list-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin: 4px 0 0;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: .95rem;
  font-weight: 600;
  line-height: 1.5;
}
.result-list-title small { color: var(--muted); font-family: var(--font-ui); font-size: .74rem; font-weight: 400; }
</style>